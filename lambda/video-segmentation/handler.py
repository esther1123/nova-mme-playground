"""
Video Segmentation Lambda Handler
Segments long videos (>30s) into smaller chunks for vectorization
"""
import json
import os
import boto3
import subprocess
import math
from typing import List, Tuple

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import get_current_timestamp, convert_floats_to_decimal
from data_models import AssetMetadata, VideoSegmentInfo

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')
FFMPEG_PATH = '/opt/bin/ffmpeg'
FFPROBE_PATH = '/opt/bin/ffprobe'

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None

# Constants
MAX_SEGMENT_DURATION = 30  # seconds
MIN_SEGMENT_DURATION = 10  # seconds
LONG_VIDEO_THRESHOLD = 30  # seconds


def lambda_handler(event, context):
    """
    Lambda handler for video segmentation

    Args:
        event: Contains video metadata (assetId, s3Key, userId, etc.)
        context: Lambda context

    Returns:
        Segmentation result
    """
    try:
        print(f'Video segmentation event: {json.dumps(event)}')

        # Extract video information from event using AssetMetadata
        asset_metadata = AssetMetadata(
            asset_id=event.get('assetId'),
            user_id=event.get('userId'),
            asset_type='video',
            category=event.get('category'),
            original_filename=event.get('filename'),
            upload_timestamp=get_current_timestamp(),
            parent_asset_id=None  # This is the original video
        )

        s3_key = event.get('s3Key')
        duration = event.get('duration')  # in seconds

        if not all([asset_metadata.asset_id, s3_key, asset_metadata.user_id,
                   asset_metadata.category, asset_metadata.original_filename]):
            raise ValueError('Missing required parameters')

        print(f'Processing video: {asset_metadata.asset_id}, duration: {duration}s')

        # Download video to /tmp
        video_path = f'/tmp/{asset_metadata.asset_id}.mp4'
        print(f'Downloading video from s3://{ASSETS_BUCKET}/{s3_key}')
        s3_client.download_file(ASSETS_BUCKET, s3_key, video_path)

        # Detect video duration if not provided
        if not duration:
            duration = get_video_duration(video_path)
            print(f'Detected video duration: {duration}s')

        # This Lambda only handles long videos (>30s)
        # Short videos are processed directly by process-upload Lambda
        if duration <= LONG_VIDEO_THRESHOLD:
            print(f'Warning: Short video ({duration}s) should not reach this Lambda')
            print('Short videos are now handled by process-upload Lambda')
            # Clean up and return
            os.remove(video_path)
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'assetId': asset_metadata.asset_id,
                    'duration': duration,
                    'message': 'Short video - no segmentation needed'
                })
            }

        # Long video processing continues below...
        print(f'Long video detected ({duration}s > {LONG_VIDEO_THRESHOLD}s), proceeding with segmentation')

        # Perform scene detection
        print('Performing scene detection...')
        scene_times = detect_scenes(video_path, duration)
        print(f'Detected {len(scene_times)-2} scene changes')

        # Optimize segment plan
        print('Optimizing segment plan...')
        segment_plan = optimize_segments(scene_times)
        print(f'Generated {len(segment_plan)} segments')

        # Process all segments
        segment_infos = []
        for i, (start_time, end_time) in enumerate(segment_plan):
            segment_info = process_video_segment(
                video_path, asset_metadata, i, start_time, end_time
            )
            segment_infos.append(segment_info)

        # Convert segment infos to response format
        segments = [
            {
                'segmentIndex': seg.segment_index,
                'startTime': seg.start_time,
                'endTime': seg.end_time,
                'duration': seg.duration,
                'assetId': seg.asset_id,
                's3Key': seg.s3_key,
                'thumbnailKey': seg.thumbnail_key
            }
            for seg in segment_infos
        ]

        # Generate and upload thumbnail for original video
        print('Generating thumbnail for original video')
        original_thumbnail_filename = f'{asset_metadata.asset_id}.jpg'
        original_thumbnail_path = f'/tmp/{original_thumbnail_filename}'
        original_thumbnail_s3_key = f'thumbnails/{original_thumbnail_filename}'

        try:
            generate_thumbnail(video_path, original_thumbnail_path)
            s3_client.upload_file(original_thumbnail_path, ASSETS_BUCKET, original_thumbnail_s3_key)
        finally:
            if os.path.exists(original_thumbnail_path):
                os.remove(original_thumbnail_path)

        # Update original video metadata in DynamoDB
        update_original_video_metadata(
            asset_metadata, duration, len(segments), original_thumbnail_s3_key
        )

        # Clean up
        os.remove(video_path)

        return {
            'statusCode': 200,
            'body': json.dumps({
                'assetId': asset_metadata.asset_id,
                'segmentCount': len(segments),
                'segments': segments,
                'success': True
            })
        }

    except Exception as e:
        print(f'Video segmentation error: {str(e)}')
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def process_video_segment(
    video_path: str,
    asset_metadata: AssetMetadata,
    segment_index: int,
    start_time: float,
    end_time: float
) -> VideoSegmentInfo:
    """
    Process a single video segment: cut, generate thumbnail, upload to S3, store metadata

    Args:
        video_path: Path to the original video file
        asset_metadata: Parent video metadata
        segment_index: Index of this segment
        start_time: Segment start time in seconds
        end_time: Segment end time in seconds

    Returns:
        VideoSegmentInfo with segment details
    """
    print(f'Processing segment {segment_index}: {start_time}s - {end_time}s')

    # Generate filenames
    segment_filename = f'{asset_metadata.asset_id}-segment-{segment_index}.mp4'
    segment_path = f'/tmp/{segment_filename}'
    thumbnail_filename = f'{asset_metadata.asset_id}-segment-{segment_index}-thumb.jpg'
    thumbnail_path = f'/tmp/{thumbnail_filename}'

    try:
        # Cut segment
        cut_segment(video_path, start_time, end_time, segment_path)

        # Generate thumbnail
        generate_thumbnail(segment_path, thumbnail_path)

        # Prepare S3 keys
        segment_s3_key = f'raw/video/segments/{asset_metadata.asset_id}/{segment_filename}'
        thumbnail_s3_key = f'thumbnails/segments/{asset_metadata.asset_id}/{thumbnail_filename}'

        # Upload segment to S3 (triggers vectorization)
        segment_id = f'{asset_metadata.asset_id}-seg-{segment_index}'
        segment_upload_timestamp = get_current_timestamp()

        print(f'Uploading segment to s3://{ASSETS_BUCKET}/{segment_s3_key}')
        s3_client.upload_file(
            segment_path,
            ASSETS_BUCKET,
            segment_s3_key,
            ExtraArgs={
                'Metadata': {
                    'asset-id': segment_id,
                    'user-id': asset_metadata.user_id,
                    'asset-type': 'video',
                    'category': asset_metadata.category,
                    'original-filename': segment_filename,
                    'upload-timestamp': str(segment_upload_timestamp),
                    'parent-asset-id': asset_metadata.asset_id
                }
            }
        )

        # Upload thumbnail to S3
        print(f'Uploading thumbnail to s3://{ASSETS_BUCKET}/{thumbnail_s3_key}')
        s3_client.upload_file(thumbnail_path, ASSETS_BUCKET, thumbnail_s3_key)

        # Write segment metadata to DynamoDB
        segment_duration = end_time - start_time
        if table:
            segment_item = {
                'assetId': segment_id,
                'fileName': segment_filename,
                'assetType': 'video',
                'category': asset_metadata.category,
                'assetS3Bucket': ASSETS_BUCKET,
                'assetS3Key': segment_s3_key,
                'vectorS3Bucket': '',  # Will be filled by process-upload Lambda
                'vectorS3Key': '',
                'uploadTimestamp': segment_upload_timestamp,
                'fileSize': os.path.getsize(segment_path),
                'mimeType': 'video/mp4',
                'userId': asset_metadata.user_id,
                'parentAssetId': asset_metadata.asset_id,
                'details': {
                    'segmentIndex': segment_index,
                    'startTime': start_time,
                    'endTime': end_time,
                    'duration': segment_duration,
                    'thumbnailS3Key': thumbnail_s3_key
                }
            }
            print(f'Writing segment metadata to DynamoDB: {segment_id}')
            # Convert floats to Decimal for DynamoDB compatibility
            segment_item = convert_floats_to_decimal(segment_item)
            table.put_item(Item=segment_item)

        # Create and return VideoSegmentInfo
        return VideoSegmentInfo(
            segment_index=segment_index,
            start_time=start_time,
            end_time=end_time,
            duration=segment_duration,
            asset_id=segment_id,
            s3_key=segment_s3_key,
            thumbnail_key=thumbnail_s3_key
        )
    finally:
        # Clean up temp files
        if os.path.exists(segment_path):
            os.remove(segment_path)
        if os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)


