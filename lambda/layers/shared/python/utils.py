"""
Shared utility functions for Lambda handlers
"""
import json
import decimal
from typing import Dict, Any, Optional
from datetime import datetime


def create_response(data: Any, status_code: int = 200) -> Dict[str, Any]:
    """
    Create a standardized API response

    Args:
        data: Response data
        status_code: HTTP status code

    Returns:
        API Gateway response object
    """
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
            'Access-Control-Allow-Methods': 'GET,POST,OPTIONS'
        },
        'body': json.dumps({
            'success': True,
            'data': data
        }, default=decimal_default)
    }


def create_error_response(status_code: int, error_message: str, error_code: Optional[str] = None) -> Dict[str, Any]:
    """
    Create a standardized error response

    Args:
        status_code: HTTP status code
        error_message: Error message
        error_code: Optional error code

    Returns:
        API Gateway error response object
    """
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
            'Access-Control-Allow-Methods': 'GET,POST,OPTIONS'
        },
        'body': json.dumps({
            'success': False,
            'error': {
                'code': error_code or f'ERROR_{status_code}',
                'message': error_message
            }
        })
    }


def extract_user_id(event: Dict[str, Any]) -> str:
    """
    Extract user ID from Cognito JWT claims in the event

    Args:
        event: API Gateway event object

    Returns:
        User ID (Cognito sub)

    Raises:
        ValueError: If user ID cannot be extracted
    """
    try:
        # For HTTP API with JWT authorizer
        authorizer = event.get('requestContext', {}).get('authorizer', {})
        jwt_claims = authorizer.get('jwt', {}).get('claims', {})

        user_id = jwt_claims.get('sub')
        if not user_id:
            # Fallback for REST API
            user_id = authorizer.get('claims', {}).get('sub')

        if not user_id:
            raise ValueError('User ID not found in JWT claims')

        return user_id
    except Exception as e:
        raise ValueError(f'Failed to extract user ID: {str(e)}')


def decimal_default(obj):
    """
    JSON encoder for DynamoDB Decimal types
    """
    if isinstance(obj, decimal.Decimal):
        if obj % 1 == 0:
            return int(obj)
        else:
            return float(obj)
    raise TypeError(f'Object of type {type(obj)} is not JSON serializable')


def convert_decimal(obj: Any) -> Any:
    """
    Recursively convert Decimal types to int/float for JSON serialization

    Args:
        obj: Object to convert

    Returns:
        Converted object
    """
    if isinstance(obj, list):
        return [convert_decimal(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: convert_decimal(value) for key, value in obj.items()}
    elif isinstance(obj, decimal.Decimal):
        if obj % 1 == 0:
            return int(obj)
        else:
            return float(obj)
    return obj


def convert_floats_to_decimal(obj: Any) -> Any:
    """
    Recursively convert float values to Decimal for DynamoDB compatibility

    DynamoDB does not support Python float types - it requires Decimal types for numeric values.
    Use this function before writing data to DynamoDB via put_item or update_item.

    Args:
        obj: Object to convert (dict, list, or primitive)

    Returns:
        Object with all floats converted to Decimal
    """
    if isinstance(obj, dict):
        return {k: convert_floats_to_decimal(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_floats_to_decimal(item) for item in obj]
    elif isinstance(obj, float):
        return decimal.Decimal(str(obj))
    else:
        return obj


def generate_presigned_url(s3_client, bucket: str, key: str, expiration: int = 3600, download: bool = False, filename: str = None) -> str:
    """
    Generate a presigned URL for S3 object access

    Args:
        s3_client: boto3 S3 client
        bucket: S3 bucket name
        key: S3 object key
        expiration: URL expiration time in seconds (default 1 hour)
        download: If True, set Content-Disposition to attachment (force download)
        filename: Optional filename for download (defaults to original filename)

    Returns:
        Presigned URL
    """
    try:
        # Get file extension to determine content type
        file_ext = key.split('.')[-1].lower() if '.' in key else ''

        # Build parameters for presigned URL
        params = {
            'Bucket': bucket,
            'Key': key
        }

        # Add ResponseContentType for video and audio files to ensure proper playback
        # This overrides S3's stored Content-Type if it's incorrect
        content_type_map = {
            # Video formats
            'mp4': 'video/mp4',
            'webm': 'video/webm',
            'ogg': 'video/ogg',
            'mov': 'video/quicktime',
            'avi': 'video/x-msvideo',
            'mkv': 'video/x-matroska',
            'm4v': 'video/x-m4v',
            # Audio formats
            'mp3': 'audio/mpeg',
            'wav': 'audio/wav',
            'ogg': 'audio/ogg',
            'm4a': 'audio/mp4',
            'flac': 'audio/flac',
        }

        if file_ext in content_type_map:
            params['ResponseContentType'] = content_type_map[file_ext]

        # Add Content-Disposition for download
        if download:
            # Use provided filename or extract from key
            if not filename:
                filename = key.split('/')[-1]
            params['ResponseContentDisposition'] = f'attachment; filename="{filename}"'

        url = s3_client.generate_presigned_url(
            'get_object',
            Params=params,
            ExpiresIn=expiration
        )
        return url
    except Exception as e:
        print(f'Error generating presigned URL: {str(e)}')
        return ''


def get_current_timestamp() -> int:
    """
    Get current Unix timestamp

    Returns:
        Unix timestamp (seconds)
    """
    return int(datetime.now().timestamp())


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename for S3 storage

    Args:
        filename: Original filename

    Returns:
        Sanitized filename
    """
    # Remove or replace invalid characters
    import re
    # Keep alphanumeric, dots, hyphens, underscores
    sanitized = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    return sanitized


def validate_asset_type(asset_type: str) -> bool:
    """
    Validate asset type

    Args:
        asset_type: Asset type to validate

    Returns:
        True if valid, False otherwise
    """
    valid_types = ['document', 'image', 'audio', 'video']
    return asset_type in valid_types
