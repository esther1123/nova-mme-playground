#!/bin/bash
# Nova MME API - cURL Examples
# Replace placeholders with actual values from your deployment

# Configuration - replace with your actual values
# BASE_URL="https://<api-gateway-id>.execute-api.<region>.amazonaws.com"
# USER_POOL_ID="<region>_<pool-id>"
# CLIENT_ID="<client-id>"
# JWT_TOKEN="<your-jwt-token>"

# Function to get JWT token using AWS CLI (requires aws-cli and jq)
get_jwt_token() {
    local username="$1"
    local password="$2"
    
    aws cognito-idp initiate-auth \
        --auth-flow USER_PASSWORD_AUTH \
        --client-id "$CLIENT_ID" \
        --auth-parameters USERNAME="$username",PASSWORD="$password" \
        --query 'AuthenticationResult.AccessToken' \
        --output text
}

# Uncomment and set your credentials to get token automatically
# JWT_TOKEN=$(get_jwt_token "<your_username>" "<your_password>")

echo "=== Nova MME API Examples ==="
echo "Base URL: $BASE_URL"
echo "JWT Token: ${JWT_TOKEN:0:20}..."
echo

# 1. Health Check (no auth required)
echo "1. Health Check"
curl -X GET "$BASE_URL/health" \
    -H "Content-Type: application/json" | jq
echo

# 2. List Documents
echo "2. List Documents"
curl -X GET "$BASE_URL/assets?assetType=documents&limit=5" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 3. List Images with Category Filter
echo "3. List Images (with category filter)"
curl -X GET "$BASE_URL/assets?assetType=images&limit=10&category=media" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 4. Get Categories
echo "4. Get Categories"
curl -X GET "$BASE_URL/categories" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 5. Get Presigned Upload URL
echo "5. Get Presigned Upload URL"
curl -X POST "$BASE_URL/assets/presigned-url" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "example.pdf",
        "fileType": "application/pdf",
        "category": "research"
    }' | jq
echo

# 6. Upload Small File (Base64 encoded)
echo "6. Upload Small File"
# First, encode a file to base64 (example with a small text file)
# echo "Hello World" | base64 > /tmp/encoded.txt
# FILE_CONTENT=$(cat /tmp/encoded.txt)

curl -X POST "$BASE_URL/assets/upload" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "hello.txt",
        "fileContent": "SGVsbG8gV29ybGQK",
        "category": "test"
    }' | jq
echo

# 7. Text Search
echo "7. Text Search"
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "query": "machine learning artificial intelligence",
        "queryType": "text",
        "targetTypes": ["documents", "images"],
        "topK": 10
    }' | jq
echo

# 8. Image Search (with base64 encoded image)
echo "8. Image Search"
# To encode an image: base64 -i image.jpg -o encoded_image.txt
# IMAGE_CONTENT=$(cat encoded_image.txt)

curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "query": "<BASE64_ENCODED_IMAGE_CONTENT>",
        "queryType": "image",
        "targetTypes": ["images", "documents"],
        "topK": 5
    }' | jq
echo

# 9. Search with S3 URI (for large files)
echo "9. Search with S3 URI"
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "queryS3Uri": "s3://<bucket>/temp/<file-key>",
        "queryType": "video",
        "targetTypes": ["videos"],
        "topK": 10
    }' | jq
echo

# 10. Get Temp Upload URL for Search
echo "10. Get Temp Upload URL for Search"
curl -X POST "$BASE_URL/assets/search/upload-temp" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "large-video.mp4",
        "fileType": "video/mp4"
    }' | jq
echo

# Example: Complete file upload workflow
echo "=== Complete Upload Workflow Example ==="

# Step 1: Get presigned URL
echo "Step 1: Getting presigned URL..."
PRESIGNED_RESPONSE=$(curl -s -X POST "$BASE_URL/assets/presigned-url" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "test-document.pdf",
        "fileType": "application/pdf",
        "category": "research"
    }')

echo "Presigned URL response:"
echo "$PRESIGNED_RESPONSE" | jq

# Extract upload URL and fields (requires jq)
UPLOAD_URL=$(echo "$PRESIGNED_RESPONSE" | jq -r '.uploadUrl')
ASSET_ID=$(echo "$PRESIGNED_RESPONSE" | jq -r '.assetId')

echo "Upload URL: $UPLOAD_URL"
echo "Asset ID: $ASSET_ID"

# Step 2: Upload file to S3 (example with curl)
# Note: In practice, you'd use the fields from the presigned response
echo "Step 2: Upload file to S3 (example command):"
echo "curl -X POST '$UPLOAD_URL' \\"
echo "    -F 'key=assets/$ASSET_ID/test-document.pdf' \\"
echo "    -F 'policy=<POLICY_FROM_RESPONSE>' \\"
echo "    -F 'signature=<SIGNATURE_FROM_RESPONSE>' \\"
echo "    -F 'file=@/path/to/your/file.pdf'"

echo
echo "=== Authentication Helper ==="
echo "To get JWT token using AWS CLI:"
echo "aws cognito-idp initiate-auth \\"
echo "    --auth-flow USER_PASSWORD_AUTH \\"
echo "    --client-id $CLIENT_ID \\"
echo "    --auth-parameters USERNAME=<your_username>,PASSWORD=<your_password> \\"
echo "    --query 'AuthenticationResult.AccessToken' \\"
echo "    --output text"

