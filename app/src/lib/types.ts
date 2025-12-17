/**
 * Type definitions for Nova MME application
 */

// Asset Types
export type AssetType = 'document' | 'image' | 'audio' | 'video';

export type QueryType = 'text' | 'image' | 'audio' | 'video' | 'document';

// Asset Metadata
export interface AssetMetadata {
  assetId: string;
  fileName: string;
  assetType: AssetType;
  category: string;
  assetS3Bucket: string;
  assetS3Key: string;
  vectorS3Bucket: string;
  vectorS3Key: string;
  uploadTimestamp: number;
  fileSize: number;
  mimeType: string;
  userId: string;
  parentAssetId?: string | null; // null for original assets, set for segments/pages
  presignedUrl?: string;
  thumbnailPresignedUrl?: string; // for video thumbnails and PDF pages
  similarityScore?: number;
  details?: AssetDetails;
  segments?: VideoSegment[]; // for videos with segments
  parentDocument?: ParentDocumentInfo; // for PDF pages
  pageNumber?: number; // for PDF pages (1-based)
  pageIndex?: number; // for PDF pages (0-based)
}

// Video Segment
export interface VideoSegment {
  assetId: string;
  segmentIndex: number;
  startTime: number;
  endTime: number;
  duration: number;
  similarity?: number; // for search results
  thumbnailKey?: string;
  thumbnailPresignedUrl?: string;
  presignedUrl?: string;
}

// PDF Page (for paginated PDFs)
export interface PDFPageInfo {
  assetId: string;
  pageIndex: number; // 0-based
  pageNumber: number; // 1-based
  thumbnailS3Key?: string;
  thumbnailPresignedUrl?: string;
}

// Parent Document Info (for PDF pages)
export interface ParentDocumentInfo {
  assetId: string;
  fileName: string;
  pageCount?: number;
  presignedUrl?: string; // URL to view the original PDF
  downloadUrl?: string; // URL to download the original PDF
}

// Asset-specific details
export interface AssetDetails {
  // Image
  width?: number;
  height?: number;
  format?: string;

  // Video (common)
  duration?: number;
  resolution?: string;
  codec?: string;
  fps?: number;
  thumbnailS3Key?: string; // thumbnail for all videos

  // Video (original long video)
  isLongVideo?: boolean; // true if video > 30s
  segmentCount?: number; // number of segments

  // Video (segment)
  segmentIndex?: number; // segment index in parent video
  startTime?: number; // start time in original video (seconds)
  endTime?: number; // end time in original video (seconds)

  // Audio
  sampleRate?: number;
  bitrate?: number;
  channels?: number;

  // Document (PDF)
  pageCount?: number; // total number of pages in PDF
  pages?: PDFPageInfo[]; // array of page information for paginated PDFs
  pageNumber?: number; // for PDF pages (1-based)
  pageIndex?: number; // for PDF pages (0-based)
  // thumbnailS3Key?: string; // thumbnail key for PDF page
}

// API Responses
export interface APIResponse<T> {
  success: boolean;
  data?: T;
  error?: {
    code: string;
    message: string;
    details?: string;
  };
}

export interface ListAssetsResponse {
  assets: AssetMetadata[];
  count: number;
  totalCount?: number;
  lastKey: string | null;
}

export interface UploadAssetResponse {
  uploadedAssets: UploadResult[];
  totalUploaded: number;
}

export interface UploadResult {
  assetId: string;
  filename: string;
  success: boolean;
  uploadTimestamp: number;
  error?: string;
}

export interface PresignedUrlResponse {
  presignedUrl: string;
  assetId: string;
  s3Key: string;
  s3Bucket: string;
  expiresIn: number;
}

export interface SearchResponse {
  query: string;
  queryType: QueryType;
  targetTypes: AssetType[];
  results: SearchResultsByType;
  totalResults: number;
}

export interface SearchResultsByType {
  document: AssetMetadata[];
  image: AssetMetadata[];
  audio: AssetMetadata[];
  video: AssetMetadata[];
}

export interface CategoriesResponse {
  categories: string[];
  count: number;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  region: string;
  services: {
    s3?: 'healthy' | 'unhealthy';
    dynamodb?: 'healthy' | 'unhealthy';
    bedrock?: 'healthy' | 'unhealthy';
  };
}

// Upload Request
export interface UploadRequest {
  files: FileData[];
  assetType: AssetType;
  category: string;
}

export interface FileData {
  filename: string;
  content: string; // base64 encoded
}

// Search Request
export interface SearchRequest {
  query: string; // text or base64 encoded file
  queryType: QueryType;
  targetTypes?: AssetType[] | null;
  topK?: number;
  queryFile?: File; // Optional file for file-based search
  queryS3Uri?: string; // Optional S3 URI for large files
}

// Environment Config
export interface EnvConfig {
  VITE_API_URL: string;
  VITE_USER_POOL_ID: string;
  VITE_USER_POOL_CLIENT_ID: string;
  VITE_REGION: string;
}

// Upload Progress
export interface UploadProgress {
  file: File;
  progress: number;
  status: 'pending' | 'uploading' | 'processing' | 'complete' | 'error';
  error?: string;
  assetId?: string;
}