def update_original_video_metadata(
    asset_metadata: AssetMetadata,
    duration: float,
    segment_count: int,
    thumbnail_s3_key: str
):
    """
    Update original video metadata in DynamoDB with segmentation results

    Args:
        asset_metadata: Original video metadata
        duration: Video duration in seconds
        segment_count: Number of segments created
        thumbnail_s3_key: S3 key for video thumbnail
    """
    print(f'Updating metadata for original video: {asset_metadata.asset_id}')
    if table:
        # Convert floats to Decimal for DynamoDB compatibility
        attribute_values = convert_floats_to_decimal({
            ':isLong': True,
            ':count': segment_count,
            ':thumb': thumbnail_s3_key,
            ':dur': duration,
            ':vecBucket': '',  # Long videos are not vectorized
            ':vecKey': ''
        })

        table.update_item(
            Key={'assetId': asset_metadata.asset_id},
            UpdateExpression='SET details.isLongVideo = :isLong, '
                            'details.segmentCount = :count, '
                            'details.thumbnailS3Key = :thumb, '
                            'details.#dur = :dur, '
                            'vectorS3Bucket = :vecBucket, '
                            'vectorS3Key = :vecKey',
            ExpressionAttributeNames={
                '#dur': 'duration'
            },
            ExpressionAttributeValues=attribute_values
        )


