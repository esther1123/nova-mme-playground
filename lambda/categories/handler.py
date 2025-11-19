"""
Categories Lambda Handler
Returns list of unique categories from all assets
"""
import json
import os
import boto3

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import (
    create_response,
    create_error_response,
    convert_decimal
)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')

# Environment variables
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None


def lambda_handler(event, context):
    """
    Lambda handler for retrieving unique categories

    Returns:
        API Gateway response with sorted list of unique categories
    """
    try:
        print('Categories request')

        if not table:
            return create_error_response(500, 'Metadata table not configured')

        # Scan table to get all unique categories
        # Note: In production, this should use a more efficient approach
        # like maintaining a separate categories table or caching
        categories = set()
        last_key = None

        while True:
            scan_params = {
                'ProjectionExpression': 'category'
            }

            if last_key:
                scan_params['ExclusiveStartKey'] = last_key

            response = table.scan(**scan_params)

            # Extract categories
            for item in response.get('Items', []):
                category = item.get('category')
                if category:
                    categories.add(category)

            # Check if more pages
            last_key = response.get('LastEvaluatedKey')
            if not last_key:
                break

        # Convert to sorted list
        sorted_categories = sorted(list(categories))

        return create_response({
            'categories': sorted_categories,
            'count': len(sorted_categories)
        }, 200)

    except Exception as e:
        print(f'Categories handler error: {str(e)}')
        return create_error_response(500, str(e), 'CATEGORIES_FETCH_FAILED')
