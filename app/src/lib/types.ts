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
  presignedUrl?: string;
  similarityScore?: number;
  details?: AssetDetails;
}

// Asset-specific details
export interface AssetDetails {
  // Image
  width?: number;
  height?: number;
  format?: string;

  // Video
  duration?: number;
  resolution?: string;
  codec?: string;
  fps?: number;

  // Audio
  sampleRate?: number;
  bitrate?: number;
  channels?: number;

  // Document
  pages?: number;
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
