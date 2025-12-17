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
    For videos, aggregate segments and return parent video with segment details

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

    # Separate videos from other assets
    videos = [item for item in items if item.get('assetType') == 'video']
    non_videos = [item for item in items if item.get('assetType') != 'video']

    # Aggregate video segments
    aggregated_videos = aggregate_video_segments(videos) if videos else []

    # Enrich PDF pages with parent document information
    documents = [item for item in non_videos if item.get('assetType') == 'document']
    enriched_documents = enrich_pdf_pages(documents) if documents else []

    # Group by asset type
    grouped = {
        'document': enriched_documents,
        'image': [],
        'audio': [],
        'video': aggregated_videos
    }

    for item in non_videos:
        asset_type = item.get('assetType')
        if asset_type in grouped and asset_type != 'document':  # Documents already processed
            grouped[asset_type].append(item)

    # Sort each group by similarity score
    for asset_type in grouped:
        grouped[asset_type].sort(key=lambda x: x.get('similarityScore', 0), reverse=True)

    return grouped


def fetch_metadata_for_results(vector_results):
    """
    Fetch metadata for a list of vector search results
    Aggregates video segments into parent videos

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

    # Separate videos and documents from other assets
    videos = [item for item in items if item.get('assetType') == 'video']
    documents = [item for item in items if item.get('assetType') == 'document']
    other_assets = [item for item in items if item.get('assetType') not in ['video', 'document']]

    # Aggregate video segments
    aggregated_videos = aggregate_video_segments(videos) if videos else []

    # Enrich PDF pages with parent document information
    enriched_documents = enrich_pdf_pages(documents) if documents else []

    # Combine and sort all results by similarity score
    all_results = enriched_documents + other_assets + aggregated_videos
    all_results.sort(key=lambda x: x.get('similarityScore', 0), reverse=True)

    return all_results


def enrich_pdf_pages(document_items):
    """
    Enrich PDF pages with parent document information

    For regular documents (no parentAssetId): Return as-is
    For PDF pages (has parentAssetId): Add parent PDF information

    Args:
        document_items: List of document asset items (may include PDF pages and regular documents)

    Returns:
        List of enriched document results
    """
    if not document_items:
        return []

    # Separate PDF pages from regular documents
    pdf_pages = []
    regular_docs = []

    for item in document_items:
        if item.get('parentAssetId'):
            pdf_pages.append(item)
        else:
            regular_docs.append(item)

    print(f'Found {len(pdf_pages)} PDF pages and {len(regular_docs)} regular documents')

    # If no PDF pages, return regular documents
    if not pdf_pages:
        return regular_docs

    # Collect unique parent PDF IDs
    parent_ids = list(set(page.get('parentAssetId') for page in pdf_pages if page.get('parentAssetId')))

    # Batch get parent PDF metadata from DynamoDB
    if parent_ids:
        parent_response = dynamodb.batch_get_item(
            RequestItems={
                METADATA_TABLE: {
                    'Keys': [{'assetId': pid} for pid in parent_ids]
                }
            }
        )
        parent_items = convert_decimal(parent_response.get('Responses', {}).get(METADATA_TABLE, []))
        parent_map = {item['assetId']: item for item in parent_items}
    else:
        parent_map = {}

    # Enrich each PDF page with parent information
    enriched_pages = []
    for page in pdf_pages:
        parent_id = page.get('parentAssetId')
        parent_doc = parent_map.get(parent_id)

        if parent_doc:
            # Add parent document information
            parent_s3_key = parent_doc.get('assetS3Key')
            parent_info = {
                'assetId': parent_doc.get('assetId'),
                'fileName': parent_doc.get('fileName'),
                'pageCount': parent_doc.get('details', {}).get('pageCount'),
            }

            # Add presigned URLs for parent document
            if parent_s3_key:
                # View URL (opens in browser)
                parent_info['presignedUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, parent_s3_key, expiration=3600
                )
                # Download URL (forces download with original filename)
                parent_info['downloadUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, parent_s3_key, expiration=3600,
                    download=True, filename=parent_doc.get('fileName')
                )

            page['parentDocument'] = parent_info

        # Add presigned URL for page thumbnail if available
        thumbnail_key = page.get('details', {}).get('thumbnailS3Key')
        if thumbnail_key:
            page['thumbnailPresignedUrl'] = generate_presigned_url(
                s3_client, ASSETS_BUCKET, thumbnail_key, expiration=3600
            )

        # Extract page information from details
        details = page.get('details', {})
        page['pageNumber'] = details.get('pageNumber', details.get('pageIndex', 0) + 1)
        page['pageIndex'] = details.get('pageIndex', 0)

        enriched_pages.append(page)

    # Combine enriched pages with regular documents
    all_documents = enriched_pages + regular_docs

    return all_documents


def aggregate_video_segments(video_items):
    """
    Aggregate video segments by parent video

    For short videos (no parentAssetId): Return as-is
    For segments (has parentAssetId): Group by parent and aggregate

    Args:
        video_items: List of video asset items (may include segments and short videos)

    Returns:
        List of aggregated video results
    """
    if not video_items:
        return []

    print(f'Aggregating {len(video_items)} video items')

    # Separate short videos from segments
    short_videos = []
    segments = []

    for item in video_items:
        parent_id = item.get('parentAssetId')
        if parent_id:
            # This is a segment
            segments.append(item)
        else:
            # This is an original video (short or long without segments in results)
            # Add presigned URL for thumbnail if it exists
            thumbnail_key = item.get('details', {}).get('thumbnailS3Key')
            if thumbnail_key:
                item['thumbnailPresignedUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, thumbnail_key, expiration=3600
                )
            # Add download URL for video
            s3_key = item.get('assetS3Key')
            if s3_key:
                item['downloadUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, s3_key, expiration=3600,
                    download=True, filename=item.get('fileName')
                )
            short_videos.append(item)

    print(f'Found {len(short_videos)} short videos and {len(segments)} segments')

    # Group segments by parent video ID
    segments_by_parent = {}
    for segment in segments:
        parent_id = segment.get('parentAssetId')
        if parent_id not in segments_by_parent:
            segments_by_parent[parent_id] = []
        segments_by_parent[parent_id].append(segment)

    # Fetch parent video metadata and ALL segments for all segment groups
    parent_videos = []
    if segments_by_parent:
        parent_ids = list(segments_by_parent.keys())
        print(f'Fetching metadata for {len(parent_ids)} parent videos')

        # Batch get parent video metadata
        response = dynamodb.batch_get_item(
            RequestItems={
                METADATA_TABLE: {
                    'Keys': [{'assetId': pid} for pid in parent_ids]
                }
            }
        )

        parent_items = convert_decimal(response.get('Responses', {}).get(METADATA_TABLE, []))

        # Fetch ALL segments for each parent video (not just the matched ones)
        all_segments_by_parent = {}
        for parent_id in parent_ids:
            print(f'Querying all segments for parent video: {parent_id}')
            # Query GSI to get all segments for this parent
            query_response = table.query(
                IndexName='ParentAssetIdIndex',
                KeyConditionExpression='parentAssetId = :pid',
                ExpressionAttributeValues={':pid': parent_id}
            )
            all_parent_segments = convert_decimal(query_response.get('Items', []))

            # Add presigned URLs for all segments
            for seg in all_parent_segments:
                seg_s3_key = seg.get('assetS3Key')
                if seg_s3_key:
                    seg['presignedUrl'] = generate_presigned_url(
                        s3_client, ASSETS_BUCKET, seg_s3_key, expiration=3600
                    )
                seg_thumbnail_key = seg.get('details', {}).get('thumbnailS3Key')
                if seg_thumbnail_key:
                    seg['thumbnailPresignedUrl'] = generate_presigned_url(
                        s3_client, ASSETS_BUCKET, seg_thumbnail_key, expiration=3600
                    )

            all_segments_by_parent[parent_id] = all_parent_segments
            print(f'Found {len(all_parent_segments)} total segments for parent {parent_id}')

        # Create aggregated video objects
        for parent_item in parent_items:
            parent_id = parent_item['assetId']
            matched_segments = segments_by_parent.get(parent_id, [])
            all_segments = all_segments_by_parent.get(parent_id, [])

            # Create a map of matched segment IDs to similarity scores
            matched_scores = {s['assetId']: s.get('similarityScore', 0) for s in matched_segments}

            # Calculate max similarity across matched segments
            max_similarity = max([s.get('similarityScore', 0) for s in matched_segments]) if matched_segments else 0

            # Sort all segments by segment index
            all_segments.sort(key=lambda s: s.get('details', {}).get('segmentIndex', 0))

            # Add presigned URL for parent video thumbnail
            parent_thumbnail_key = parent_item.get('details', {}).get('thumbnailS3Key')
            if parent_thumbnail_key:
                parent_item['thumbnailPresignedUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, parent_thumbnail_key, expiration=3600
                )

            # Add download URL for parent video
            parent_s3_key = parent_item.get('assetS3Key')
            if parent_s3_key:
                parent_item['downloadUrl'] = generate_presigned_url(
                    s3_client, ASSETS_BUCKET, parent_s3_key, expiration=3600,
                    download=True, filename=parent_item.get('fileName')
                )

            # Create aggregated result with ALL segments (not just matched ones)
            aggregated = {
                **parent_item,
                'similarityScore': max_similarity,
                'segments': [
                    {
                        'assetId': s['assetId'],
                        'segmentIndex': s.get('details', {}).get('segmentIndex', 0),
                        'startTime': s.get('details', {}).get('startTime', 0),
                        'endTime': s.get('details', {}).get('endTime', 0),
                        'duration': s.get('details', {}).get('duration', 0),
                        'similarity': matched_scores.get(s['assetId'], 0),  # Use matched score if available, else 0
                        'thumbnailKey': s.get('details', {}).get('thumbnailS3Key'),
                        'thumbnailPresignedUrl': s.get('thumbnailPresignedUrl'),
                        'presignedUrl': s.get('presignedUrl')
                    }
                    for s in all_segments
                ]
            }

            parent_videos.append(aggregated)

    # Combine short videos and aggregated long videos
    all_videos = short_videos + parent_videos

    print(f'Aggregation complete: {len(all_videos)} total video results')

    return all_videos
