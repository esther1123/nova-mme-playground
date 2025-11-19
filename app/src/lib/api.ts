/**
 * API Client for Nova MME backend
 */

import { fetchAuthSession } from 'aws-amplify/auth';
import { getConfig } from './config';
import type {
  APIResponse,
  ListAssetsResponse,
  UploadAssetResponse,
  SearchResponse,
  CategoriesResponse,
  HealthResponse,
  UploadRequest,
  SearchRequest,
  AssetType,
  QueryType,
  PresignedUrlResponse,
} from './types';

class APIClient {
  /**
   * Get base URL dynamically to support runtime config loading
   */
  private getBaseURL(): string {
    const config = getConfig();
    return config.VITE_API_URL;
  }

  /**
   * Get authentication headers with JWT token
   */
  private async getAuthHeaders(): Promise<HeadersInit> {
    try {
      const session = await fetchAuthSession();
      const token = session.tokens?.idToken?.toString();

      return {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : '',
      };
    } catch (error) {
      console.error('Failed to get auth headers:', error);
      return {
        'Content-Type': 'application/json',
      };
    }
  }

  /**
   * Generic GET request
   */
  private async get<T>(
    endpoint: string,
    params?: Record<string, string>,
    requireAuth = true
  ): Promise<APIResponse<T>> {
    try {
      const url = new URL(`${this.getBaseURL()}${endpoint}`);
      if (params) {
        Object.entries(params).forEach(([key, value]) => {
          if (value !== undefined && value !== null) {
            url.searchParams.append(key, value);
          }
        });
      }

      const headers = requireAuth ? await this.getAuthHeaders() : {
        'Content-Type': 'application/json',
      };

      const response = await fetch(url.toString(), {
        method: 'GET',
        headers,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error?.message || `HTTP ${response.status}`);
      }

      return data;
    } catch (error) {
      console.error(`GET ${endpoint} failed:`, error);
      throw error;
    }
  }

