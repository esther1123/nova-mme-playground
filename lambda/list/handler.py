"""
List Lambda Handler
Retrieves and lists assets by type with pagination
"""
import json
import os
import boto3
from boto3.dynamodb.conditions import Key

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import (
    create_response,
    create_error_response,
    extract_user_id,
    convert_decimal,
    generate_presigned_url
)

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None


def lambda_handler(event, context):
    """
    Lambda handler for listing assets

    Query Parameters:
        - assetType (required): Type of asset to list
        - limit (optional): Number of items per page (default: 10)
        - lastKey (optional): Pagination token

    Returns:
        API Gateway response with asset list
    """
    try:
        print(f'List request: {json.dumps(event)}')

        # Extract query parameters
        params = event.get('queryStringParameters') or {}
        asset_type = params.get('assetType')
        limit = int(params.get('limit', 10))
        last_key_str = params.get('lastKey')

        # Validate required parameters
        if not asset_type:
            return create_error_response(400, 'Missing required parameter: assetType')

        # Validate asset type
        valid_types = ['document', 'image', 'audio', 'video']
        if asset_type not in valid_types:
            return create_error_response(400, f'Invalid asset type. Must be one of: {valid_types}')

        # Parse lastKey if provided
        last_key = None
        if last_key_str:
            try:
                last_key = json.loads(last_key_str)
            except Exception as e:
                print(f'Error parsing lastKey: {str(e)}')
                return create_error_response(400, 'Invalid lastKey format')

        # Query DynamoDB using AssetTypeIndex
        query_params = {
            'IndexName': 'AssetTypeIndex',
            'KeyConditionExpression': Key('assetType').eq(asset_type),
            'ScanIndexForward': False,  # Descending order (newest first)
            'Limit': min(limit, 50)  # Cap at 50 items
        }

        if last_key:
            query_params['ExclusiveStartKey'] = last_key

        response = table.query(**query_params)

        # Get items and convert Decimal types
        items = convert_decimal(response.get('Items', []))

        # For videos, filter out segments (only show original videos)
        # and fetch segment details for each original video
        if asset_type == 'video':
            items = process_video_items(items)
        elif asset_type == 'document':
            # For documents, filter out PDF pages (only show original PDFs)
            items = process_document_items(items)
        else:
            # Generate presigned URLs for non-video, non-document assets
            for item in items:
                s3_key = item.get('assetS3Key')
                if s3_key:
                    item['presignedUrl'] = generate_presigned_url(
                        s3_client,
                        ASSETS_BUCKET,
                        s3_key,
                        expiration=3600  # 1 hour
                    )

        # Get total count for this asset type (without limit)
        # Only compute total count if limit is small (likely for count queries)
        total_count = None
        if limit <= 5:
            if asset_type in ['video', 'document']:
                # For videos and documents, we need to count only originals (exclude segments/pages)
                # DynamoDB doesn't support NOT EXISTS in KeyConditionExpression,
                # so we need to query all items and filter in code
                count_response = table.query(
                    IndexName='AssetTypeIndex',
                    KeyConditionExpression=Key('assetType').eq(asset_type),
                    ProjectionExpression='assetId, parentAssetId'
                )
                all_items = count_response.get('Items', [])
                # Count only items without parentAssetId (originals)
                total_count = sum(1 for item in all_items if not item.get('parentAssetId'))
            else:
                count_response = table.query(
                    IndexName='AssetTypeIndex',
                    KeyConditionExpression=Key('assetType').eq(asset_type),
                    Select='COUNT'
                )
                total_count = count_response.get('Count', 0)

        # Get pagination token
        next_last_key = response.get('LastEvaluatedKey')
        # Convert Decimal types in lastKey before JSON serialization
        if next_last_key:
            next_last_key = convert_decimal(next_last_key)

        result = {
            'assets': items,
            'count': len(items),
            'totalCount': total_count,
            'lastKey': json.dumps(next_last_key) if next_last_key else None
        }

        return create_response(result, 200)

    except Exception as e:
        print(f'List handler error: {str(e)}')
        return create_error_response(500, str(e), 'LIST_FAILED')


