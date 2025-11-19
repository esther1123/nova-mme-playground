"""
Search Lambda Handler
Performs semantic search across assets using embeddings
"""
import json
import base64
import os
import boto3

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
from nova_embedding import generate_embedding, NovaEmbedding
from asset_processing import process_document_for_embedding

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
ASSETS_BUCKET = os.environ.get('ASSETS_BUCKET_NAME')
VECTORS_BUCKET = os.environ.get('VECTORS_BUCKET_NAME')
VECTOR_INDEX = os.environ.get('VECTOR_INDEX_NAME')
METADATA_TABLE = os.environ.get('METADATA_TABLE_NAME')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# DynamoDB table
table = dynamodb.Table(METADATA_TABLE) if METADATA_TABLE else None


def lambda_handler(event, context):
    """
    Lambda handler for semantic search

    Body:
        - query (required): Search query (text, base64 encoded file, or S3 URI)
        - queryType (required): Type of query ('text', 'image', 'audio', 'video', 'document')
        - queryS3Uri (optional): S3 URI for large files (e.g., s3://bucket/key)
        - targetTypes (optional): Array of target asset types to search, null for all types
        - topK (optional): Number of results to return (default: 20)

    Returns:
        API Gateway response with search results grouped by asset type
    """
    try:
        print(f'Search request: {json.dumps(event)}')

        # Parse request body
        body = json.loads(event.get('body', '{}'))

        query = body.get('query')
        query_type = body.get('queryType')
        query_s3_uri = body.get('queryS3Uri')
        target_types = body.get('targetTypes')  # None means all types
        top_k = body.get('topK', 20)

        # Validate required fields
        if not query_type:
            return create_error_response(400, 'Missing required field: queryType')

        # Validate query type
        valid_query_types = ['text', 'image', 'audio', 'video', 'document']
        if query_type not in valid_query_types:
            return create_error_response(400, f'Invalid query type. Must be one of: {valid_query_types}')

        # Prepare query content and S3 URI
        query_content = None
        s3_uri = query_s3_uri
        query_filename = body.get('queryFilename', '')  # Get filename for document processing

        if query_type == 'text':
            if not query:
                return create_error_response(400, 'Missing required field: query')
            query_content = query
        else:
            # For media files: check if it's an S3 URI or base64 content
            if s3_uri:
                # Use S3 URI directly - no need to decode
                print(f'Using S3 URI for query: {s3_uri}')
                query_content = None  # Will be handled by embedding function
            elif query:
                # Decode base64 for media files
                try:
                    query_content = base64.b64decode(query)

                    # For documents, process them before embedding
                    if query_type == 'document' and query_content and query_filename:
                        print(f'Processing document for embedding: {query_filename}')
                        processed_content, processed_type = process_document_for_embedding(
                            query_content, query_filename
                        )
                        query_content = processed_content
                        query_type = processed_type  # Update type (might be 'text' for docx/txt/md)
                        print(f'Document processed as {processed_type} for embedding')

                except Exception as e:
                    return create_error_response(400, f'Failed to process query content: {str(e)}')
            else:
                return create_error_response(400, 'Missing query content: provide either query or queryS3Uri')

        # Perform search based on target types
        if target_types and len(target_types) > 0:
            # Type-specific search
            results = perform_type_specific_search(
                query_content, query_type, target_types, top_k, s3_uri
            )
        else:
            # Cross-modal search (all types)
            results = perform_cross_modal_search(
                query_content, query_type, top_k, s3_uri
            )

        return create_response(results, 200)

    except Exception as e:
        print(f'Search handler error: {str(e)}')
        return create_error_response(500, str(e), 'SEARCH_FAILED')


def perform_cross_modal_search(query_content, query_type, top_k, s3_uri=None):
    """
    Perform cross-modal search across all asset types

    Args:
        query_content: Query text or bytes (None if using S3 URI)
        query_type: Type of query
        top_k: Number of results to return
        s3_uri: Optional S3 URI for large files

    Returns:
        Search results grouped by asset type
    """
    print('Performing cross-modal search')

    # Generate query embedding with GENERIC_RETRIEVAL purpose
    query_embedding = generate_embedding(
        content=query_content if query_content is not None else '',
        content_type=query_type,
        embedding_purpose=NovaEmbedding.PURPOSE_GENERIC_RETRIEVAL,
        region=AWS_REGION,
        s3_uri=s3_uri
    )

    # Query S3 Vector Store
    vector_results = query_vector_store(
        query_embedding=query_embedding,
        asset_type_filter=None,
        top_k=top_k
    )

    # Fetch metadata and group by type
    grouped_results = fetch_and_group_results(vector_results)

    return {
        'query': query_content if query_type == 'text' else 'Cross-modal search',
        'queryType': query_type,
        'targetTypes': ['document', 'image', 'audio', 'video'],
        'results': grouped_results,
        'totalResults': sum(len(v) for v in grouped_results.values())
    }


