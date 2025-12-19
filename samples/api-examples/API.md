# Nova MME API Documentation

## Base URL
```
https://<api-gateway-id>.execute-api.<region>.amazonaws.com
```

## Authentication

All endpoints (except `/health`) require JWT authentication via Amazon Cognito.

### Get JWT Token
```bash
JWT_TOKEN=$(aws cognito-idp initiate-auth \
    --auth-flow USER_PASSWORD_AUTH \
    --client-id "<client-id>" \
    --auth-parameters USERNAME=<username>,PASSWORD=<password> \
    --query 'AuthenticationResult.AccessToken' --output text)
```

### Request Header
```
Authorization: Bearer <JWT_TOKEN>
```

---

## Endpoints

### 1. Health Check

**GET** `/health`

No authentication required.

```bash
curl -X GET "$BASE_URL/health"
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-12-18T09:12:55.180Z"
}
```

---

### 2. List Assets

**GET** `/assets`

**Query Parameters:**
| Parameter | Required | Description |
|-----------|----------|-------------|
| `assetType` | Yes | `document`, `image`, `audio`, `video` |
| `limit` | No | Items per page (default: 10, max: 50) |
| `lastKey` | No | Pagination token from previous response |
| `category` | No | Filter by category |

```bash
curl -X GET "$BASE_URL/assets?assetType=document&limit=10" \
    -H "Authorization: Bearer $JWT_TOKEN"
```

**Response:**
```json
{
  "success": true,
  "data": {
    "assets": [
      {
        "assetId": "uuid",
        "fileName": "example.pdf",
        "assetType": "document",
        "category": "research",
        "uploadedAt": "2025-12-18T09:00:00Z",
        "fileSize": 1024000,
        "mimeType": "application/pdf",
        "presignedUrl": "https://s3.amazonaws.com/..."
      }
    ],
    "lastKey": "pagination_token",
    "hasMore": true
  }
}
```

---

### 3. Get Categories

**GET** `/categories`

```bash
curl -X GET "$BASE_URL/categories" \
    -H "Authorization: Bearer $JWT_TOKEN"
```

**Response:**
```json
{
  "categories": ["research", "presentation", "documentation", "media"]
}
```

---

### 4. Get Presigned Upload URL

**POST** `/assets/presigned-url`

```bash
curl -X POST "$BASE_URL/assets/presigned-url" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "fileName": "document.pdf",
      "fileType": "application/pdf",
      "category": "research"
    }'
```

**Response:**
```json
{
  "uploadUrl": "https://s3.amazonaws.com/...",
  "assetId": "uuid",
  "fields": {
    "key": "assets/uuid/document.pdf",
    "policy": "...",
    "signature": "..."
  }
}
```

---

### 5. Search Assets

**POST** `/assets/search`

**Request Body:**
| Field | Required | Description |
|-------|----------|-------------|
| `query` | Yes | Search text or base64 encoded file |
| `queryType` | Yes | `text`, `image`, `audio`, `video`, `document` |
| `queryS3Uri` | No | S3 URI for large files |
| `targetTypes` | No | Array of types to search |
| `topK` | No | Number of results (default: 20) |

```bash
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "query": "machine learning",
      "queryType": "text",
      "targetTypes": ["document", "image"],
      "topK": 10
    }'
```

**Response:**
```json
{
  "success": true,
  "data": {
    "results": [
      {
        "assetId": "uuid",
        "fileName": "ml-paper.pdf",
        "assetType": "document",
        "similarity": 0.95,
        "presignedUrl": "https://s3.amazonaws.com/..."
      }
    ],
    "totalResults": 15
  }
}
```

---

### 6. Get Temp Upload URL for Search

**POST** `/assets/search/upload-temp`

For uploading large files to use as search queries.

```bash
curl -X POST "$BASE_URL/assets/search/upload-temp" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "fileName": "query-video.mp4",
      "fileType": "video/mp4"
    }'
```

**Response:**
```json
{
  "uploadUrl": "https://s3.amazonaws.com/...",
  "s3Uri": "s3://bucket/temp/uuid/query-video.mp4",
  "expiresIn": 3600
}
```

---

## Error Responses

```json
{
  "success": false,
  "error": {
    "code": "ERROR_400",
    "message": "Error description"
  }
}
```

**HTTP Status Codes:**
| Code | Description |
|------|-------------|
| 400 | Bad Request - Invalid parameters |
| 401 | Unauthorized - Missing/invalid JWT |
| 403 | Forbidden - Insufficient permissions |
| 404 | Not Found |
| 500 | Internal Server Error |

---

## Quick Start

### Configuration

After `npx cdk deploy --all`, get these values from outputs:
```
NovaMmeBackend.APIUrlOutput = https://abc123.execute-api.us-east-1.amazonaws.com
NovaMmeBackend.UserPoolIdOutput = us-east-1_ABC123
NovaMmeBackend.UserPoolClientIdOutput = 1a2b3c4d5e6f7g8h9i0j
```

### Setup Environment
```bash
export BASE_URL="https://abc123.execute-api.us-east-1.amazonaws.com"
export CLIENT_ID="1a2b3c4d5e6f7g8h9i0j"

JWT_TOKEN=$(aws cognito-idp initiate-auth \
    --auth-flow USER_PASSWORD_AUTH \
    --client-id "$CLIENT_ID" \
    --auth-parameters USERNAME=<user>,PASSWORD=<pass> \
    --query 'AuthenticationResult.AccessToken' --output text)
```

### Test API
```bash
# Health check
curl "$BASE_URL/health"

# List documents
curl "$BASE_URL/assets?assetType=document" -H "Authorization: Bearer $JWT_TOKEN"

# Search
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"query": "test", "queryType": "text"}'
```

---

## Rate Limits

- 100 requests per minute per user
- 10 MB max file size for direct upload
- Use presigned URLs for files > 10 MB
