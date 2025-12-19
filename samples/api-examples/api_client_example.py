#!/usr/bin/env python3
"""
Nova MME API Client Example
Demonstrates how to authenticate and call the Nova Multimodal Embedding API
"""

import boto3
import requests
import json
import base64
from typing import Optional, Dict, Any, List

class NovaMMEClient:
    def __init__(self, username: str, password: str, 
                 base_url: str = None, user_pool_id: str = None, 
                 client_id: str = None, region: str = None):
        # Configuration - replace with your actual values
        self.base_url = base_url or "https://<api-gateway-id>.execute-api.<region>.amazonaws.com"
        self.user_pool_id = user_pool_id or "<region>_<pool-id>"
        self.client_id = client_id or "<client-id>"
        self.region = region or "<aws-region>"
        
        # Authenticate and get JWT token
        self.token = self._authenticate(username, password)
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
    
    def _authenticate(self, username: str, password: str) -> str:
        """Authenticate with Cognito and return JWT token"""
        cognito_client = boto3.client('cognito-idp', region_name=self.region)
        
        try:
            response = cognito_client.initiate_auth(
                ClientId=self.client_id,
                AuthFlow='USER_PASSWORD_AUTH',
                AuthParameters={
                    'USERNAME': username,
                    'PASSWORD': password
                }
            )
            return response['AuthenticationResult']['AccessToken']
        except Exception as e:
            raise Exception(f"Authentication failed: {str(e)}")
    
    def health_check(self) -> Dict[str, Any]:
        """Check API health (no auth required)"""
        response = requests.get(f"{self.base_url}/health")
        return response.json()
    
    def list_assets(self, asset_type: str, limit: int = 10, 
                   last_key: Optional[str] = None, 
                   category: Optional[str] = None) -> Dict[str, Any]:
        """List assets by type"""
        params = {"assetType": asset_type, "limit": limit}
        if last_key:
            params["lastKey"] = last_key
        if category:
            params["category"] = category
            
        response = requests.get(
            f"{self.base_url}/assets",
            headers=self.headers,
            params=params
        )
        return response.json()
    
    def get_categories(self) -> List[str]:
        """Get available categories"""
        response = requests.get(
            f"{self.base_url}/categories",
            headers=self.headers
        )
        return response.json()["categories"]
    
    def get_presigned_upload_url(self, file_name: str, file_type: str, 
                                category: str) -> Dict[str, Any]:
        """Get presigned URL for file upload"""
        data = {
            "fileName": file_name,
            "fileType": file_type,
            "category": category
        }
        response = requests.post(
            f"{self.base_url}/assets/presigned-url",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def upload_file_direct(self, file_path: str, category: str) -> str:
        """Upload file using presigned URL"""
        import os
        import mimetypes
        
        file_name = os.path.basename(file_path)
        file_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        
        # Get presigned URL
        presigned_data = self.get_presigned_upload_url(file_name, file_type, category)
        
        # Upload file to S3
        with open(file_path, 'rb') as f:
            files = {'file': (file_name, f, file_type)}
            data = presigned_data['fields']
            
            upload_response = requests.post(
                presigned_data['uploadUrl'],
                data=data,
                files=files
            )
        
        if upload_response.status_code == 204:
            return presigned_data['assetId']
        else:
            raise Exception(f"Upload failed: {upload_response.text}")
    
    def upload_small_file(self, file_path: str, category: str) -> Dict[str, Any]:
        """Upload small file directly (< 10MB)"""
        import os
        
        with open(file_path, 'rb') as f:
            file_content = base64.b64encode(f.read()).decode('utf-8')
        
        data = {
            "fileName": os.path.basename(file_path),
            "fileContent": file_content,
            "category": category
        }
        
        response = requests.post(
            f"{self.base_url}/assets/upload",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def search_text(self, query: str, target_types: Optional[List[str]] = None, 
                   top_k: int = 20) -> Dict[str, Any]:
        """Search assets using text query"""
        data = {
            "query": query,
            "queryType": "text",
            "topK": top_k
        }
        if target_types:
            data["targetTypes"] = target_types
            
        response = requests.post(
            f"{self.base_url}/assets/search",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def search_with_file(self, file_path: str, query_type: str,
                        target_types: Optional[List[str]] = None,
                        top_k: int = 20) -> Dict[str, Any]:
        """Search assets using file as query"""
        import os
        
        # For small files, encode as base64
        file_size = os.path.getsize(file_path)
        if file_size < 10 * 1024 * 1024:  # 10MB
            with open(file_path, 'rb') as f:
                file_content = base64.b64encode(f.read()).decode('utf-8')
            
            data = {
                "query": file_content,
                "queryType": query_type,
                "topK": top_k
            }
        else:
            # For large files, upload to temp location first
            temp_upload = self.get_temp_upload_url(
                os.path.basename(file_path),
                f"application/octet-stream"
            )
            
            # Upload to temp location
            with open(file_path, 'rb') as f:
                requests.put(temp_upload['uploadUrl'], data=f.read())
            
            data = {
                "queryS3Uri": temp_upload['s3Uri'],
                "queryType": query_type,
                "topK": top_k
            }
        
        if target_types:
            data["targetTypes"] = target_types
            
        response = requests.post(
            f"{self.base_url}/assets/search",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def get_temp_upload_url(self, file_name: str, file_type: str) -> Dict[str, Any]:
        """Get temporary upload URL for search queries"""
        data = {
            "fileName": file_name,
            "fileType": file_type
        }
        response = requests.post(
            f"{self.base_url}/assets/search/upload-temp",
            headers=self.headers,
            json=data
        )
        return response.json()


# Example usage
if __name__ == "__main__":
    # Configuration - replace with your actual values
    CONFIG = {
        'base_url': 'https://<api-gateway-id>.execute-api.<region>.amazonaws.com',
        'user_pool_id': '<region>_<pool-id>',
        'client_id': '<client-id>',
        'region': '<aws-region>'
    }
    
    # Initialize client with Cognito credentials
    client = NovaMMEClient(
        username="<your_username>", 
        password="<your_password>",
        **CONFIG
    )
    
    # Health check
    print("Health check:", client.health_check())
    
    # List documents
    documents = client.list_assets("documents", limit=5)
    print(f"Found {len(documents['assets'])} documents")
    
    # Get categories
    categories = client.get_categories()
    print("Available categories:", categories)
    
    # Search with text
    search_results = client.search_text(
        "machine learning research",
        target_types=["documents"],
        top_k=10
    )
    print(f"Search found {len(search_results['results'])} results")
    
    # Upload a file
    # asset_id = client.upload_file_direct("./example.pdf", "research")
    # print(f"Uploaded file with ID: {asset_id}")
    
    # Search with image file
    # image_results = client.search_with_file(
    #     "./example.jpg",
    #     "image",
    #     target_types=["images", "documents"]
    # )
    # print(f"Image search found {len(image_results['results'])} results")
        
        # Authenticate and get JWT token
        self.token = self._authenticate(username, password)
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
    
    def _authenticate(self, username: str, password: str) -> str:
        """Authenticate with Cognito and return JWT token"""
        cognito_client = boto3.client('cognito-idp', region_name=self.region)
        
        try:
            response = cognito_client.initiate_auth(
                ClientId=self.client_id,
                AuthFlow='USER_PASSWORD_AUTH',
                AuthParameters={
                    'USERNAME': username,
                    'PASSWORD': password
                }
            )
            return response['AuthenticationResult']['AccessToken']
        except Exception as e:
            raise Exception(f"Authentication failed: {str(e)}")
    
    def health_check(self) -> Dict[str, Any]:
        """Check API health (no auth required)"""
        response = requests.get(f"{self.base_url}/health")
        return response.json()
    
    def list_assets(self, asset_type: str, limit: int = 10, 
                   last_key: Optional[str] = None, 
                   category: Optional[str] = None) -> Dict[str, Any]:
        """List assets by type"""
        params = {"assetType": asset_type, "limit": limit}
        if last_key:
            params["lastKey"] = last_key
        if category:
            params["category"] = category
            
        response = requests.get(
            f"{self.base_url}/assets",
            headers=self.headers,
            params=params
        )
        return response.json()
    
    def get_categories(self) -> List[str]:
        """Get available categories"""
        response = requests.get(
            f"{self.base_url}/categories",
            headers=self.headers
        )
        return response.json()["categories"]
    
    def get_presigned_upload_url(self, file_name: str, file_type: str, 
                                category: str) -> Dict[str, Any]:
        """Get presigned URL for file upload"""
        data = {
            "fileName": file_name,
            "fileType": file_type,
            "category": category
        }
        response = requests.post(
            f"{self.base_url}/assets/presigned-url",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def upload_file_direct(self, file_path: str, category: str) -> str:
        """Upload file using presigned URL"""
        import os
        import mimetypes
        
        file_name = os.path.basename(file_path)
        file_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        
        # Get presigned URL
        presigned_data = self.get_presigned_upload_url(file_name, file_type, category)
        
        # Upload file to S3
        with open(file_path, 'rb') as f:
            files = {'file': (file_name, f, file_type)}
            data = presigned_data['fields']
            
            upload_response = requests.post(
                presigned_data['uploadUrl'],
                data=data,
                files=files
            )
        
        if upload_response.status_code == 204:
            return presigned_data['assetId']
        else:
            raise Exception(f"Upload failed: {upload_response.text}")
    
    def upload_small_file(self, file_path: str, category: str) -> Dict[str, Any]:
        """Upload small file directly (< 10MB)"""
        import os
        
        with open(file_path, 'rb') as f:
            file_content = base64.b64encode(f.read()).decode('utf-8')
        
        data = {
            "fileName": os.path.basename(file_path),
            "fileContent": file_content,
            "category": category
        }
        
        response = requests.post(
            f"{self.base_url}/assets/upload",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def search_text(self, query: str, target_types: Optional[List[str]] = None, 
                   top_k: int = 20) -> Dict[str, Any]:
        """Search assets using text query"""
        data = {
            "query": query,
            "queryType": "text",
            "topK": top_k
        }
        if target_types:
            data["targetTypes"] = target_types
            
        response = requests.post(
            f"{self.base_url}/assets/search",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def search_with_file(self, file_path: str, query_type: str,
                        target_types: Optional[List[str]] = None,
                        top_k: int = 20) -> Dict[str, Any]:
        """Search assets using file as query"""
        import os
        
        # For small files, encode as base64
        file_size = os.path.getsize(file_path)
        if file_size < 10 * 1024 * 1024:  # 10MB
            with open(file_path, 'rb') as f:
                file_content = base64.b64encode(f.read()).decode('utf-8')
            
            data = {
                "query": file_content,
                "queryType": query_type,
                "topK": top_k
            }
        else:
            # For large files, upload to temp location first
            temp_upload = self.get_temp_upload_url(
                os.path.basename(file_path),
                f"application/octet-stream"
            )
            
            # Upload to temp location
            with open(file_path, 'rb') as f:
                requests.put(temp_upload['uploadUrl'], data=f.read())
            
            data = {
                "queryS3Uri": temp_upload['s3Uri'],
                "queryType": query_type,
                "topK": top_k
            }
        
        if target_types:
            data["targetTypes"] = target_types
            
        response = requests.post(
            f"{self.base_url}/assets/search",
            headers=self.headers,
            json=data
        )
        return response.json()
    
    def get_temp_upload_url(self, file_name: str, file_type: str) -> Dict[str, Any]:
        """Get temporary upload URL for search queries"""
        data = {
            "fileName": file_name,
            "fileType": file_type
        }
        response = requests.post(
            f"{self.base_url}/assets/search/upload-temp",
            headers=self.headers,
            json=data
        )
        return response.json()


# Example usage
if __name__ == "__main__":
    # Initialize client with Cognito credentials
    client = NovaMMEClient("your_username", "your_password")
    
    # Health check
    print("Health check:", client.health_check())
    
    # List documents
    documents = client.list_assets("documents", limit=5)
    print(f"Found {len(documents['assets'])} documents")
    
    # Get categories
    categories = client.get_categories()
    print("Available categories:", categories)
    
    # Search with text
    search_results = client.search_text(
        "machine learning research",
        target_types=["documents"],
        top_k=10
    )
    print(f"Search found {len(search_results['results'])} results")
    
    # Upload a file
    # asset_id = client.upload_file_direct("./example.pdf", "research")
    # print(f"Uploaded file with ID: {asset_id}")
    
    # Search with image file
    # image_results = client.search_with_file(
    #     "./example.jpg",
    #     "image",
    #     target_types=["images", "documents"]
    # )
    # print(f"Image search found {len(image_results['results'])} results")
