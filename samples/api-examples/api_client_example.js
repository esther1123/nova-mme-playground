/**
 * Nova MME API Client Example (Node.js)
 * Demonstrates how to authenticate and call the Nova Multimodal Embedding API
 */

const AWS = require('aws-sdk');
const axios = require('axios');
const fs = require('fs');
const FormData = require('form-data');

class NovaMMEClient {
    constructor(username, password, config = {}) {
        // Configuration - replace with your actual values
        this.baseUrl = config.baseUrl || 'https://<api-gateway-id>.execute-api.<region>.amazonaws.com';
        this.userPoolId = config.userPoolId || '<region>_<pool-id>';
        this.clientId = config.clientId || '<client-id>';
        this.region = config.region || '<aws-region>';
        
        // Configure AWS SDK
        AWS.config.update({ region: this.region });
        this.cognitoIdentityServiceProvider = new AWS.CognitoIdentityServiceProvider();
        
        this.token = null;
        this.headers = {};
        
        // Authenticate on initialization
        this.authenticate(username, password);
    }
    
    async authenticate(username, password) {
        try {
            const params = {
                AuthFlow: 'USER_PASSWORD_AUTH',
                ClientId: this.clientId,
                AuthParameters: {
                    USERNAME: username,
                    PASSWORD: password
                }
            };
            
            const result = await this.cognitoIdentityServiceProvider.initiateAuth(params).promise();
            this.token = result.AuthenticationResult.AccessToken;
            this.headers = {
                'Authorization': `Bearer ${this.token}`,
                'Content-Type': 'application/json'
            };
            
            console.log('Authentication successful');
        } catch (error) {
            throw new Error(`Authentication failed: ${error.message}`);
        }
    }
    
    async healthCheck() {
        const response = await axios.get(`${this.baseUrl}/health`);
        return response.data;
    }
    
    async listAssets(assetType, options = {}) {
        const params = {
            assetType,
            limit: options.limit || 10,
            ...(options.lastKey && { lastKey: options.lastKey }),
            ...(options.category && { category: options.category })
        };
        
        const response = await axios.get(`${this.baseUrl}/assets`, {
            headers: this.headers,
            params
        });
        return response.data;
    }
    
    async getCategories() {
        const response = await axios.get(`${this.baseUrl}/categories`, {
            headers: this.headers
        });
        return response.data.categories;
    }
    
