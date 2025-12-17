"""
Upload Lambda Handler
Handles asset file uploads to S3 for small files (<=5MB)

This Lambda only uploads files to S3 with metadata.
Embedding generation and metadata storage are handled asynchronously
by Process-Upload Lambda via S3 event notification.
"""
import json
import base64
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
from asset_processing import (
    get_mime_type,
    validate_file_size
)

# Initialize AWS clients (outside handler for connection reuse)
s3_client = boto3.client('s3')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')


def lambda_handler(event, context):
    """
    Lambda handler for asset upload

    Args:
        event: API Gateway event
        context: Lambda context

    Returns:
        API Gateway response
    """
    try:
        print(f'Upload request: {json.dumps(event)}')

        # Extract request data
        body = json.loads(event.get('body', '{}'))

        # Extract user ID from JWT claims
        user_id = extract_user_id(event)

        # Validate required fields
        if 'files' not in body or 'assetType' not in body or 'category' not in body:
            return create_error_response(400, 'Missing required fields: files, assetType, category')

        files = body['files']
        asset_type = body['assetType']
        category = body['category']

        # Validate asset type
        if not validate_asset_type(asset_type):
            return create_error_response(400, f'Invalid asset type: {asset_type}')

        # Process uploads
        results = []
        for file_data in files:
            try:
                result = process_file_upload(
                    file_data=file_data,
                    asset_type=asset_type,
                    category=category,
                    user_id=user_id
                )
                results.append(result)
            except Exception as e:
                print(f'Error processing file: {str(e)}')
                results.append({
                    'filename': file_data.get('filename', 'unknown'),
                    'success': False,
                    'error': str(e)
                })

        return create_response({
            'uploadedAssets': results,
            'totalUploaded': len([r for r in results if r.get('success')])
        }, 200)

    except Exception as e:
        print(f'Upload handler error: {str(e)}')
        return create_error_response(500, str(e), 'UPLOAD_FAILED')


def process_file_upload(file_data: dict, asset_type: str, category: str, user_id: str) -> dict:
    """
    Process a single file upload

    Args:
        file_data: File data including filename and content (base64)
        asset_type: Type of asset
        category: User-defined category
        user_id: User ID

    Returns:
        Upload result dictionary
    """
    filename = file_data.get('filename')
    content_base64 = file_data.get('content')  # Base64 encoded file content

    if not filename or not content_base64:
        raise ValueError('File data must include filename and content')

    # Decode file content
    file_content = base64.b64decode(content_base64)
    file_size = len(file_content)

    # Validate file size
    if not validate_file_size(file_size, asset_type):
        raise ValueError(f'File size exceeds limit for {asset_type}')

    # Generate asset ID
    asset_id = str(uuid.uuid4())

    # Sanitize filename
    safe_filename = sanitize_filename(filename)

    # Create S3 key
    # Use 'raw/' prefix for assets that need processing
    timestamp = get_current_timestamp()
    s3_key = f'raw/{asset_type}/{category}/{timestamp}_{safe_filename}'

    # Upload to S3 with metadata for Process-Upload Lambda to use
    print(f'Uploading to S3: {ASSETS_BUCKET}/{s3_key}')
    s3_client.put_object(
        Bucket=ASSETS_BUCKET,
        Key=s3_key,
        Body=file_content,
        ContentType=get_mime_type(filename),
        Metadata={
            'asset-id': asset_id,
            'user-id': user_id,
            'asset-type': asset_type,
            'category': category,
            'original-filename': filename,
            'upload-timestamp': str(timestamp)
        }
    )

    print(f'File uploaded successfully. Embedding will be processed asynchronously by S3 event trigger.')

    # Note: Embedding generation and vector storage will be handled by Process-Upload Lambda
    # which is triggered by the S3 OBJECT_CREATED event

    return {
        'assetId': asset_id,
        'filename': filename,
        'success': True,
        'uploadTimestamp': timestamp
    }
