# Nova MME - Deployment Guide

Complete guide for deploying the Nova Multimodal Embedding Playground application.

## Prerequisites

### Required Tools
- **Node.js** 20+ and npm
- **Python** 3.11+
- **AWS CLI** configured with credentials
- **AWS CDK** v2 installed globally: `npm install -g aws-cdk`
- **Git**

### AWS Account Requirements
- Active AWS account
- Appropriate IAM permissions for:
  - CloudFormation
  - S3
  - DynamoDB
  - Lambda
  - API Gateway
  - Cognito
  - CloudFront
  - Bedrock (Nova Embedding model access)
- Bedrock model access enabled for `amazon.nova-embedding-v1:0`

### Recommended AWS Region
- **us-east-1** (US East - N. Virginia) - Best Bedrock model availability
- Alternatively: us-west-2, eu-west-1 (check Bedrock model availability)

## Project Structure

```
nova-mme/
├── app/                    # Frontend (React + Vite)
├── infrastructure/         # CDK Infrastructure
├── lambda/                 # Lambda functions
│   ├── layers/shared/     # Shared utilities
│   ├── upload/            # Upload handler
│   ├── list/              # List handler
│   ├── search/            # Search handler
│   ├── categories/        # Categories handler
│   └── health/            # Health check handler
└── docs/                  # Documentation
```

## Deployment Steps

### Step 1: Clone and Setup

```bash
# Clone the repository
git clone <repository-url>
cd nova-mme

# Install frontend dependencies
cd app
npm install
cd ..

# Install infrastructure dependencies
cd infrastructure
npm install
cd ..
```

### Step 2: Configure AWS CLI

```bash
# Configure AWS credentials
aws configure

# Verify credentials
aws sts get-caller-identity

# Set your preferred region (optional)
export AWS_REGION=us-east-1
```

### Step 3: Bootstrap CDK (First Time Only)

```bash
cd infrastructure

# Bootstrap CDK in your account and region
npx cdk bootstrap

# Expected output:
# ✅ Environment aws://ACCOUNT-ID/REGION bootstrapped
```

### Step 4: Build Frontend

```bash
cd ../app

# Build production frontend
npm run build

# Verify dist/ directory was created
ls -la dist/

# Expected output: dist/ folder with index.html and assets/
```

### Step 5: Deploy Backend Stack

```bash
cd ../infrastructure

# Review what will be deployed
npx cdk diff BackendStack

# Deploy backend infrastructure
npx cdk deploy BackendStack

# Approve IAM role creation when prompted (type 'y')
```

**Deployment will create:**
- Cognito User Pool and Client
- DynamoDB table with GSIs
- S3 buckets (assets and vectors)
- 5 Lambda functions
- HTTP API Gateway with JWT auth
- IAM roles and policies

**Expected time:** 5-10 minutes

**Save the outputs:**
```
BackendStack.APIUrlOutput = https://xxxxx.execute-api.us-east-1.amazonaws.com
BackendStack.UserPoolIdOutput = us-east-1_xxxxxxxxx
BackendStack.UserPoolClientIdOutput = xxxxxxxxxxxxxxxxxx
```

### Step 6: Deploy Frontend Stack

```bash
# Deploy frontend (CloudFront + S3)
npx cdk deploy FrontendStack

# This will:
# - Create S3 bucket for static hosting
# - Create CloudFront distribution
# - Upload frontend files
# - Generate env-config.json with backend URLs
# - Invalidate CloudFront cache
```

**Expected time:** 10-15 minutes (CloudFront deployment is slow)

**Save the CloudFront URL:**
```
FrontendStack.WebsiteURL = https://xxxxx.cloudfront.net
```

### Step 7: Verify Deployment

```bash
# Test health endpoint (no auth required)
curl https://YOUR-API-URL/health

# Expected response:
# {"success":true,"data":{"status":"healthy","timestamp":"...","services":{...}}}

# Access frontend
open https://YOUR-CLOUDFRONT-URL
```

## Post-Deployment Configuration

### Create Test User

```bash
# Create a test user in Cognito
aws cognito-idp admin-create-user \
  --user-pool-id YOUR-USER-POOL-ID \
  --username testuser@example.com \
  --user-attributes Name=email,Value=testuser@example.com Name=email_verified,Value=true \
  --temporary-password TempPassword123! \
  --message-action SUPPRESS

# Set permanent password
aws cognito-idp admin-set-user-password \
  --user-pool-id YOUR-USER-POOL-ID \
  --username testuser@example.com \
  --password YourPassword123! \
  --permanent
```

### Test API Endpoints