    async getPresignedUploadUrl(fileName, fileType, category) {
        const data = {
            fileName,
            fileType,
            category
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/presigned-url`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async uploadFileDirect(filePath, category) {
        const fileName = require('path').basename(filePath);
        const fileType = require('mime-types').lookup(filePath) || 'application/octet-stream';
        
        // Get presigned URL
        const presignedData = await this.getPresignedUploadUrl(fileName, fileType, category);
        
        // Create form data for S3 upload
        const form = new FormData();
        Object.keys(presignedData.fields).forEach(key => {
            form.append(key, presignedData.fields[key]);
        });
        form.append('file', fs.createReadStream(filePath));
        
        // Upload to S3
        const uploadResponse = await axios.post(presignedData.uploadUrl, form, {
            headers: form.getHeaders()
        });
        
        if (uploadResponse.status === 204) {
            return presignedData.assetId;
        } else {
            throw new Error(`Upload failed: ${uploadResponse.data}`);
        }
    }
    
    async uploadSmallFile(filePath, category) {
        const fileName = require('path').basename(filePath);
        const fileContent = fs.readFileSync(filePath, { encoding: 'base64' });
        
        const data = {
            fileName,
            fileContent,
            category
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/upload`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async searchText(query, options = {}) {
        const data = {
            query,
            queryType: 'text',
            topK: options.topK || 20,
            ...(options.targetTypes && { targetTypes: options.targetTypes })
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/search`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async searchWithFile(filePath, queryType, options = {}) {
        const fileName = require('path').basename(filePath);
        const fileStats = fs.statSync(filePath);
        
        let data;
        
        if (fileStats.size < 10 * 1024 * 1024) { // 10MB
            // Small file - encode as base64
            const fileContent = fs.readFileSync(filePath, { encoding: 'base64' });
            data = {
                query: fileContent,
                queryType,
                topK: options.topK || 20,
                ...(options.targetTypes && { targetTypes: options.targetTypes })
            };
        } else {
            // Large file - upload to temp location first
            const fileType = require('mime-types').lookup(filePath) || 'application/octet-stream';
            const tempUpload = await this.getTempUploadUrl(fileName, fileType);
            
            // Upload to temp location
            const fileStream = fs.createReadStream(filePath);
            await axios.put(tempUpload.uploadUrl, fileStream, {
                headers: { 'Content-Type': fileType }
            });
            
            data = {
                queryS3Uri: tempUpload.s3Uri,
                queryType,
                topK: options.topK || 20,
                ...(options.targetTypes && { targetTypes: options.targetTypes })
            };
        }
        
        const response = await axios.post(`${this.baseUrl}/assets/search`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async getTempUploadUrl(fileName, fileType) {
        const data = {
            fileName,
            fileType
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/search/upload-temp`, data, {
            headers: this.headers
        });
        return response.data;
    }
}

// Example usage
async function main() {
    try {
        // Configuration - replace with your actual values
        const config = {
            baseUrl: 'https://<api-gateway-id>.execute-api.<region>.amazonaws.com',
            userPoolId: '<region>_<pool-id>',
            clientId: '<client-id>',
            region: '<aws-region>'
        };
        
        // Initialize client with Cognito credentials
        const client = new NovaMMEClient('<your_username>', '<your_password>', config);
        
        // Health check
        const health = await client.healthCheck();
        console.log('Health check:', health);
        
        // List documents
        const documents = await client.listAssets('documents', { limit: 5 });
        console.log(`Found ${documents.assets.length} documents`);
        
        // Get categories
        const categories = await client.getCategories();
        console.log('Available categories:', categories);
        
        // Search with text
        const searchResults = await client.searchText('machine learning research', {
            targetTypes: ['documents'],
            topK: 10
        });
        console.log(`Search found ${searchResults.results.length} results`);
        
        // Upload a file (uncomment to use)
        // const assetId = await client.uploadFileDirect('./example.pdf', 'research');
        // console.log(`Uploaded file with ID: ${assetId}`);
        
        // Search with image file (uncomment to use)
        // const imageResults = await client.searchWithFile('./example.jpg', 'image', {
        //     targetTypes: ['images', 'documents']
        // });
        // console.log(`Image search found ${imageResults.results.length} results`);
        
    } catch (error) {
        console.error('Error:', error.message);
    }
}

// Run example if this file is executed directly
if (require.main === module) {
    main();
}

module.exports = NovaMMEClient;
        
        // Configure AWS SDK
        AWS.config.update({ region: this.region });
        this.cognitoIdentityServiceProvider = new AWS.CognitoIdentityServiceProvider();
        
        this.token = null;
        this.headers = {};
        
        // Authenticate on initialization
        this.authenticate(username, password);
    }
    
    async authenticate(username, password) {
        try {
            const params = {
                AuthFlow: 'USER_PASSWORD_AUTH',
                ClientId: this.clientId,
                AuthParameters: {
                    USERNAME: username,
                    PASSWORD: password
                }
            };
            
            const result = await this.cognitoIdentityServiceProvider.initiateAuth(params).promise();
            this.token = result.AuthenticationResult.AccessToken;
            this.headers = {
                'Authorization': `Bearer ${this.token}`,
                'Content-Type': 'application/json'
            };
            
            console.log('Authentication successful');
        } catch (error) {
            throw new Error(`Authentication failed: ${error.message}`);
        }
    }
    
    async healthCheck() {
        const response = await axios.get(`${this.baseUrl}/health`);
        return response.data;
    }
    
    async listAssets(assetType, options = {}) {
        const params = {
            assetType,
            limit: options.limit || 10,
            ...(options.lastKey && { lastKey: options.lastKey }),
            ...(options.category && { category: options.category })
        };
        
        const response = await axios.get(`${this.baseUrl}/assets`, {
            headers: this.headers,
            params
        });
        return response.data;
    }
    
    async getCategories() {
        const response = await axios.get(`${this.baseUrl}/categories`, {
            headers: this.headers
        });
        return response.data.categories;
    }
    