def perform_type_specific_search(query_content, query_type, target_types, top_k, s3_uri=None):
    """
    Perform type-specific search for selected asset types

    Args:
        query_content: Query text or bytes (None if using S3 URI)
        query_type: Type of query
        target_types: List of target asset types
        top_k: Number of results per type
        s3_uri: Optional S3 URI for large files

    Returns:
        Search results grouped by asset type
    """
    print(f'Performing type-specific search for types: {target_types}')

    grouped_results = {}

    for asset_type in target_types:
        # Generate type-specific query embedding
        embedding_purpose = NovaEmbedding.get_retrieval_purpose_for_type(asset_type)

        query_embedding = generate_embedding(
            content=query_content if query_content is not None else '',
            content_type=query_type,
            embedding_purpose=embedding_purpose,
            region=AWS_REGION,
            s3_uri=s3_uri
        )

        # Query vector store with type filter
        vector_results = query_vector_store(
            query_embedding=query_embedding,
            asset_type_filter=asset_type,
            top_k=top_k
        )

        # Fetch metadata for results
        if vector_results:
            results_with_metadata = fetch_metadata_for_results(vector_results)
            grouped_results[asset_type] = results_with_metadata
        else:
            grouped_results[asset_type] = []

    return {
        'query': query_content if query_type == 'text' else 'Type-specific search',
        'queryType': query_type,
        'targetTypes': target_types,
        'results': grouped_results,
        'totalResults': sum(len(v) for v in grouped_results.values())
    }


def query_vector_store(query_embedding, asset_type_filter, top_k):
    """
    Query S3 Vector Store for similar vectors

    Args:
        query_embedding: Query embedding vector
        asset_type_filter: Optional asset type filter
        top_k: Number of results

    Returns:
        List of vector search results with asset IDs and similarity scores
    """
    print(f'Querying vector store: filter={asset_type_filter}, topK={top_k}')

    try:
        # Initialize S3 Vectors client
        s3_vectors_client = boto3.client('s3vectors')

        # Prepare query parameters
        query_params = {
            'vectorBucketName': VECTORS_BUCKET,
            'indexName': VECTOR_INDEX,
            'queryVector': {'float32': query_embedding},
            'topK': top_k,
            'returnDistance': True,
            'returnMetadata': True,
        }

        # Add metadata filter for asset type if specified
        if asset_type_filter:
            query_params['filter'] = {'assetType': {'$eq': asset_type_filter}}

        print(f'Calling S3 Vectors query_vectors with bucket={VECTORS_BUCKET}, index={VECTOR_INDEX}')

        # Call S3 Vectors query_vectors API
        response = s3_vectors_client.query_vectors(**query_params)

        # Process results
        search_results = []
        for vector in response.get('vectors', []):
            # Convert distance to similarity (assuming cosine distance)
            distance = vector.get('distance', 0.0)
            similarity = 1.0 - distance

            # Extract metadata
            metadata = vector.get('metadata', {})
            vector_key = vector.get('key', '')

            # Create result object
            result = {
                'assetId': metadata.get('assetId', vector_key),
                'similarity': similarity,
                'vectorKey': vector_key,
            }

            search_results.append(result)

        print(f'S3 Vectors search completed: {len(search_results)} results found')
        return search_results

    except Exception as e:
        print(f'Error querying S3 Vectors: {str(e)}')
        print('Returning empty results')
        return []


def fetch_and_group_results(vector_results):
    """
    Fetch metadata from DynamoDB and group results by asset type

    Args:
        vector_results: List of vector search results

    Returns:
        Dictionary with results grouped by asset type
    """
    if not vector_results:
        return {
            'document': [],
            'image': [],
            'audio': [],
            'video': []
        }

    # Extract asset IDs
    asset_ids = [r['assetId'] for r in vector_results]

    # Batch get from DynamoDB
    response = dynamodb.batch_get_item(
        RequestItems={
            METADATA_TABLE: {
                'Keys': [{'assetId': aid} for aid in asset_ids]
            }
        }
    )

    items = convert_decimal(response.get('Responses', {}).get(METADATA_TABLE, []))

    # Generate presigned URLs and add similarity scores
    asset_scores = {r['assetId']: r['similarity'] for r in vector_results}

    for item in items:
        item['similarityScore'] = asset_scores.get(item['assetId'], 0)
        s3_key = item.get('assetS3Key')
        if s3_key:
            item['presignedUrl'] = generate_presigned_url(
                s3_client, ASSETS_BUCKET, s3_key, expiration=3600
            )

    # Group by asset type
    grouped = {
        'document': [],
        'image': [],
        'audio': [],
        'video': []
    }

    for item in items:
        asset_type = item.get('assetType')
        if asset_type in grouped:
            grouped[asset_type].append(item)

    # Sort each group by similarity score
    for asset_type in grouped:
        grouped[asset_type].sort(key=lambda x: x.get('similarityScore', 0), reverse=True)

    return grouped


def fetch_metadata_for_results(vector_results):
    """
    Fetch metadata for a list of vector search results

    Args:
        vector_results: List of vector search results

    Returns:
        List of results with metadata
    """
    if not vector_results:
        return []

    # Extract asset IDs
    asset_ids = [r['assetId'] for r in vector_results]

    # Batch get from DynamoDB
    response = dynamodb.batch_get_item(
        RequestItems={
            METADATA_TABLE: {
                'Keys': [{'assetId': aid} for aid in asset_ids]
            }
        }
    )

    items = convert_decimal(response.get('Responses', {}).get(METADATA_TABLE, []))

    # Add similarity scores and presigned URLs
    asset_scores = {r['assetId']: r['similarity'] for r in vector_results}

    for item in items:
        item['similarityScore'] = asset_scores.get(item['assetId'], 0)
        s3_key = item.get('assetS3Key')
        if s3_key:
            item['presignedUrl'] = generate_presigned_url(
                s3_client, ASSETS_BUCKET, s3_key, expiration=3600
            )

    # Sort by similarity score
    items.sort(key=lambda x: x.get('similarityScore', 0), reverse=True)

    return items
