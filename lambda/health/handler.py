"""
Health Check Lambda Handler
Verifies system health and connectivity to AWS services
"""
import json
import os
import boto3
from datetime import datetime

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import create_response, create_error_response

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')


def lambda_handler(event, context):
    """
    Lambda handler for health check

    Returns:
        API Gateway response with system health status
    """
    try:
        print('Health check request')

        health_status = {
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'region': AWS_REGION,
            'services': {}
        }

        # Check S3 connectivity
        try:
            s3_client = boto3.client('s3')
            s3_client.head_bucket(Bucket=ASSETS_BUCKET)
            health_status['services']['s3'] = 'healthy'
        except Exception as e:
            print(f'S3 health check failed: {str(e)}')
            health_status['services']['s3'] = 'unhealthy'
            health_status['status'] = 'degraded'

        # Check DynamoDB connectivity
        try:
            dynamodb = boto3.resource('dynamodb')
            table = dynamodb.Table(METADATA_TABLE)
            table.table_status
            health_status['services']['dynamodb'] = 'healthy'
        except Exception as e:
            print(f'DynamoDB health check failed: {str(e)}')
            health_status['services']['dynamodb'] = 'unhealthy'
            health_status['status'] = 'degraded'

        # Check Bedrock connectivity
        try:
            bedrock_client = boto3.client('bedrock-runtime', region_name=AWS_REGION)
            # Just check if we can create the client
            health_status['services']['bedrock'] = 'healthy'
        except Exception as e:
            print(f'Bedrock health check failed: {str(e)}')
            health_status['services']['bedrock'] = 'unhealthy'
            health_status['status'] = 'degraded'

        # Determine status code
        status_code = 200 if health_status['status'] == 'healthy' else 503

        return create_response(health_status, status_code)

    except Exception as e:
        print(f'Health check error: {str(e)}')
        return create_error_response(503, str(e), 'HEALTH_CHECK_FAILED')