    async getPresignedUploadUrl(fileName, fileType, category) {
        const data = {
            fileName,
            fileType,
            category
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/presigned-url`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async uploadFileDirect(filePath, category) {
        const fileName = require('path').basename(filePath);
        const fileType = require('mime-types').lookup(filePath) || 'application/octet-stream';
        
        // Get presigned URL
        const presignedData = await this.getPresignedUploadUrl(fileName, fileType, category);
        
        // Create form data for S3 upload
        const form = new FormData();
        Object.keys(presignedData.fields).forEach(key => {
            form.append(key, presignedData.fields[key]);
        });
        form.append('file', fs.createReadStream(filePath));
        
        // Upload to S3
        const uploadResponse = await axios.post(presignedData.uploadUrl, form, {
            headers: form.getHeaders()
        });
        
        if (uploadResponse.status === 204) {
            return presignedData.assetId;
        } else {
            throw new Error(`Upload failed: ${uploadResponse.data}`);
        }
    }
    
    async uploadSmallFile(filePath, category) {
        const fileName = require('path').basename(filePath);
        const fileContent = fs.readFileSync(filePath, { encoding: 'base64' });
        
        const data = {
            fileName,
            fileContent,
            category
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/upload`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async searchText(query, options = {}) {
        const data = {
            query,
            queryType: 'text',
            topK: options.topK || 20,
            ...(options.targetTypes && { targetTypes: options.targetTypes })
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/search`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async searchWithFile(filePath, queryType, options = {}) {
        const fileName = require('path').basename(filePath);
        const fileStats = fs.statSync(filePath);
        
        let data;
        
        if (fileStats.size < 10 * 1024 * 1024) { // 10MB
            // Small file - encode as base64
            const fileContent = fs.readFileSync(filePath, { encoding: 'base64' });
            data = {
                query: fileContent,
                queryType,
                topK: options.topK || 20,
                ...(options.targetTypes && { targetTypes: options.targetTypes })
            };
        } else {
            // Large file - upload to temp location first
            const fileType = require('mime-types').lookup(filePath) || 'application/octet-stream';
            const tempUpload = await this.getTempUploadUrl(fileName, fileType);
            
            // Upload to temp location
            const fileStream = fs.createReadStream(filePath);
            await axios.put(tempUpload.uploadUrl, fileStream, {
                headers: { 'Content-Type': fileType }
            });
            
            data = {
                queryS3Uri: tempUpload.s3Uri,
                queryType,
                topK: options.topK || 20,
                ...(options.targetTypes && { targetTypes: options.targetTypes })
            };
        }
        
        const response = await axios.post(`${this.baseUrl}/assets/search`, data, {
            headers: this.headers
        });
        return response.data;
    }
    
    async getTempUploadUrl(fileName, fileType) {
        const data = {
            fileName,
            fileType
        };
        
        const response = await axios.post(`${this.baseUrl}/assets/search/upload-temp`, data, {
            headers: this.headers
        });
        return response.data;
    }
}

// Example usage
async function main() {
    try {
        // Initialize client with Cognito credentials
        const client = new NovaMMEClient('your_username', 'your_password');
        
        // Health check
        const health = await client.healthCheck();
        console.log('Health check:', health);
        
        // List documents
        const documents = await client.listAssets('documents', { limit: 5 });
        console.log(`Found ${documents.assets.length} documents`);
        
        // Get categories
        const categories = await client.getCategories();
        console.log('Available categories:', categories);
        
        // Search with text
        const searchResults = await client.searchText('machine learning research', {
            targetTypes: ['documents'],
            topK: 10
        });
        console.log(`Search found ${searchResults.results.length} results`);
        
        // Upload a file (uncomment to use)
        // const assetId = await client.uploadFileDirect('./example.pdf', 'research');
        // console.log(`Uploaded file with ID: ${assetId}`);
        
        // Search with image file (uncomment to use)
        // const imageResults = await client.searchWithFile('./example.jpg', 'image', {
        //     targetTypes: ['images', 'documents']
        // });
        // console.log(`Image search found ${imageResults.results.length} results`);
        
    } catch (error) {
        console.error('Error:', error.message);
    }
}

// Run example if this file is executed directly
if (require.main === module) {
    main();
}

module.exports = NovaMMEClient;
