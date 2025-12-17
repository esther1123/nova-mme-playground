"""
PDF Pagination Lambda Handler
Splits PDF documents into individual pages for vectorization
"""
import json
import os
import boto3
import uuid
from typing import List

# Import shared utilities
import sys
sys.path.insert(0, '/opt/python')

from utils import get_current_timestamp, convert_floats_to_decimal
from data_models import AssetMetadata
from asset_processing import (
    get_pdf_page_count,
    convert_pdf_to_image,
    create_thumbnail,
    get_mime_type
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
    Lambda handler for PDF pagination

    Args:
        event: Contains PDF metadata (assetId, bucket, key, userId, etc.)
        context: Lambda context

    Returns:
        Pagination result
    """
    try:
        print(f'PDF pagination event: {json.dumps(event)}')

        # Extract PDF information from event
        parent_asset_id = event.get('assetId')
        user_id = event.get('userId')
        bucket = event.get('bucket')
        s3_key = event.get('key')
        filename = event.get('filename')
        category = event.get('category')
        page_count = event.get('pageCount')

        if not all([parent_asset_id, user_id, bucket, s3_key, filename, category]):
            raise ValueError('Missing required parameters')

        print(f'Processing PDF: {parent_asset_id}, expected pages: {page_count}')

        # Download PDF to /tmp
        pdf_path = f'/tmp/{parent_asset_id}.pdf'
        print(f'Downloading PDF from s3://{bucket}/{s3_key}')
        s3_client.download_file(bucket, s3_key, pdf_path)

        # Read PDF content
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()

        # Verify page count
        actual_page_count = get_pdf_page_count(pdf_content)
        if page_count and actual_page_count != page_count:
            print(f'Warning: Expected {page_count} pages, but found {actual_page_count} pages')
        page_count = actual_page_count
        print(f'Processing {page_count} pages')

        # Process each page
        page_info_list = []
        for page_number in range(1, page_count + 1):
            print(f'Processing page {page_number}/{page_count}')

            try:
                page_info = process_pdf_page(
                    pdf_content=pdf_content,
                    page_number=page_number,
                    parent_asset_id=parent_asset_id,
                    user_id=user_id,
                    category=category,
                    original_filename=filename,
                    bucket=bucket
                )
                page_info_list.append(page_info)
                print(f'Page {page_number} processed successfully: {page_info["assetId"]}')
            except Exception as page_error:
                print(f'Error processing page {page_number}: {str(page_error)}')
                import traceback
                traceback.print_exc()
                # Continue with next page even if one fails

        # Update parent PDF metadata with page information
        update_parent_pdf_metadata(parent_asset_id, page_count, page_info_list)

        # Clean up
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

        return {
            'statusCode': 200,
            'body': json.dumps({
                'assetId': parent_asset_id,
                'pageCount': page_count,
                'pagesProcessed': len(page_info_list),
                'pages': page_info_list
            })
        }

    except Exception as e:
        print(f'PDF pagination handler error: {str(e)}')
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def process_pdf_page(
    pdf_content: bytes,
    page_number: int,
    parent_asset_id: str,
    user_id: str,
    category: str,
    original_filename: str,
    bucket: str
) -> dict:
    """
    Process a single PDF page: convert to image, create thumbnail, upload, and store metadata

    Args:
        pdf_content: PDF file bytes
        page_number: Page number (1-based)
        parent_asset_id: Parent PDF asset ID
        user_id: User ID
        category: Category
        original_filename: Original PDF filename
        bucket: S3 bucket name

    Returns:
        Page information dict
    """
    # Generate unique asset ID for this page
    page_asset_id = str(uuid.uuid4())
    page_index = page_number - 1  # 0-based index

    # Convert PDF page to image (PNG for lossless quality)
    print(f'Converting page {page_number} to image')
    page_image_bytes, image_format = convert_pdf_to_image(
        pdf_content,
        page_number=page_number,
        output_format='png'  # Use PNG for lossless document conversion
    )

    # Create thumbnail (JPEG for UI preview)
    print(f'Creating thumbnail for page {page_number}')
    thumbnail_bytes = create_thumbnail(page_image_bytes)

    # Upload page image to S3 (this will trigger vectorization)
    # S3 path: raw/document/pages/{parent_id}/page-{index}.png
    page_s3_key = f'raw/document/pages/{parent_asset_id}/page-{page_index}.png'
    print(f'Uploading page image to s3://{bucket}/{page_s3_key}')

    # Prepare metadata for the page image upload
    upload_timestamp = get_current_timestamp()
    page_metadata = {
        'asset-id': page_asset_id,
        'user-id': user_id,
        'asset-type': 'document',  # PDF pages are document pages (converted to images for vectorization)
        'category': category,
        'original-filename': f'{os.path.splitext(original_filename)[0]}_page_{page_number}.png',
        'upload-timestamp': str(upload_timestamp),
        'parent-asset-id': parent_asset_id
    }

    s3_client.put_object(
        Bucket=bucket,
        Key=page_s3_key,
        Body=page_image_bytes,
        ContentType='image/png',
        Metadata=page_metadata
    )

    # Upload thumbnail to S3 (thumbnails/ prefix - won't trigger vectorization)
    # S3 path: thumbnails/pages/{parent_id}/page-{index}-thumb.jpg
    thumbnail_s3_key = f'thumbnails/pages/{parent_asset_id}/page-{page_index}-thumb.jpg'
    print(f'Uploading thumbnail to s3://{bucket}/{thumbnail_s3_key}')

    s3_client.put_object(
        Bucket=bucket,
        Key=thumbnail_s3_key,
        Body=thumbnail_bytes,
        ContentType='image/jpeg'
    )

    # Update page metadata with page number and thumbnail info
    page_metadata['page-number'] = str(page_number)
    page_metadata['page-index'] = str(page_index)
    page_metadata['thumbnail-s3-key'] = thumbnail_s3_key

    # Re-upload with updated metadata (S3 metadata can only be set at upload time)
    s3_client.copy_object(
        Bucket=bucket,
        CopySource={'Bucket': bucket, 'Key': page_s3_key},
        Key=page_s3_key,
        Metadata=page_metadata,
        MetadataDirective='REPLACE',
        ContentType='image/png'
    )

    # Note: DynamoDB metadata will be created by process-upload Lambda when it processes
    # the page image upload event.

    return {
        'assetId': page_asset_id,
        'pageIndex': page_index,
        'pageNumber': page_number,
        's3Key': page_s3_key,
        'thumbnailS3Key': thumbnail_s3_key
    }


def update_parent_pdf_metadata(parent_asset_id: str, page_count: int, page_info_list: List[dict]):
    """
    Update parent PDF metadata with page information

    Args:
        parent_asset_id: Parent PDF asset ID
        page_count: Total number of pages
        page_info_list: List of page information dicts
    """
    if not table:
        print('Warning: DynamoDB table not configured')
        return

    try:
        print(f'Updating parent PDF metadata: {parent_asset_id}')

        # Build pages array for details
        pages = [{
            'assetId': page['assetId'],
            'pageIndex': page['pageIndex'],
            'pageNumber': page['pageNumber'],
            'thumbnailS3Key': page['thumbnailS3Key']
        } for page in page_info_list]

        # Update parent PDF with page information
        update_expression = 'SET details.pageCount = :pc, details.pages = :pages'
        expression_values = {
            ':pc': page_count,
            ':pages': pages
        }

        table.update_item(
            Key={'assetId': parent_asset_id},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=convert_floats_to_decimal(expression_values)
        )

        print(f'Parent PDF metadata updated successfully')

    except Exception as e:
        print(f'Error updating parent PDF metadata: {str(e)}')
        import traceback
        traceback.print_exc()
