"""
Shared data models for Nova MME Lambda functions
Defines common data structures used across multiple Lambda functions
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class AssetMetadata:
    """
    Asset metadata from S3 object or DynamoDB

    Attributes:
        asset_id: Unique asset identifier (UUID)
        user_id: User who uploaded the asset
        asset_type: Type of asset (image, audio, video, document)
        category: Asset category
        original_filename: Original filename of the uploaded asset
        upload_timestamp: Unix timestamp of upload
        parent_asset_id: Parent asset ID (for video segments, None for original assets)
    """
    asset_id: str
    user_id: str
    asset_type: str
    category: str
    original_filename: str
    upload_timestamp: int
    parent_asset_id: Optional[str] = None


@dataclass
class S3Location:
    """
    S3 bucket and key location with size

    Attributes:
        bucket: S3 bucket name
        key: S3 object key
        size: Object size in bytes
    """
    bucket: str
    key: str
    size: int


@dataclass
class VectorLocation:
    """
    Vector storage location in S3 Vector Store

    Attributes:
        bucket: Vector bucket name
        key: Vector key (typically asset_id)
    """
    bucket: str
    key: str


@dataclass
class VideoSegmentInfo:
    """
    Video segment information for long video processing

    Attributes:
        segment_index: Index of the segment (0-based)
        start_time: Segment start time in seconds
        end_time: Segment end time in seconds
        duration: Segment duration in seconds
        asset_id: Segment asset ID
        s3_key: S3 key of the segment file
        thumbnail_key: S3 key of the segment thumbnail
    """
    segment_index: int
    start_time: float
    end_time: float
    duration: float
    asset_id: str
    s3_key: str
    thumbnail_key: str
