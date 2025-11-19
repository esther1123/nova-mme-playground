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

        # Generate presigned URLs for each asset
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