def get_video_duration(video_path: str) -> float:
    """Get video duration using ffprobe"""
    cmd = [
        FFPROBE_PATH,
        '-v', 'error',
        '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        video_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def detect_scenes(video_path: str, duration: float) -> List[float]:
    """
    Detect scene changes using FFmpeg

    Returns:
        List of scene change timestamps (including 0 and duration)
    """
    # Run FFmpeg scene detection
    cmd = [
        FFMPEG_PATH,
        '-i', video_path,
        '-vf', "select='gt(scene,0.2)',showinfo",
        '-f', 'null',
        '-'
    ]

    # Run command and capture stderr (where showinfo outputs)
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    # Parse scene times from output
    scene_times = [0.0]  # Start with time 0

    for line in result.stdout.split('\n'):
        if 'pts_time:' in line:
            # Extract pts_time value
            parts = line.split('pts_time:')
            if len(parts) > 1:
                time_str = parts[1].split()[0]
                try:
                    scene_time = float(time_str)
                    scene_times.append(scene_time)
                except ValueError:
                    continue

    # Add duration as the last timestamp
    scene_times.append(duration)

    # Remove duplicates and sort
    scene_times = sorted(list(set(scene_times)))

    return scene_times


def optimize_segments(
    scene_times: List[float],
    min_duration: float = MIN_SEGMENT_DURATION,
    max_duration: float = MAX_SEGMENT_DURATION
) -> List[Tuple[float, float]]:
    """
    Optimize segment plan based on scene times

    Args:
        scene_times: List of scene change timestamps
        min_duration: Minimum segment duration
        max_duration: Maximum segment duration

    Returns:
        List of (start_time, end_time) tuples
    """
    segments = []
    current_start = 0.0
    i = 1

    while i < len(scene_times):
        current_end = scene_times[i]
        duration = current_end - current_start

        if duration < min_duration:
            # Try to merge with next segments until reaching min_duration
            j = i + 1
            while j < len(scene_times):
                next_end = scene_times[j]
                next_duration = next_end - current_start

                if next_duration >= min_duration and next_duration <= max_duration:
                    # Found suitable merge point
                    current_end = next_end
                    i = j
                    break
                elif next_duration > max_duration:
                    # Merging would exceed max, use previous point if exists
                    if j > i + 1:
                        current_end = scene_times[j - 1]
                        i = j - 1
                    break
                j += 1
            else:
                # Reached end, use last timestamp if within max
                if j == len(scene_times):
                    final_duration = scene_times[-1] - current_start
                    if final_duration <= max_duration:
                        current_end = scene_times[-1]
                        i = j - 1

            segments.append((current_start, current_end))
            current_start = current_end

        elif duration > max_duration:
            # Split into multiple segments
            num_splits = math.ceil(duration / max_duration)
            split_duration = duration / num_splits
            for k in range(num_splits):
                split_start = current_start + k * split_duration
                split_end = current_start + (k + 1) * split_duration
                segments.append((split_start, split_end))
            current_start = current_end

        else:
            # Duration is within acceptable range
            segments.append((current_start, current_end))
            current_start = current_end

        i += 1

    # Handle last segment if any
    if current_start < scene_times[-1]:
        last_duration = scene_times[-1] - current_start
        if last_duration < min_duration and segments:
            # Try to merge with previous segment
            prev_start, prev_end = segments[-1]
            merged_duration = scene_times[-1] - prev_start
            if merged_duration <= max_duration:
                segments[-1] = (prev_start, scene_times[-1])
            else:
                # Can't merge, keep short segment
                segments.append((current_start, scene_times[-1]))
        else:
            segments.append((current_start, scene_times[-1]))

    return segments


def cut_segment(
    input_path: str,
    start_time: float,
    end_time: float,
    output_path: str
):
    """Cut a segment from the video"""
    cmd = [
        FFMPEG_PATH,
        '-i', input_path,
        '-ss', str(start_time),
        '-to', str(end_time),
        '-c', 'copy',
        '-y',  # Overwrite output file
        output_path
    ]

    subprocess.run(cmd, check=True, capture_output=True)


def generate_thumbnail(video_path: str, output_path: str):
    """Generate thumbnail from video middle frame"""
    # Get video duration
    duration = get_video_duration(video_path)
    middle_time = duration / 2

    cmd = [
        FFMPEG_PATH,
        '-i', video_path,
        '-ss', str(middle_time),
        '-vframes', '1',
        '-q:v', '2',
        '-y',
        output_path
    ]

    subprocess.run(cmd, check=True, capture_output=True)