  /**
   * Generic POST request
   */
  private async post<T>(
    endpoint: string,
    body: unknown,
    requireAuth = true
  ): Promise<APIResponse<T>> {
    try {
      const headers = requireAuth ? await this.getAuthHeaders() : {
        'Content-Type': 'application/json',
      };

      const response = await fetch(`${this.getBaseURL()}${endpoint}`, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error?.message || `HTTP ${response.status}`);
      }

      return data;
    } catch (error) {
      console.error(`POST ${endpoint} failed:`, error);
      throw error;
    }
  }

  /**
   * List assets by type with pagination
   */
  async listAssets(
    assetType: AssetType,
    lastKey?: string,
    limit = 10
  ): Promise<ListAssetsResponse> {
    const params: Record<string, string> = {
      assetType,
      limit: limit.toString(),
    };

    if (lastKey) {
      params.lastKey = lastKey;
    }

    const response = await this.get<ListAssetsResponse>('/assets', params);
    return response.data!;
  }

  /**
   * Upload assets (legacy - for small files only, <10MB)
   */
  async uploadAssets(request: UploadRequest): Promise<UploadAssetResponse> {
    const response = await this.post<UploadAssetResponse>('/assets/upload', request);
    return response.data!;
  }

  /**
   * Get presigned URL for direct S3 upload
   */
  async getPresignedUrl(
    filename: string,
    assetType: AssetType,
    category: string,
    fileSize: number
  ): Promise<PresignedUrlResponse> {
    const response = await this.post<PresignedUrlResponse>('/assets/presigned-url', {
      filename,
      assetType,
      category,
      fileSize,
    });
    return response.data!;
  }

  /**
   * Upload file directly to S3 using presigned URL
   */
  async uploadToS3(
    presignedUrl: string,
    file: File,
    onProgress?: (progress: number) => void
  ): Promise<void> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();

      // Track upload progress
      if (onProgress) {
        xhr.upload.addEventListener('progress', (e) => {
          if (e.lengthComputable) {
            const percentComplete = (e.loaded / e.total) * 100;
            onProgress(percentComplete);
          }
        });
      }

      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve();
        } else {
          reject(new Error(`Upload failed with status ${xhr.status}`));
        }
      });

      xhr.addEventListener('error', () => {
        reject(new Error('Upload failed'));
      });

      xhr.addEventListener('abort', () => {
        reject(new Error('Upload cancelled'));
      });

      // Parse URL to extract query parameters that need to be sent as headers
      const url = new URL(presignedUrl);

      xhr.open('PUT', presignedUrl);

      // Set Content-Type header
      const contentType = url.searchParams.get('content-type') || file.type;
      xhr.setRequestHeader('Content-Type', contentType);

      // Extract and set x-amz-meta-* headers from query parameters
      url.searchParams.forEach((value, key) => {
        if (key.startsWith('x-amz-meta-')) {
          xhr.setRequestHeader(key, value);
        }
      });

      xhr.send(file);
    });
  }

  /**
   * Upload large files using presigned URL workflow
   */
  async uploadLargeFile(
    file: File,
    assetType: AssetType,
    category: string,
    onProgress?: (progress: number) => void
  ): Promise<{ assetId: string; success: boolean }> {
    try {
      // Step 1: Get presigned URL
      const presignedData = await this.getPresignedUrl(
        file.name,
        assetType,
        category,
        file.size
      );

      // Step 2: Upload directly to S3
      await this.uploadToS3(presignedData.presignedUrl, file, onProgress);

      return {
        assetId: presignedData.assetId,
        success: true,
      };
    } catch (error) {
      console.error('Large file upload failed:', error);
      throw error;
    }
  }

  /**
   * Search assets with text or file
   */
  async searchAssets(request: SearchRequest): Promise<SearchResponse> {
    // Handle file-based search
    if (request.queryFile) {
      const file = request.queryFile;
      const fileSize = file.size;
      const fileSizeMB = fileSize / (1024 * 1024);

      // For small files (< 5MB for audio, < 10MB for others), encode as base64
      const sizeThreshold = request.queryType === 'audio' || request.queryType === 'video' ? 5 : 10;

      if (fileSizeMB < sizeThreshold) {
        // Small file: encode as base64
        const base64Content = await this.fileToBase64(file);
        const searchRequest = {
          query: base64Content,
          queryType: request.queryType,
          queryFilename: file.name,  // Add filename for document processing
          targetTypes: request.targetTypes,
          topK: request.topK,
        };
        const response = await this.post<SearchResponse>('/assets/search', searchRequest);
        return response.data!;
      } else {
        // Large file: upload to S3 temp location first
        const tempS3Uri = await this.uploadSearchFileToTemp(file, request.queryType);
        const searchRequest = {
          query: tempS3Uri,
          queryType: request.queryType,
          queryFilename: file.name,  // Add filename for document processing
          targetTypes: request.targetTypes,
          topK: request.topK,
          queryS3Uri: tempS3Uri,
        };
        const response = await this.post<SearchResponse>('/assets/search', searchRequest);
        return response.data!;
      }
    } else {
      // Text-based search
      const response = await this.post<SearchResponse>('/assets/search', request);
      return response.data!;
    }
  }

  /**
   * Convert file to base64
   */
  private fileToBase64(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const result = reader.result as string;
        // Remove data URL prefix (e.g., "data:image/png;base64,")
        const base64 = result.split(',')[1];
        resolve(base64);
      };
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  /**
   * Upload search file to temporary S3 location
   */
  async uploadSearchFileToTemp(
    file: File,
    queryType: QueryType
  ): Promise<string> {
    try {
      // Get presigned URL for temp location
      const response = await this.post<{ presignedUrl: string; s3Uri: string }>('/assets/search/upload-temp', {
        filename: file.name,
        queryType,
        fileSize: file.size,
      });

      const { presignedUrl, s3Uri } = response.data!;

      // Upload to S3
      await this.uploadToS3(presignedUrl, file);

      return s3Uri;
    } catch (error) {
      console.error('Failed to upload search file to temp:', error);
      throw error;
    }
  }

  /**
   * Get unique categories
   */
  async getCategories(): Promise<CategoriesResponse> {
    const response = await this.get<CategoriesResponse>('/categories');
    return response.data!;
  }

  /**
   * Health check (no auth required)
   */
  async healthCheck(): Promise<HealthResponse> {
    const response = await this.get<HealthResponse>('/health', undefined, false);
    return response.data!;
  }
}

// Export singleton instance
export const apiClient = new APIClient();

export default apiClient;
