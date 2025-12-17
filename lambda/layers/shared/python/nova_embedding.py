"""
Nova Embedding generation module
"""
import json
import base64
from typing import List, Union, Dict, Any
import boto3


def detect_image_format(content: bytes) -> str:
    """
    Detect image format from magic bytes

    Args:
        content: Image file bytes

    Returns:
        Image format string ('png', 'jpeg', 'gif', 'webp')
    """
    if content[:8] == b'\x89PNG\r\n\x1a\n':
        return 'png'
    elif content[:2] == b'\xff\xd8':
        return 'jpeg'
    elif content[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    elif content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        return 'webp'
    else:
        # Default to jpeg if unknown
        return 'jpeg'


def detect_audio_format(content: bytes) -> str:
    """
    Detect audio format from magic bytes

    Args:
        content: Audio file bytes

    Returns:
        Audio format string ('mp3', 'wav', 'ogg')
    """
    if content[:3] in (b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'):
        return 'mp3'
    elif content[:4] == b'RIFF' and content[8:12] == b'WAVE':
        return 'wav'
    elif content[:4] == b'OggS':
        return 'ogg'
    else:
        return 'mp3'


def detect_video_format(content: bytes) -> str:
    """
    Detect video format from magic bytes

    Args:
        content: Video file bytes

    Returns:
        Video format string
    """
    if content[4:12] == b'ftypmp42' or content[4:12] == b'ftypisom':
        return 'mp4'
    elif content[4:8] == b'ftyp':
        return 'mov'
    elif content[:4] == b'\x1a\x45\xdf\xa3':
        return 'mkv'
    elif content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        return 'webm'
    elif content[:3] == b'FLV':
        return 'flv'
    elif content[:4] == b'\x00\x00\x01\xba' or content[:4] == b'\x00\x00\x01\xb3':
        return 'mpeg'
    else:
        return 'mp4'


def detect_document_format(content: bytes) -> str:
    """
    Detect document format from magic bytes
    Note: Nova Embedding only supports PDF for documents as images

    Args:
        content: Document file bytes

    Returns:
        Document format string ('pdf' or detected image format for document images)
    """
    # Check for PDF
    if content[:4] == b'%PDF':
        return 'pdf'

    # For other document formats, try to detect as image
    # (since Nova treats documents as high-res images)
    return detect_image_format(content)


class NovaEmbedding:
    """
    Wrapper for Amazon Nova Embedding model via Bedrock
    """

    MODEL_ID = 'amazon.nova-2-multimodal-embeddings-v1:0'
    DEFAULT_DIMENSION = 3072  # Default dimension for Nova Embedding

    # Embedding purposes
    PURPOSE_GENERIC_INDEX = 'GENERIC_INDEX'
    PURPOSE_GENERIC_RETRIEVAL = 'GENERIC_RETRIEVAL'
    PURPOSE_TEXT_RETRIEVAL = 'TEXT_RETRIEVAL'
    PURPOSE_IMAGE_RETRIEVAL = 'IMAGE_RETRIEVAL'
    PURPOSE_VIDEO_RETRIEVAL = 'VIDEO_RETRIEVAL'
    PURPOSE_DOCUMENT_RETRIEVAL = 'DOCUMENT_RETRIEVAL'
    PURPOSE_AUDIO_RETRIEVAL = 'AUDIO_RETRIEVAL'
    PURPOSE_CLASSIFICATION = 'CLASSIFICATION'
    PURPOSE_CLUSTERING = 'CLUSTERING'

    def __init__(self, region: str = 'us-east-1'):
        """
        Initialize Nova Embedding client

        Args:
            region: AWS region (ignored - Nova Embedding is only available in us-east-1)
        """
        # Force us-east-1 since Nova Embedding is only available there
        # The region parameter is kept for backward compatibility but ignored
        _ = region  # Explicitly mark as intentionally unused
        self.bedrock_client = boto3.client('bedrock-runtime', region_name='us-east-1')

    def generate_embedding(
        self,
        content: Union[str, bytes],
        content_type: str,
        embedding_purpose: str = PURPOSE_GENERIC_INDEX,
        dimension: int = DEFAULT_DIMENSION,
        s3_uri: str = None
    ) -> List[float]:
        """
        Generate embedding using Nova model

        Args:
            content: Text string or bytes (for media files)
            content_type: 'text' | 'image' | 'document' | 'audio' | 'video'
            embedding_purpose: Purpose of the embedding
            dimension: Embedding dimension (256, 384, 1024, or 3072)
            s3_uri: Optional S3 URI for large files (e.g., s3://bucket/key)

        Returns:
            List of floats representing the embedding vector

        Raises:
            Exception: If embedding generation fails
        """
        try:
            request_body = self._build_request_body(
                content, content_type, embedding_purpose, dimension, s3_uri
            )

            response = self.bedrock_client.invoke_model(
                body=json.dumps(request_body),
                modelId="amazon.nova-2-multimodal-embeddings-v1:0",
                contentType="application/json"
            )

            # Extract embedding from response
            response_body = json.loads(response["body"].read())
            embedding = response_body["embeddings"][0]["embedding"]

            if not embedding:
                raise ValueError('No embedding returned from model')

            return embedding

        except Exception as e:
            print(f'Error generating embedding: {str(e)}')
            raise

    def _build_request_body(
        self,
        content: Union[str, bytes],
        content_type: str,
        embedding_purpose: str,
        dimension: int,
        s3_uri: str = None
    ) -> Dict[str, Any]:
        """
        Build request body for Bedrock API according to nova-multimodal-embed-v1 schema

        Args:
            content: Text string or bytes
            content_type: Content type ('text', 'image', 'document', 'audio', 'video')
            embedding_purpose: Embedding purpose
            dimension: Embedding dimension
            s3_uri: Optional S3 URI for large files

        Returns:
            Request body dictionary
        """
        request_body = {
            "schemaVersion": "nova-multimodal-embed-v1",
            "taskType": "SINGLE_EMBEDDING",
            "singleEmbeddingParams": {
                "embeddingPurpose": embedding_purpose,
                "embeddingDimension": dimension
            }
        }

        single_params = request_body["singleEmbeddingParams"]

        if content_type == 'text':
            # Text input
            text_value = content if isinstance(content, str) else content.decode('utf-8')
            single_params['text'] = {
                "truncationMode": "END",
                "value": text_value
            }
        elif content_type == 'image':
            # Image input - S3 URI or base64 encoded
            if s3_uri:
                # Use S3 URI for images
                image_format = s3_uri.split('.')[-1].lower() if '.' in s3_uri else 'jpeg'
                # Map common extensions
                format_map = {'jpg': 'jpeg', 'png': 'png', 'gif': 'gif', 'webp': 'webp'}
                image_format = format_map.get(image_format, 'jpeg')

                single_params['image'] = {
                    "detailLevel": "STANDARD_IMAGE",
                    "format": image_format,
                    "source": {
                        "s3Location": {"uri": s3_uri}
                    }
                }
            else:
                # Use base64 for small images
                if isinstance(content, bytes):
                    image_b64 = base64.b64encode(content).decode('utf-8')
                    image_format = detect_image_format(content)
                else:
                    image_b64 = content
                    image_format = 'jpeg'

                single_params['image'] = {
                    "detailLevel": "STANDARD_IMAGE",
                    "format": image_format,
                    "source": {
                        "bytes": image_b64
                    }
                }
        elif content_type == 'document':
            # Document input - PDF converted to image, use DOCUMENT_IMAGE detail level
            # Note: Documents should be pre-processed (PDF->image or text extraction)
            # This type is for PDF pages rendered as images
            if isinstance(content, bytes):
                doc_b64 = base64.b64encode(content).decode('utf-8')
                # Detect image format from the converted PDF image
                image_format = detect_image_format(content)
            else:
                doc_b64 = content
                image_format = 'png'  # Default for PDF conversions

            if s3_uri:
                # Use S3 URI for large documents
                # Extract format from S3 URI and use the actual format
                image_format = s3_uri.split('.')[-1].lower() if '.' in s3_uri else 'png'
                # Map common extensions to API-supported formats
                format_map = {'jpg': 'jpeg', 'png': 'png', 'gif': 'gif', 'webp': 'webp'}
                image_format = format_map.get(image_format, 'png')

                single_params['image'] = {
                    "detailLevel": "DOCUMENT_IMAGE",
                    "format": image_format,
                    "source": {
                        "s3Location": {"uri": s3_uri}
                    }
                }
            else:
                # Use base64 for small documents (as image)
                single_params['image'] = {
                    "detailLevel": "DOCUMENT_IMAGE",
                    "format": image_format,
                    "source": {
                        "bytes": doc_b64
                    }
                }
        elif content_type == 'audio':
            # Audio input - S3 URI or base64 encoded
            if s3_uri:
                # Use S3 URI for large files
                audio_format = s3_uri.split('.')[-1] if '.' in s3_uri else 'mp3'
                single_params['audio'] = {
                    "format": audio_format,
                    "source": {
                        "s3Location": {"uri": s3_uri}
                    }
                }
            elif isinstance(content, bytes):
                audio_b64 = base64.b64encode(content).decode('utf-8')
                # Detect actual audio format from magic bytes
                audio_format = detect_audio_format(content)
                single_params['audio'] = {
                    "format": audio_format,
                    "source": {
                        "bytes": audio_b64
                    }
                }
            else:
                audio_b64 = content
                # If already base64, default to mp3
                audio_format = 'mp3'
                single_params['audio'] = {
                    "format": audio_format,
                    "source": {
                        "bytes": audio_b64
                    }
                }
        elif content_type == 'video':
            # Video input - S3 URI or base64 encoded
            if s3_uri:
                # Use S3 URI for large files
                video_format = s3_uri.split('.')[-1] if '.' in s3_uri else 'mp4'
                single_params['video'] = {
                    "format": video_format,
                    "source": {
                        "s3Location": {"uri": s3_uri}
                    },
                    "embeddingMode": "AUDIO_VIDEO_COMBINED"
                }
            elif isinstance(content, bytes):
                video_b64 = base64.b64encode(content).decode('utf-8')
                # Detect actual video format from magic bytes
                video_format = detect_video_format(content)
                single_params['video'] = {
                    "format": video_format,
                    "source": {
                        "bytes": video_b64
                    },
                    "embeddingMode": "AUDIO_VIDEO_COMBINED"
                }
            else:
                video_b64 = content
                # If already base64, default to mp4
                video_format = 'mp4'
                single_params['video'] = {
                    "format": video_format,
                    "source": {
                        "bytes": video_b64
                    },
                    "embeddingMode": "AUDIO_VIDEO_COMBINED"
                }
        else:
            raise ValueError(f'Unsupported content type: {content_type}')

        return request_body

    @staticmethod
    def get_retrieval_purpose_for_type(asset_type: str) -> str:
        """
        Get appropriate embedding purpose for retrieval based on asset type

        Args:
            asset_type: Asset type ('document', 'image', 'audio', 'video')

        Returns:
            Embedding purpose string
        """
        purpose_map = {
            'document': NovaEmbedding.PURPOSE_DOCUMENT_RETRIEVAL,
            'image': NovaEmbedding.PURPOSE_IMAGE_RETRIEVAL,
            'audio': NovaEmbedding.PURPOSE_AUDIO_RETRIEVAL,
            'video': NovaEmbedding.PURPOSE_VIDEO_RETRIEVAL,
        }
        return purpose_map.get(asset_type, NovaEmbedding.PURPOSE_GENERIC_RETRIEVAL)


def generate_embedding(
    content: Union[str, bytes],
    content_type: str,
    embedding_purpose: str = NovaEmbedding.PURPOSE_GENERIC_INDEX,
    dimension: int = NovaEmbedding.DEFAULT_DIMENSION,
    region: str = 'us-east-1',
    s3_uri: str = None
) -> List[float]:
    """
    Convenience function to generate embedding

    Args:
        content: Text string or bytes
        content_type: Content type
        embedding_purpose: Embedding purpose
        dimension: Embedding dimension
        region: AWS region
        s3_uri: Optional S3 URI for large files

    Returns:
        Embedding vector
    """
    embedder = NovaEmbedding(region=region)
    return embedder.generate_embedding(content, content_type, embedding_purpose, dimension, s3_uri)
