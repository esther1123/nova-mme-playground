"""
Search Temp Upload Lambda Handler
Generates presigned URLs for uploading search query files to temporary S3 location
"""
import json
import os
import boto3
import uuid

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import (
    create_response,
    create_error_response,
    extract_user_id,
    sanitize_filename,
    get_current_timestamp
)

# Initialize AWS clients
s3_client = boto3.client('s3')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
UPLOAD_EXPIRATION = int(os.environ.get('UPLOAD_EXPIRATION', '3600'))  # 1 hour default


def lambda_handler(event, context):
    """
    Lambda handler for search temp file upload presigned URL generation

    Args:
        event: API Gateway event
        context: Lambda context

    Returns:
        API Gateway response with presigned URL and S3 URI
    """
    try:
        print(f'Search temp upload request: {json.dumps(event)}')

        # Extract request data
        body = json.loads(event.get('body', '{}'))

        # Extract user ID from JWT claims
        user_id = extract_user_id(event)

        # Validate required fields
        if 'filename' not in body or 'queryType' not in body:
            return create_error_response(400, 'Missing required fields: filename, queryType')

        filename = body['filename']
        query_type = body['queryType']
        file_size = body.get('fileSize', 0)

        # Validate query type
        valid_query_types = ['image', 'audio', 'video', 'document']
        if query_type not in valid_query_types:
            return create_error_response(400, f'Invalid query type: {query_type}. Must be one of: {valid_query_types}')

        # Generate unique temp ID
        temp_id = str(uuid.uuid4())

        # Sanitize filename
        safe_filename = sanitize_filename(filename)

        # Create S3 key in temp folder
        timestamp = get_current_timestamp()
        s3_key = f'temp/search/{user_id}/{timestamp}_{temp_id}_{safe_filename}'

        # Determine content type based on query type
        content_type_map = {
            'image': 'image/*',
            'audio': 'audio/*',
            'video': 'video/*',
            'document': 'application/pdf'
        }
        content_type = content_type_map.get(query_type, 'application/octet-stream')

        # Generate presigned URL for upload
        presigned_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': ASSETS_BUCKET,
                'Key': s3_key,
                'ContentType': content_type,
                'Metadata': {
                    'temp-id': temp_id,
                    'user-id': user_id,
                    'query-type': query_type,
                    'original-filename': filename,
                    'upload-timestamp': str(timestamp),
                    'purpose': 'search-query'
                }
            },
            ExpiresIn=UPLOAD_EXPIRATION,
            HttpMethod='PUT'
        )

        # Create S3 URI for Bedrock
        s3_uri = f's3://{ASSETS_BUCKET}/{s3_key}'

        return create_response({
            'presignedUrl': presigned_url,
            's3Uri': s3_uri,
            's3Key': s3_key,
            's3Bucket': ASSETS_BUCKET,
            'tempId': temp_id,
            'expiresIn': UPLOAD_EXPIRATION
        }, 200)

    except Exception as e:
        print(f'Search temp upload handler error: {str(e)}')
        return create_error_response(500, str(e), 'SEARCH_TEMP_UPLOAD_FAILED')