def process_document_items(document_items):
    """
    Process document items:
    - Filter out PDF pages (only keep original PDFs)
    - Add presigned URLs for first page thumbnail

    Args:
        document_items: List of document items from DynamoDB query

    Returns:
        List of processed document items
    """
    if not document_items:
        return []

    print(f'Processing {len(document_items)} document items')

    # Filter to only original documents (no parentAssetId)
    original_docs = [
        item for item in document_items
        if not item.get('parentAssetId')
    ]

    print(f'Found {len(original_docs)} original documents (PDF pages filtered out)')

    # For each document, add presigned URLs
    for doc in original_docs:
        # Add presigned URL for document download
        s3_key = doc.get('assetS3Key')
        if s3_key:
            doc['presignedUrl'] = generate_presigned_url(
                s3_client,
                ASSETS_BUCKET,
                s3_key,
                expiration=3600
            )
            # Also generate a download URL with attachment disposition
            doc['downloadUrl'] = generate_presigned_url(
                s3_client,
                ASSETS_BUCKET,
                s3_key,
                expiration=3600,
                download=True,
                filename=doc.get('fileName')
            )

        # For PDFs, add first page thumbnail
        # Check if this is a PDF with pages
        page_count = doc.get('details', {}).get('pageCount')
        if page_count and page_count > 0:
            # Get pages array from details
            pages = doc.get('details', {}).get('pages', [])
            if pages and len(pages) > 0:
                # Get first page thumbnail
                first_page = pages[0]
                thumbnail_key = first_page.get('thumbnailS3Key')
                if thumbnail_key:
                    doc['thumbnailPresignedUrl'] = generate_presigned_url(
                        s3_client,
                        ASSETS_BUCKET,
                        thumbnail_key,
                        expiration=3600
                    )
                    print(f'Added first page thumbnail for PDF: {doc["assetId"]}')

    return original_docs


def process_video_items(video_items):
    """
    Process video items:
    - Filter out segments (only keep original videos)
    - Fetch segments for each original video
    - Add presigned URLs for thumbnails

    Args:
        video_items: List of video items from DynamoDB query

    Returns:
        List of processed video items with segment details
    """
    if not video_items:
        return []

    print(f'Processing {len(video_items)} video items')

    # Filter to only original videos (no parentAssetId)
    original_videos = [
        item for item in video_items
        if not item.get('parentAssetId')
    ]

    print(f'Found {len(original_videos)} original videos')

    # For each original video, fetch its segments
    for video in original_videos:
        video_id = video['assetId']

        # Add presigned URL for original video (for playback)
        s3_key = video.get('assetS3Key')
        if s3_key:
            video['presignedUrl'] = generate_presigned_url(
                s3_client,
                ASSETS_BUCKET,
                s3_key,
                expiration=3600
            )
            # Also generate a download URL with attachment disposition
            video['downloadUrl'] = generate_presigned_url(
                s3_client,
                ASSETS_BUCKET,
                s3_key,
                expiration=3600,
                download=True,
                filename=video.get('fileName')
            )

        # Add presigned URL for video thumbnail if it exists
        thumbnail_key = video.get('details', {}).get('thumbnailS3Key')
        if thumbnail_key:
            video['thumbnailPresignedUrl'] = generate_presigned_url(
                s3_client,
                ASSETS_BUCKET,
                thumbnail_key,
                expiration=3600
            )

        # Check if this is a long video with segments
        is_long_video = video.get('details', {}).get('isLongVideo', False)

        if is_long_video:
            # Query segments using ParentAssetIdIndex GSI
            print(f'Fetching segments for long video: {video_id}')

            try:
                segments_response = table.query(
                    IndexName='ParentAssetIdIndex',
                    KeyConditionExpression=Key('parentAssetId').eq(video_id),
                    ScanIndexForward=True  # Ascending order by uploadTimestamp
                )

                segments = convert_decimal(segments_response.get('Items', []))

                # Sort segments by segmentIndex (in case uploadTimestamp order differs)
                segments.sort(key=lambda s: s.get('details', {}).get('segmentIndex', 0))

                # Add presigned URLs for segment thumbnails and videos
                processed_segments = []
                for segment in segments:
                    segment_thumbnail_key = segment.get('details', {}).get('thumbnailS3Key')
                    if segment_thumbnail_key:
                        segment['thumbnailPresignedUrl'] = generate_presigned_url(
                            s3_client,
                            ASSETS_BUCKET,
                            segment_thumbnail_key,
                            expiration=3600
                        )

                    segment_s3_key = segment.get('assetS3Key')
                    if segment_s3_key:
                        segment['presignedUrl'] = generate_presigned_url(
                            s3_client,
                            ASSETS_BUCKET,
                            segment_s3_key,
                            expiration=3600
                        )

                    processed_segments.append({
                        'assetId': segment['assetId'],
                        'segmentIndex': segment.get('details', {}).get('segmentIndex', 0),
                        'startTime': segment.get('details', {}).get('startTime', 0),
                        'endTime': segment.get('details', {}).get('endTime', 0),
                        'duration': segment.get('details', {}).get('duration', 0),
                        'thumbnailKey': segment.get('details', {}).get('thumbnailS3Key'),
                        'thumbnailPresignedUrl': segment.get('thumbnailPresignedUrl'),
                        'presignedUrl': segment.get('presignedUrl')
                    })

                video['segments'] = processed_segments
                print(f'Added {len(processed_segments)} segments to video {video_id}')

            except Exception as e:
                print(f'Error fetching segments for video {video_id}: {str(e)}')
                video['segments'] = []
        else:
            # Short video - no segments
            video['segments'] = []

    return original_videos
