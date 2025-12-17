"""
Process Upload Lambda Handler
Triggered by S3 events to generate embeddings and store metadata
"""
import json
import os
import boto3
import urllib.parse
import subprocess
from datetime import datetime
from decimal import Decimal

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import get_current_timestamp, convert_floats_to_decimal
from nova_embedding import generate_embedding, NovaEmbedding
from asset_processing import (
    get_mime_type,
    process_document_for_embedding,
    get_pdf_page_count
)
from data_models import AssetMetadata, S3Location, VectorLocation

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
lambda_client = boto3.client('lambda')

# Environment variables
VECTORS_BUCKET = os.environ.get('VECTORS_BUCKET_NAME')
VECTOR_INDEX = os.environ.get('VECTOR_INDEX_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')
VIDEO_SEGMENTATION_FUNCTION = os.environ.get('VIDEO_SEGMENTATION_FUNCTION_NAME')
PDF_PAGINATION_FUNCTION = os.environ.get('PDF_PAGINATION_FUNCTION_NAME')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None

# Constants
LONG_VIDEO_THRESHOLD = 30  # seconds
FFPROBE_PATH = '/opt/bin/ffprobe'
FFMPEG_PATH = '/opt/bin/ffmpeg'


def get_video_duration_from_path(video_path: str) -> float:
    """
    Get video duration from local file using ffprobe

    Args:
        video_path: Path to local video file

    Returns:
        Duration in seconds
    """
    cmd = [
        FFPROBE_PATH,
        '-v', 'error',
        '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        video_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    duration = float(result.stdout.strip())
    return duration


def generate_thumbnail(video_path: str, output_path: str, duration=None):
    """
    Generate thumbnail from video middle frame

    Args:
        video_path: Path to video file
        output_path: Path to save thumbnail
        duration: Optional video duration (if not provided, will be detected)
    """
    # Get video duration if not provided
    if duration is None:
        duration = get_video_duration_from_path(video_path)

    # Convert to float for calculation (handles both float and Decimal)
    middle_time = float(duration) / 2

    # Generate thumbnail at middle of video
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


def cleanup_temp_file(file_path: str):
    """
    Safely remove a temporary file if it exists

    Args:
        file_path: Path to file to remove
    """
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            print(f'Warning: Failed to remove temp file {file_path}: {str(e)}')


def process_original_video(
    asset_metadata: AssetMetadata,
    s3_location: S3Location
) -> tuple:
    """
    Process original video: detect duration, generate thumbnail for short videos,
    or delegate to segmentation Lambda for long videos

    Args:
        asset_metadata: Asset metadata
        s3_location: S3 location

    Returns:
        Tuple of (video_duration, thumbnail_s3_key)
        Returns None for long videos (processing delegated)
    """
    print(f'Original video detected, checking duration: {asset_metadata.asset_id}')

    import tempfile
    video_path = None
    thumbnail_path = None

    try:
        # Download video to temp file for processing
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as tmp_file:
            video_path = tmp_file.name

        print(f'Downloading video for processing: s3://{s3_location.bucket}/{s3_location.key}')
        s3_client.download_file(s3_location.bucket, s3_location.key, video_path)

        # Detect video duration
        video_duration = Decimal(str(get_video_duration_from_path(video_path)))
        print(f'Video duration: {video_duration}s')

        if video_duration > LONG_VIDEO_THRESHOLD:
            # Long video - delegate to video-segmentation Lambda
            print(f'Long video detected, delegating to segmentation Lambda')
            cleanup_temp_file(video_path)
            handle_long_video(asset_metadata, s3_location, video_duration)
            # Return None to signal that processing was delegated
            return None, None

        # Short video - generate thumbnail and continue to vectorization
        print(f'Short video ({video_duration}s <= {LONG_VIDEO_THRESHOLD}s), generating thumbnail')

        thumbnail_filename = f'{asset_metadata.asset_id}.jpg'
        thumbnail_path = f'/tmp/{thumbnail_filename}'
        thumbnail_s3_key = f'thumbnails/{thumbnail_filename}'

        try:
            # Pass duration to avoid redundant ffprobe call
            generate_thumbnail(video_path, thumbnail_path, duration=video_duration)
            print(f'Uploading thumbnail to s3://{s3_location.bucket}/{thumbnail_s3_key}')
            s3_client.upload_file(thumbnail_path, s3_location.bucket, thumbnail_s3_key)
            print(f'Thumbnail uploaded successfully')
            return video_duration, thumbnail_s3_key
        except Exception as thumb_error:
            print(f'Error generating/uploading thumbnail: {str(thumb_error)}')
            # Continue processing even if thumbnail fails
            return video_duration, None

    except Exception as e:
        print(f'Error processing video: {str(e)}')
        import traceback
        traceback.print_exc()
        # If duration detection fails, set to 0 and continue with vectorization
        return Decimal('0'), None

    finally:
        # Clean up temp files
        cleanup_temp_file(video_path)
        cleanup_temp_file(thumbnail_path)


def process_original_document(
    asset_metadata: AssetMetadata,
    s3_location: S3Location
) -> tuple:
    """
    Process original PDF document: detect page count and delegate to pagination Lambda
    All PDFs (regardless of page count) will be paginated for consistent handling

    Args:
        asset_metadata: Asset metadata
        s3_location: S3 location

    Returns:
        Returns (None, None) as all PDFs are delegated to pagination Lambda
    """
    # Only process PDF files
    if not asset_metadata.original_filename.lower().endswith('.pdf'):
        return None, None

    print(f'PDF document detected, checking page count: {asset_metadata.asset_id}')

    try:
        # Download PDF to check page count
        print(f'Downloading PDF for processing: s3://{s3_location.bucket}/{s3_location.key}')
        response = s3_client.get_object(Bucket=s3_location.bucket, Key=s3_location.key)
        pdf_content = response['Body'].read()

        # Get page count
        page_count = get_pdf_page_count(pdf_content)
        print(f'PDF page count: {page_count}')

        # All PDFs will be paginated - delegate to pdf-pagination Lambda
        print(f'PDF detected ({page_count} pages), delegating to pagination Lambda')
        handle_pdf_pagination(asset_metadata, s3_location, page_count)
        # Return None to signal that processing was delegated
        return None, None

    except Exception as e:
        print(f'Error processing PDF: {str(e)}')
        import traceback
        traceback.print_exc()
        # If page count detection fails, still try to delegate to pagination Lambda
        # The pagination Lambda will handle the error
        handle_pdf_pagination(asset_metadata, s3_location, 1)
        return None, None


def handle_pdf_pagination(
    asset_metadata: AssetMetadata,
    s3_location: S3Location,
    page_count: int
) -> dict:
    """
    Handle PDF by creating metadata and invoking pdf-pagination Lambda

    Args:
        asset_metadata: Asset metadata
        s3_location: S3 location
        page_count: Number of pages in PDF

    Returns:
        Processing result
    """
    print(f'PDF with {page_count} pages, delegating to pdf-pagination Lambda')

    # Create initial metadata record for PDF
    item = {
        'assetId': asset_metadata.asset_id,
        'fileName': asset_metadata.original_filename,
        'assetType': asset_metadata.asset_type,
        'category': asset_metadata.category,
        'assetS3Bucket': s3_location.bucket,
        'assetS3Key': s3_location.key,
        'vectorS3Bucket': '',  # PDFs are not vectorized directly, pages are vectorized
        'vectorS3Key': '',
        'uploadTimestamp': asset_metadata.upload_timestamp,
        'fileSize': s3_location.size,
        'mimeType': get_mime_type(asset_metadata.original_filename),
        'userId': asset_metadata.user_id,
        'details': {
            'fileSize': s3_location.size,
            'format': 'pdf',
            'pageCount': page_count
        }
    }

    if table:
        print(f'Creating initial metadata in DynamoDB: {asset_metadata.asset_id}')
        # Convert floats to Decimal for DynamoDB compatibility
        item = convert_floats_to_decimal(item)
        table.put_item(Item=item)

    # Invoke pdf-pagination Lambda asynchronously
    if PDF_PAGINATION_FUNCTION:
        payload = {
            'assetId': asset_metadata.asset_id,
            'userId': asset_metadata.user_id,
            'bucket': s3_location.bucket,
            'key': s3_location.key,
            'filename': asset_metadata.original_filename,
            'category': asset_metadata.category,
            'pageCount': page_count
        }

        print(f'Invoking pdf-pagination Lambda: {PDF_PAGINATION_FUNCTION}')
        lambda_client.invoke(
            FunctionName=PDF_PAGINATION_FUNCTION,
            InvocationType='Event',  # Asynchronous invocation
            Payload=json.dumps(payload)
        )
        print(f'PDF pagination Lambda invoked successfully')
    else:
        print('Warning: PDF_PAGINATION_FUNCTION not configured')

    return {
        'assetId': asset_metadata.asset_id,
        'filename': asset_metadata.original_filename,
        'success': True,
        's3Key': s3_location.key,
        'processing': 'delegated_to_pdf_pagination'
    }


def lambda_handler(event, context):
    """
    Lambda handler for processing S3 upload events

    Args:
        event: S3 event notification
        context: Lambda context

    Returns:
        Processing result
    """
    try:
        print(f'S3 event: {json.dumps(event)}')

        # Process each S3 record
        results = []
        for record in event.get('Records', []):
            try:
                result = process_s3_record(record)
                results.append(result)
            except Exception as e:
                print(f'Error processing record: {str(e)}')
                import traceback
                traceback.print_exc()
                results.append({
                    'success': False,
                    'error': str(e)
                })

        return {
            'statusCode': 200,
            'body': json.dumps({
                'processed': len(results),
                'results': results
            })
        }

    except Exception as e:
        print(f'Process upload handler error: {str(e)}')
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def process_s3_record(record: dict) -> dict:
    """
    Process a single S3 event record

    Args:
        record: S3 event record

    Returns:
        Processing result
    """
    # Extract S3 information
    s3_location = S3Location(
        bucket=record['s3']['bucket']['name'],
        key=urllib.parse.unquote_plus(record['s3']['object']['key']),
        size=record['s3']['object']['size']
    )

    print(f'Processing S3 object: s3://{s3_location.bucket}/{s3_location.key} ({s3_location.size} bytes)')

    # Skip thumbnail files (they don't need vectorization)
    if s3_location.key.startswith('thumbnails/'):
        print(f'Skipping thumbnail file: {s3_location.key}')
        return {
            'status': 'skipped',
            'reason': 'thumbnail file',
            'key': s3_location.key
        }

    # Get object metadata
    response = s3_client.head_object(Bucket=s3_location.bucket, Key=s3_location.key)
    s3_metadata = response.get('Metadata', {})

    # Extract and validate metadata fields
    asset_metadata = AssetMetadata(
        asset_id=s3_metadata.get('asset-id'),
        user_id=s3_metadata.get('user-id'),
        asset_type=s3_metadata.get('asset-type'),
        category=s3_metadata.get('category'),
        original_filename=s3_metadata.get('original-filename'),
        upload_timestamp=int(s3_metadata.get('upload-timestamp', get_current_timestamp())),
        parent_asset_id=s3_metadata.get('parent-asset-id')
    )

    if not all([
        asset_metadata.asset_id,
        asset_metadata.user_id,
        asset_metadata.asset_type,
        asset_metadata.category,
        asset_metadata.original_filename
    ]):
        raise ValueError(f'Missing required metadata in S3 object: {s3_location.key}')

    print(f'Asset metadata: assetId={asset_metadata.asset_id}, type={asset_metadata.asset_type}, '
          f'category={asset_metadata.category}, parentAssetId={asset_metadata.parent_asset_id}')

    # Handle original videos (not segments)
    is_original_video = (
        asset_metadata.asset_type == 'video' and
        asset_metadata.parent_asset_id is None and
        '/segments/' not in s3_location.key
    )

    video_duration = None
    thumbnail_s3_key = None
    if is_original_video:
        result = process_original_video(asset_metadata, s3_location)
        if result == (None, None):
            # Long video - processing was delegated to video-segmentation Lambda
            # Return early as there's nothing more to do
            return {
                'assetId': asset_metadata.asset_id,
                'filename': asset_metadata.original_filename,
                'success': True,
                's3Key': s3_location.key,
                'processing': 'delegated_to_video_segmentation'
            }
        video_duration, thumbnail_s3_key = result

    # Handle original PDF documents (not pages)
    is_original_pdf = (
        asset_metadata.asset_type == 'document' and
        asset_metadata.parent_asset_id is None and
        '/pages/' not in s3_location.key and
        asset_metadata.original_filename.lower().endswith('.pdf')
    )

    if is_original_pdf:
        result = process_original_document(asset_metadata, s3_location)
        if result == (None, None):
            # PDF - processing was delegated to pdf-pagination Lambda
            # Return early as there's nothing more to do
            return {
                'assetId': asset_metadata.asset_id,
                'filename': asset_metadata.original_filename,
                'success': True,
                's3Key': s3_location.key,
                'processing': 'delegated_to_pdf_pagination'
            }

    # Check if this is a PDF page (has parent_asset_id and is document type)
    is_pdf_page = (
        asset_metadata.asset_type == 'document' and
        asset_metadata.parent_asset_id is not None and
        '/pages/' in s3_location.key
    )

    # Generate embedding for all assets except long videos and original PDFs
    # (images, audio, short videos, PDF pages, other documents, and video segments)
    embedding = generate_asset_embedding(s3_location, asset_metadata)

    # Store vector in S3 Vector Store
    vector_location = store_vector_embedding(embedding, asset_metadata)

    # Prepare additional metadata details
    details = {
        'fileSize': s3_location.size,
        'format': asset_metadata.original_filename.split('.')[-1] if '.' in asset_metadata.original_filename else 'unknown'
    }

    # Add video duration and thumbnail for short videos
    if is_original_video and video_duration is not None:
        details['duration'] = video_duration
        details['isLongVideo'] = False
        if thumbnail_s3_key:
            details['thumbnailS3Key'] = thumbnail_s3_key

    # Add PDF page information
    if is_pdf_page:
        # Extract page info from S3 metadata
        page_number = s3_metadata.get('page-number')
        page_index = s3_metadata.get('page-index')
        thumbnail_s3_key = s3_metadata.get('thumbnail-s3-key')

        if page_number:
            details['pageNumber'] = int(page_number)
        if page_index:
            details['pageIndex'] = int(page_index)
        if thumbnail_s3_key:
            details['thumbnailS3Key'] = thumbnail_s3_key

    # Store or update metadata in DynamoDB
    store_asset_metadata(asset_metadata, s3_location, vector_location, details)

    return {
        'assetId': asset_metadata.asset_id,
        'filename': asset_metadata.original_filename,
        'success': True,
        's3Key': s3_location.key
    }


def handle_long_video(
    asset_metadata: AssetMetadata,
    s3_location: S3Location,
    duration
) -> dict:
    """
    Handle long video by creating metadata and invoking video-segmentation Lambda

    Args:
        asset_metadata: Asset metadata
        s3_location: S3 location
        duration: Video duration in seconds

    Returns:
        Processing result
    """
    print(f'Long video detected ({duration}s > {LONG_VIDEO_THRESHOLD}s), delegating to video-segmentation')

    # Create initial metadata record for long video
    item = {
        'assetId': asset_metadata.asset_id,
        'fileName': asset_metadata.original_filename,
        'assetType': asset_metadata.asset_type,
        'category': asset_metadata.category,
        'assetS3Bucket': s3_location.bucket,
        'assetS3Key': s3_location.key,
        'vectorS3Bucket': '',  # Long videos are not vectorized
        'vectorS3Key': '',
        'uploadTimestamp': asset_metadata.upload_timestamp,
        'fileSize': s3_location.size,
        'mimeType': get_mime_type(asset_metadata.original_filename),
        'userId': asset_metadata.user_id,
        'details': {
            'fileSize': s3_location.size,
            'format': asset_metadata.original_filename.split('.')[-1] if '.' in asset_metadata.original_filename else 'unknown',
            'duration': duration
        }
    }

    if table:
        print(f'Creating initial metadata in DynamoDB: {asset_metadata.asset_id}')
        # Convert floats to Decimal for DynamoDB compatibility
        item = convert_floats_to_decimal(item)
        table.put_item(Item=item)

    # Invoke video-segmentation Lambda asynchronously
    if VIDEO_SEGMENTATION_FUNCTION:
        try:
            payload = {
                'assetId': asset_metadata.asset_id,
                's3Key': s3_location.key,
                'userId': asset_metadata.user_id,
                'category': asset_metadata.category,
                'filename': asset_metadata.original_filename,
                'duration': float(duration)  # Convert Decimal to float for JSON serialization
            }
            lambda_client.invoke(
                FunctionName=VIDEO_SEGMENTATION_FUNCTION,
                InvocationType='Event',  # Async invocation
                Payload=json.dumps(payload)
            )
            print(f'Successfully invoked video-segmentation Lambda for: {asset_metadata.asset_id}')
        except Exception as e:
            print(f'Error invoking video-segmentation Lambda: {str(e)}')
            # Continue processing - don't fail the upload

    return {
        'assetId': asset_metadata.asset_id,
        'filename': asset_metadata.original_filename,
        'success': True,
        's3Key': s3_location.key,
        'duration': float(duration),  # Convert Decimal to float for response
        'processing': 'delegated_to_video_segmentation'
    }


def generate_asset_embedding(
    s3_location: S3Location,
    asset_metadata: AssetMetadata
) -> list:
    """
    Generate embedding for an asset based on its type

    Args:
        s3_location: S3 location
        asset_metadata: Asset metadata

    Returns:
        Embedding vector as list of floats
    """
    embedding_content = None
    embedding_content_type = asset_metadata.asset_type
    s3_uri = None

    # Strategy:
    # - Image/Audio/Video: Use S3 URI (no download needed, more efficient)
    # - Document: Download and process
    #   * PDF: Convert pages to image for DOCUMENT_IMAGE embedding
    #   * DOCX: Extract text for TEXT embedding
    #   * TXT/MD: Decode text for TEXT embedding

    # Special handling for PDF pages (converted to PNG/image files)
    # They may have asset_type='image' or 'document', but we identify them by path and parent_asset_id
    is_pdf_page = (
        asset_metadata.parent_asset_id is not None and
        '/pages/' in s3_location.key
    )

    if asset_metadata.asset_type in ['image', 'audio', 'video'] or is_pdf_page:
        # Use S3 URI for image/audio/video/pdf-pages (more efficient, no download)
        s3_uri = f's3://{s3_location.bucket}/{s3_location.key}'

        # PDF pages should use 'document' content type for DOCUMENT_IMAGE detail level
        if is_pdf_page:
            embedding_content_type = 'document'
            print(f'Using S3 URI for PDF page with DOCUMENT_IMAGE detail: {s3_uri}')
        else:
            print(f'Using S3 URI for {asset_metadata.asset_type} embedding: {s3_uri}')

        embedding_content = b''  # Dummy content (not used when s3_uri is provided)

    elif asset_metadata.asset_type == 'document':
        # Documents need to be downloaded and processed
        print(f'Downloading document for processing: {asset_metadata.original_filename}')
        file_obj = s3_client.get_object(Bucket=s3_location.bucket, Key=s3_location.key)
        file_content = file_obj['Body'].read()

        # Process document (PDF->image or text extraction)
        embedding_content, embedding_content_type = process_document_for_embedding(
            file_content,
            asset_metadata.original_filename
        )
        print(f'Document processed as {embedding_content_type} for embedding')

    else:
        # Fallback: download content for unknown types
        print(f'Fallback: downloading content for asset type {asset_metadata.asset_type}')
        file_obj = s3_client.get_object(Bucket=s3_location.bucket, Key=s3_location.key)
        embedding_content = file_obj['Body'].read()

    # Generate embedding using Amazon Nova
    print(f'Generating embedding for {asset_metadata.original_filename}')
    embedding = generate_embedding(
        content=embedding_content,
        content_type=embedding_content_type,
        embedding_purpose=NovaEmbedding.PURPOSE_GENERIC_INDEX,
        region=AWS_REGION,
        s3_uri=s3_uri
    )

    return embedding


def store_vector_embedding(
    embedding: list,
    asset_metadata: AssetMetadata
) -> VectorLocation:
    """
    Store vector embedding in S3 Vector Store

    Args:
        embedding: Embedding vector
        asset_metadata: Asset metadata

    Returns:
        Vector storage location
    """
    print(f'Storing vector with {len(embedding)} dimensions')

    try:
        s3_vectors_client = boto3.client('s3vectors')

        # Prepare vector metadata
        vector_metadata = {
            'assetId': asset_metadata.asset_id,
            'assetType': asset_metadata.asset_type,
            'category': asset_metadata.category,
            'fileName': asset_metadata.original_filename,
            'uploadTimestamp': str(asset_metadata.upload_timestamp)
        }

        # Store vector in S3 Vectors
        s3_vectors_client.put_vectors(
            vectorBucketName=VECTORS_BUCKET,
            indexName=VECTOR_INDEX,
            vectors=[{
                'key': asset_metadata.asset_id,
                'data': {'float32': embedding},
                'metadata': vector_metadata
            }]
        )
        print(f'Successfully stored vector in S3 Vectors: {asset_metadata.asset_id}')

    except Exception as e:
        print(f'Error storing vector in S3 Vectors: {str(e)}')
        import traceback
        traceback.print_exc()
        # Continue execution - don't fail the entire upload if vector storage fails

    return VectorLocation(bucket=VECTORS_BUCKET, key=asset_metadata.asset_id)


def store_asset_metadata(
    asset_metadata: AssetMetadata,
    s3_location: S3Location,
    vector_location: VectorLocation,
    details: dict
):
    """
    Store or update asset metadata in DynamoDB

    Args:
        asset_metadata: Asset metadata
        s3_location: S3 location
        vector_location: Vector storage location
        details: Additional metadata details
    """
    if not table:
        return

    # Check if this is a PDF page (has parent_asset_id and asset_type is 'document')
    is_pdf_page = (
        asset_metadata.parent_asset_id and
        asset_metadata.asset_type == 'document' and
        '/pages/' in s3_location.key
    )

    if asset_metadata.parent_asset_id and not is_pdf_page:
        # For video segments, update existing record with vector info
        # (segment metadata was already created by video-segmentation Lambda)
        print(f'Updating segment vector info in DynamoDB: {asset_metadata.asset_id}')
        table.update_item(
            Key={'assetId': asset_metadata.asset_id},
            UpdateExpression='SET vectorS3Bucket = :bucket, vectorS3Key = :key',
            ExpressionAttributeValues={
                ':bucket': vector_location.bucket,
                ':key': vector_location.key
            }
        )
    else:
        # Original asset (image, audio, short video, document) or PDF page
        item = {
            'assetId': asset_metadata.asset_id,
            'fileName': asset_metadata.original_filename,
            'assetType': asset_metadata.asset_type,
            'category': asset_metadata.category,
            'assetS3Bucket': s3_location.bucket,
            'assetS3Key': s3_location.key,
            'vectorS3Bucket': vector_location.bucket,
            'vectorS3Key': vector_location.key,
            'uploadTimestamp': asset_metadata.upload_timestamp,
            'fileSize': s3_location.size,
            'mimeType': get_mime_type(asset_metadata.original_filename),
            'userId': asset_metadata.user_id,
            'details': details
        }

        # Add parentAssetId for PDF pages
        if is_pdf_page:
            item['parentAssetId'] = asset_metadata.parent_asset_id
            print(f'Storing PDF page metadata in DynamoDB: {asset_metadata.asset_id} (parent: {asset_metadata.parent_asset_id})')
        else:
            print(f'Storing metadata in DynamoDB: {asset_metadata.asset_id}')

        # Convert floats to Decimal for DynamoDB compatibility
        item = convert_floats_to_decimal(item)
        table.put_item(Item=item)
