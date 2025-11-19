"""
Process Upload Lambda Handler
Triggered by S3 events to generate embeddings and store metadata
"""
import json
import os
import boto3
import urllib.parse
from datetime import datetime

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import get_current_timestamp
from nova_embedding import generate_embedding, NovaEmbedding
from asset_processing import (
    extract_metadata,
    get_mime_type,
    process_document_for_embedding
)

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
VECTORS_BUCKET = os.environ.get('VECTORS_BUCKET_NAME')
VECTOR_INDEX = os.environ.get('VECTOR_INDEX_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None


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
    bucket = record['s3']['bucket']['name']
    key = urllib.parse.unquote_plus(record['s3']['object']['key'])
    size = record['s3']['object']['size']

    print(f'Processing S3 object: s3://{bucket}/{key} ({size} bytes)')

    # Get object metadata
    response = s3_client.head_object(Bucket=bucket, Key=key)
    metadata = response.get('Metadata', {})

    # Extract metadata fields
    asset_id = metadata.get('asset-id')
    user_id = metadata.get('user-id')
    asset_type = metadata.get('asset-type')
    category = metadata.get('category')
    original_filename = metadata.get('original-filename')
    upload_timestamp = int(metadata.get('upload-timestamp', get_current_timestamp()))

    if not all([asset_id, user_id, asset_type, category, original_filename]):
        raise ValueError(f'Missing required metadata in S3 object: {key}')

    print(f'Asset metadata: assetId={asset_id}, type={asset_type}, category={category}')

    # Determine processing strategy based on asset type
    embedding_content = None
    embedding_content_type = asset_type
    s3_uri = None

    # Strategy:
    # - Image/Audio/Video: Use S3 URI (no processing needed, more efficient)
    # - Document: Must download and process
    #   * PDF: Convert first page to image for DOCUMENT_IMAGE embedding
    #   * DOCX: Extract text for TEXT embedding
    #   * TXT/MD: Decode text for TEXT embedding

    if asset_type in ['image', 'audio', 'video']:
        # Use S3 URI for all image/audio/video files (no processing needed)
        s3_uri = f's3://{bucket}/{key}'
        print(f'Using S3 URI for {asset_type} embedding: {s3_uri}')
        # Set dummy content (won't be used when s3_uri is provided)
        embedding_content = b''

    elif asset_type == 'document':
        # All documents need to be downloaded and processed
        # - PDF: Convert to image (first page)
        # - DOCX/TXT/MD: Extract text
        print(f'Downloading document for processing: {original_filename}')
        file_obj = s3_client.get_object(Bucket=bucket, Key=key)
        file_content = file_obj['Body'].read()

        # Process document (PDF->image or text extraction)
        processed_content, processed_type = process_document_for_embedding(
            file_content,
            original_filename
        )
        embedding_content = processed_content
        embedding_content_type = processed_type
        print(f'Document processed as {processed_type} for embedding')
    else:
        # Fallback: download content
        print(f'Fallback: downloading content for asset type {asset_type}')
        file_obj = s3_client.get_object(Bucket=bucket, Key=key)
        embedding_content = file_obj['Body'].read()

    # Generate embedding
    print(f'Generating embedding for {original_filename}')
    embedding = generate_embedding(
        content=embedding_content,
        content_type=embedding_content_type,
        embedding_purpose=NovaEmbedding.PURPOSE_GENERIC_INDEX,
        region=AWS_REGION,
        s3_uri=s3_uri
    )

    # Store vector in S3 Vector Store
    print(f'Storing vector with {len(embedding)} dimensions')
    try:
        s3_vectors_client = boto3.client('s3vectors')

        # Prepare vector metadata
        vector_metadata = {
            'assetId': asset_id,
            'assetType': asset_type,
            'category': category,
            'fileName': original_filename,
            'uploadTimestamp': str(upload_timestamp)
        }

        # Store vector in S3 Vectors
        s3_vectors_client.put_vectors(
            vectorBucketName=VECTORS_BUCKET,
            indexName=VECTOR_INDEX,
            vectors=[{
                'key': asset_id,
                'data': {'float32': embedding},
                'metadata': vector_metadata
            }]
        )
        print(f'Successfully stored vector in S3 Vectors: {asset_id}')
    except Exception as e:
        print(f'Error storing vector in S3 Vectors: {str(e)}')
        # Continue execution - don't fail the entire upload if vector storage fails

    # Extract additional metadata
    asset_metadata = {
        'fileSize': size,
        'format': original_filename.split('.')[-1] if '.' in original_filename else 'unknown'
    }

    # Store metadata in DynamoDB
    item = {
        'assetId': asset_id,
        'fileName': original_filename,
        'assetType': asset_type,
        'category': category,
        'assetS3Bucket': bucket,
        'assetS3Key': key,
        'vectorS3Bucket': VECTORS_BUCKET,
        'vectorS3Key': asset_id,
        'uploadTimestamp': upload_timestamp,
        'fileSize': size,
        'mimeType': get_mime_type(original_filename),
        'userId': user_id,
        'details': asset_metadata
    }

    if table:
        print(f'Storing metadata in DynamoDB: {asset_id}')
        table.put_item(Item=item)

    return {
        'assetId': asset_id,
        'filename': original_filename,
        'success': True,
        's3Key': key
    }
