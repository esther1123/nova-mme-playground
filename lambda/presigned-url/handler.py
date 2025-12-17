"""
Presigned URL Lambda Handler
Generates presigned URLs for direct S3 uploads
"""
import json
import os
import boto3
import uuid
from datetime import datetime

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import (
    create_response,
    create_error_response,
    extract_user_id,
    sanitize_filename,
    validate_asset_type,
    get_current_timestamp
)
from asset_processing import get_mime_type, validate_file_size

# Initialize AWS clients
s3_client = boto3.client('s3')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
UPLOAD_EXPIRATION = int(os.environ.get('UPLOAD_EXPIRATION', '3600'))  # 1 hour default


def lambda_handler(event, context):
    """
    Lambda handler for presigned URL generation

    Args:
        event: API Gateway event
        context: Lambda context

    Returns:
        API Gateway response with presigned URL
    """
    try:
        print(f'Presigned URL request: {json.dumps(event)}')

        # Extract request data
        body = json.loads(event.get('body', '{}'))

        # Extract user ID from JWT claims
        user_id = extract_user_id(event)

        # Validate required fields
        if 'filename' not in body or 'assetType' not in body or 'category' not in body:
            return create_error_response(400, 'Missing required fields: filename, assetType, category')

        filename = body['filename']
        asset_type = body['assetType']
        category = body['category']
        file_size = body.get('fileSize', 0)

        # Validate asset type
        if not validate_asset_type(asset_type):
            return create_error_response(400, f'Invalid asset type: {asset_type}')

        # Validate file size
        if not validate_file_size(file_size, asset_type):
            return create_error_response(400, f'File size {file_size} exceeds limit for {asset_type}')

        # Generate asset ID
        asset_id = str(uuid.uuid4())

        # Sanitize filename
        safe_filename = sanitize_filename(filename)

        # Create S3 key
        # Use 'raw/' prefix for assets that need processing
        # This triggers S3 event notification to process-upload Lambda
        timestamp = get_current_timestamp()
        s3_key = f'raw/{asset_type}/{category}/{timestamp}_{safe_filename}'

        # Generate presigned URL for upload
        presigned_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': ASSETS_BUCKET,
                'Key': s3_key,
                'ContentType': get_mime_type(filename),
                'Metadata': {
                    'asset-id': asset_id,
                    'user-id': user_id,
                    'asset-type': asset_type,
                    'category': category,
                    'original-filename': filename,
                    'upload-timestamp': str(timestamp)
                }
            },
            ExpiresIn=UPLOAD_EXPIRATION,
            HttpMethod='PUT'
        )

        return create_response({
            'presignedUrl': presigned_url,
            'assetId': asset_id,
            's3Key': s3_key,
            's3Bucket': ASSETS_BUCKET,
            'expiresIn': UPLOAD_EXPIRATION
        }, 200)

    except Exception as e:
        print(f'Presigned URL handler error: {str(e)}')
        return create_error_response(500, str(e), 'PRESIGNED_URL_FAILED')