echo
echo "=== Configuration Setup ==="
echo "Replace the following placeholders with your actual values:"
echo "- <api-gateway-id>: Your API Gateway ID"
echo "- <region>: Your AWS region (e.g., us-east-1)"
echo "- <pool-id>: Your Cognito User Pool ID suffix"
echo "- <client-id>: Your Cognito User Pool Client ID"
echo "- <your_username>: Your Cognito username"
echo "- <your_password>: Your Cognito password"

echo "=== Nova MME API Examples ==="
echo "Base URL: $BASE_URL"
echo "JWT Token: ${JWT_TOKEN:0:20}..."
echo

# 1. Health Check (no auth required)
echo "1. Health Check"
curl -X GET "$BASE_URL/health" \
    -H "Content-Type: application/json" | jq
echo

# 2. List Documents
echo "2. List Documents"
curl -X GET "$BASE_URL/assets?assetType=documents&limit=5" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 3. List Images with Category Filter
echo "3. List Images (with category filter)"
curl -X GET "$BASE_URL/assets?assetType=images&limit=10&category=media" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 4. Get Categories
echo "4. Get Categories"
curl -X GET "$BASE_URL/categories" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" | jq
echo

# 5. Get Presigned Upload URL
echo "5. Get Presigned Upload URL"
curl -X POST "$BASE_URL/assets/presigned-url" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "example.pdf",
        "fileType": "application/pdf",
        "category": "research"
    }' | jq
echo

# 6. Upload Small File (Base64 encoded)
echo "6. Upload Small File"
# First, encode a file to base64 (example with a small text file)
# echo "Hello World" | base64 > /tmp/encoded.txt
# FILE_CONTENT=$(cat /tmp/encoded.txt)

curl -X POST "$BASE_URL/assets/upload" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "hello.txt",
        "fileContent": "SGVsbG8gV29ybGQK",
        "category": "test"
    }' | jq
echo

# 7. Text Search
echo "7. Text Search"
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "query": "machine learning artificial intelligence",
        "queryType": "text",
        "targetTypes": ["documents", "images"],
        "topK": 10
    }' | jq
echo

# 8. Image Search (with base64 encoded image)
echo "8. Image Search"
# To encode an image: base64 -i image.jpg -o encoded_image.txt
# IMAGE_CONTENT=$(cat encoded_image.txt)

curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "query": "BASE64_ENCODED_IMAGE_CONTENT",
        "queryType": "image",
        "targetTypes": ["images", "documents"],
        "topK": 5
    }' | jq
echo

# 9. Search with S3 URI (for large files)
echo "9. Search with S3 URI"
curl -X POST "$BASE_URL/assets/search" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "queryS3Uri": "s3://bucket/temp/large-video.mp4",
        "queryType": "video",
        "targetTypes": ["videos"],
        "topK": 10
    }' | jq
echo

# 10. Get Temp Upload URL for Search
echo "10. Get Temp Upload URL for Search"
curl -X POST "$BASE_URL/assets/search/upload-temp" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "large-video.mp4",
        "fileType": "video/mp4"
    }' | jq
echo

# Example: Complete file upload workflow
echo "=== Complete Upload Workflow Example ==="

# Step 1: Get presigned URL
echo "Step 1: Getting presigned URL..."
PRESIGNED_RESPONSE=$(curl -s -X POST "$BASE_URL/assets/presigned-url" \
    -H "Authorization: Bearer $JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "fileName": "test-document.pdf",
        "fileType": "application/pdf",
        "category": "research"
    }')

echo "Presigned URL response:"
echo "$PRESIGNED_RESPONSE" | jq

# Extract upload URL and fields (requires jq)
UPLOAD_URL=$(echo "$PRESIGNED_RESPONSE" | jq -r '.uploadUrl')
ASSET_ID=$(echo "$PRESIGNED_RESPONSE" | jq -r '.assetId')

echo "Upload URL: $UPLOAD_URL"
echo "Asset ID: $ASSET_ID"

# Step 2: Upload file to S3 (example with curl)
# Note: In practice, you'd use the fields from the presigned response
echo "Step 2: Upload file to S3 (example command):"
echo "curl -X POST '$UPLOAD_URL' \\"
echo "    -F 'key=assets/$ASSET_ID/test-document.pdf' \\"
echo "    -F 'policy=POLICY_FROM_RESPONSE' \\"
echo "    -F 'signature=SIGNATURE_FROM_RESPONSE' \\"
echo "    -F 'file=@/path/to/your/file.pdf'"

echo
echo "=== Authentication Helper ==="
echo "To get JWT token using AWS CLI:"
echo "aws cognito-idp initiate-auth \\"
echo "    --auth-flow USER_PASSWORD_AUTH \\"
echo "    --client-id 7q06p549ebnvi57frrcthaomlk \\"
echo "    --auth-parameters USERNAME=your_username,PASSWORD=your_password \\"
echo "    --query 'AuthenticationResult.AccessToken' \\"
echo "    --output text"