```bash
# Get JWT token
aws cognito-idp initiate-auth \
  --client-id YOUR-CLIENT-ID \
  --auth-flow USER_PASSWORD_AUTH \
  --auth-parameters USERNAME=testuser@example.com,PASSWORD=YourPassword123!

# Use the returned IdToken for authenticated requests
export TOKEN="<IdToken from above>"

# Test list endpoint
curl -H "Authorization: Bearer $TOKEN" \
  "https://YOUR-API-URL/assets?assetType=image"

# Test categories endpoint
curl -H "Authorization: Bearer $TOKEN" \
  "https://YOUR-API-URL/categories"
```

## Development Mode

### Local Frontend Development

```bash
cd app

# Create .env file
cat > .env << EOF
VITE_API_URL=https://YOUR-API-URL
VITE_USER_POOL_ID=YOUR-USER-POOL-ID
VITE_USER_POOL_CLIENT_ID=YOUR-CLIENT-ID
VITE_REGION=us-east-1
EOF

# Start dev server
npm run dev

# Access at http://localhost:5173
```

### Update Frontend

```bash
# Make changes to app/src/**

# Rebuild
cd app
npm run build

# Redeploy only frontend
cd ../infrastructure
npx cdk deploy FrontendStack
```

### Update Backend

```bash
# Make changes to lambda/**

# Redeploy backend
cd infrastructure
npx cdk deploy BackendStack
```

## Monitoring and Debugging

### CloudWatch Logs

```bash
# View Lambda logs
aws logs tail /aws/lambda/NovaMmeBackend-UploadFunction --follow
aws logs tail /aws/lambda/NovaMmeBackend-SearchFunction --follow
aws logs tail /aws/lambda/NovaMmeBackend-ListFunction --follow

# View API Gateway logs (if enabled)
aws logs tail /aws/apigateway/NovaMME-API --follow
```

### Check Resource Status

```bash
# List all stacks
npx cdk list

# Check stack status
aws cloudformation describe-stacks \
  --stack-name BackendStack

# List Lambda functions
aws lambda list-functions \
  --query 'Functions[?starts_with(FunctionName, `NovaMmeBackend`)].FunctionName'

# Check DynamoDB table
aws dynamodb describe-table \
  --table-name NovaMME-AssetMetadata
```

### Common Issues

**Issue: Bedrock model access denied**
```bash
# Request model access in AWS Console
# Bedrock > Model access > Manage model access
# Enable: Amazon Nova Embedding
```

**Issue: CloudFront not showing updates**
```bash
# Create cache invalidation
aws cloudfront create-invalidation \
  --distribution-id YOUR-DISTRIBUTION-ID \
  --paths "/*"
```

**Issue: Lambda timeout**
```bash
# Check CloudWatch logs for specific errors
# Increase timeout in infrastructure/lib/backend-stack.ts if needed
```

## Cost Optimization

### Development
- Use `cdk destroy` to tear down resources when not in use
- DynamoDB uses on-demand billing (pay per request)
- Lambda free tier: 1M requests/month

### Production
- Monitor CloudWatch metrics
- Set up billing alerts
- Consider CloudFront caching for frequently accessed assets
- Use S3 lifecycle policies for old assets

## Cleanup

### Remove All Resources

```bash
cd infrastructure

# Destroy frontend (S3 + CloudFront)
npx cdk destroy FrontendStack

# Destroy backend
npx cdk destroy BackendStack

# Verify all resources deleted
aws cloudformation list-stacks \
  --stack-status-filter DELETE_COMPLETE
```

**Note:** S3 buckets with `autoDeleteObjects: true` will automatically empty before deletion.

## Troubleshooting

### CDK Bootstrap Issues
```bash
# Re-bootstrap if needed
npx cdk bootstrap --force
```

### Python Dependencies
```bash
# If Lambda layer fails, verify dependencies
cd lambda/layers/shared
pip install -r requirements.txt -t python/
```

### Frontend Build Issues
```bash
# Clear cache and rebuild
cd app
rm -rf node_modules dist
npm install
npm run build
```

## Security Checklist

- [ ] Change default Cognito password policy if needed
- [ ] Restrict CORS origins to your CloudFront domain
- [ ] Enable CloudWatch log retention policies
- [ ] Set up AWS Budgets and billing alerts
- [ ] Review IAM roles for least privilege
- [ ] Enable S3 versioning for production (if needed)
- [ ] Configure CloudFront WAF rules (if needed)

## Next Steps

1. **Upload Test Assets**: Use the frontend to upload sample files
2. **Test Search**: Try text and image-based searches
3. **Monitor Usage**: Check CloudWatch metrics
4. **Customize**: Modify UI components in `app/src/components/`
5. **Extend**: Add new features following the existing patterns

## Support

For issues or questions:
- Check CloudWatch logs
- Review [docs/design.md](docs/design.md) for architecture details
- Review [docs/tasks.md](docs/tasks.md) for implementation details
- Check AWS service quotas if hitting limits

## Resources

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [Amazon Bedrock Nova](https://aws.amazon.com/bedrock/nova/)
- [React Documentation](https://react.dev/)
- [Vite Documentation](https://vitejs.dev/)
