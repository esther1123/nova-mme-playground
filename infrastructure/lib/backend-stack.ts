import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigatewayv2 from 'aws-cdk-lib/aws-apigatewayv2';
import * as apigatewayv2Authorizers from 'aws-cdk-lib/aws-apigatewayv2-authorizers';
import * as apigatewayv2Integrations from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as s3n from 'aws-cdk-lib/aws-s3-notifications';
import * as path from 'path';
import { S3VectorStore } from './constructs/s3-vector-store';
import { SharedLambdaLayer } from './constructs/lambda-layer';

export class BackendStack extends cdk.Stack {
  public readonly apiUrl: string;
  public readonly userPoolId: string;
  public readonly userPoolClientId: string;

  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // ========== Cognito User Pool ==========
    const userPool = new cognito.UserPool(this, 'UserPool', {
      userPoolName: 'nova-mme-users',
      selfSignUpEnabled: true,
      signInAliases: {
        email: true,
      },
      autoVerify: {
        email: true,
      },
      passwordPolicy: {
        minLength: 8,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: false,
      },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For demo purposes
    });

    const userPoolClient = userPool.addClient('WebClient', {
      authFlows: {
        userPassword: true,
        userSrp: true,
      },
      oAuth: {
        flows: {
          authorizationCodeGrant: true,
        },
        scopes: [
          cognito.OAuthScope.EMAIL,
          cognito.OAuthScope.OPENID,
          cognito.OAuthScope.PROFILE,
        ],
      },
    });

    this.userPoolId = userPool.userPoolId;
    this.userPoolClientId = userPoolClient.userPoolClientId;

    // ========== DynamoDB Table ==========
    const metadataTable = new dynamodb.Table(this, 'AssetMetadataTable', {
      tableName: 'NovaMME-AssetMetadata',
      partitionKey: {
        name: 'assetId',
        type: dynamodb.AttributeType.STRING,
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For demo purposes
      stream: dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
    });

    // GSI 1: Query by asset type
    metadataTable.addGlobalSecondaryIndex({
      indexName: 'AssetTypeIndex',
      partitionKey: {
        name: 'assetType',
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: 'uploadTimestamp',
        type: dynamodb.AttributeType.NUMBER,
      },
    });

    // GSI 2: Query by category
    metadataTable.addGlobalSecondaryIndex({
      indexName: 'CategoryIndex',
      partitionKey: {
        name: 'category',
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: 'uploadTimestamp',
        type: dynamodb.AttributeType.NUMBER,
      },
    });

    // GSI 3: Query by user
    metadataTable.addGlobalSecondaryIndex({
      indexName: 'UserIdIndex',
      partitionKey: {
        name: 'userId',
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: 'uploadTimestamp',
        type: dynamodb.AttributeType.NUMBER,
      },
    });

    // GSI 4: Query video segments by parent video ID
    metadataTable.addGlobalSecondaryIndex({
      indexName: 'ParentAssetIdIndex',
      partitionKey: {
        name: 'parentAssetId',
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: 'uploadTimestamp',
        type: dynamodb.AttributeType.NUMBER,
      },
    });

    // ========== S3 Assets Bucket ==========
    const assetsBucket = new s3.Bucket(this, 'AssetsBucket', {
      bucketName: `nova-mme-assets-${this.account}-${this.region}`,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For demo purposes
      autoDeleteObjects: true, // For demo purposes
      cors: [
        {
          allowedOrigins: ['*'], // TODO: restrict to CloudFront domain
          allowedMethods: [
            s3.HttpMethods.GET,
            s3.HttpMethods.PUT,
            s3.HttpMethods.POST,
          ],
          allowedHeaders: ['*'],
          maxAge: 3000,
        },
      ],
    });

    // ========== S3 Vector Store ==========
    const vectorStore = new S3VectorStore(this, 'VectorStore', {
      vectorBucketName: `nova-mme-vectors-${this.account}-${this.region}`,
      indexName: 'nova-mme-vector-index',
      dimension: 3072,
      distanceMetric: 'cosine',
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For demo purposes
    });

    // ========== Lambda Layers ==========
    const sharedLayer = new SharedLambdaLayer(this, 'SharedLayer', {
      layerPath: path.join(__dirname, '../../lambda/layers/shared'),
      description: 'Shared utilities for Nova MME Lambda functions',
    });

    // Common Lambda environment variables
    const lambdaEnv = {
      ASSETS_BUCKET_NAME: assetsBucket.bucketName,
      VECTORS_BUCKET_NAME: vectorStore.vectorBucketName,
      VECTOR_INDEX_NAME: vectorStore.indexName,
      METADATA_TABLE_NAME: metadataTable.tableName,
    };

    // ========== Lambda Functions ==========

    // Upload Lambda (using Docker container for Pillow/poppler compatibility)
    const uploadLambda = new lambda.DockerImageFunction(this, 'UploadFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../../lambda'), {
        // Use platform to ensure arm64 compatibility
        platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
        file: 'upload/Dockerfile',
      }),
      environment: lambdaEnv,
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      architecture: lambda.Architecture.ARM_64,
    });

    // List Lambda
    const listLambda = new lambda.Function(this, 'ListFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '../../lambda/list')),
      layers: [sharedLayer.layer],
      environment: lambdaEnv,
      timeout: cdk.Duration.seconds(30),
      memorySize: 512,
    });

    // Search Lambda
    const searchLambda = new lambda.DockerImageFunction(this, 'SearchFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../../lambda'), {
        platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
        file: 'search/Dockerfile',
      }),
      environment: lambdaEnv,
      timeout: cdk.Duration.minutes(1),
      memorySize: 1024,
      architecture: lambda.Architecture.ARM_64,
    });

    // Categories Lambda
    const categoriesLambda = new lambda.Function(this, 'CategoriesFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '../../lambda/categories')),
      layers: [sharedLayer.layer],
      environment: lambdaEnv,
      timeout: cdk.Duration.seconds(15),
      memorySize: 256,
    });

    // Health Lambda
    const healthLambda = new lambda.Function(this, 'HealthFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '../../lambda/health')),
      layers: [sharedLayer.layer],
      environment: lambdaEnv,
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
    });

    // Presigned URL Lambda
    const presignedUrlLambda = new lambda.Function(this, 'PresignedUrlFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '../../lambda/presigned-url')),
      layers: [sharedLayer.layer],
      environment: {
        ...lambdaEnv,
        UPLOAD_EXPIRATION: '3600', // 1 hour
      },
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
    });

    // Search Upload Temp Lambda (for large search files)
    const searchUploadTempLambda = new lambda.Function(this, 'SearchUploadTempFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '../../lambda/search-upload-temp')),
      layers: [sharedLayer.layer],
      environment: {
        ...lambdaEnv,
        UPLOAD_EXPIRATION: '3600', // 1 hour
      },
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
    });

    // Video Segmentation Lambda (for long video processing)
    // FFmpeg is included in the Docker image
    const videoSegmentationLambda = new lambda.DockerImageFunction(this, 'VideoSegmentationFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../../lambda'), {
        platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
        file: 'video-segmentation/Dockerfile',
      }),
      environment: lambdaEnv,
      timeout: cdk.Duration.minutes(15),
      memorySize: 3072,
      architecture: lambda.Architecture.ARM_64,
    });

    // PDF Pagination Lambda (for PDF page splitting)
    // Poppler-utils is included in the Docker image for pdf2image
    const pdfPaginationLambda = new lambda.DockerImageFunction(this, 'PdfPaginationFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../../lambda'), {
        platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
        file: 'pdf-pagination/Dockerfile',
      }),
      environment: lambdaEnv,
      timeout: cdk.Duration.minutes(10),
      memorySize: 2048,
      architecture: lambda.Architecture.ARM_64,
    });

    // Process Upload Lambda (S3 event trigger for embedding generation)
    const processUploadLambda = new lambda.DockerImageFunction(this, 'ProcessUploadFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../../lambda'), {
        platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
        file: 'process-upload/Dockerfile',
      }),
      environment: {
        ...lambdaEnv,
        VIDEO_SEGMENTATION_FUNCTION_NAME: videoSegmentationLambda.functionName,
        PDF_PAGINATION_FUNCTION_NAME: pdfPaginationLambda.functionName,
      },
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      architecture: lambda.Architecture.ARM_64,
    });

    // ========== S3 Event Notifications ==========

    // Trigger processUploadLambda when files are uploaded to S3
    assetsBucket.addEventNotification(
      s3.EventType.OBJECT_CREATED,
      new s3n.LambdaDestination(processUploadLambda)
    );

    // ========== Grant Permissions ==========

    // S3 permissions
    assetsBucket.grantPut(uploadLambda);
    assetsBucket.grantRead(listLambda);
    assetsBucket.grantRead(searchLambda);
    assetsBucket.grantPut(presignedUrlLambda); // Grant put for presigned URL generation
    assetsBucket.grantPut(searchUploadTempLambda); // Grant put for temp search files
    assetsBucket.grantReadWrite(processUploadLambda);
    assetsBucket.grantReadWrite(videoSegmentationLambda);
    assetsBucket.grantReadWrite(pdfPaginationLambda);

    // DynamoDB permissions
    metadataTable.grantReadData(listLambda);
    metadataTable.grantReadData(searchLambda);
    metadataTable.grantReadData(categoriesLambda);
    metadataTable.grantReadWriteData(processUploadLambda);
    metadataTable.grantReadWriteData(videoSegmentationLambda);
    metadataTable.grantReadWriteData(pdfPaginationLambda);

    // Vector store permissions
    vectorStore.grantVectorAccess(searchLambda);
    vectorStore.grantVectorAccess(processUploadLambda);

    // Bedrock permissions
    // Note: Nova Embedding is only available in us-east-1, so we need to allow access to both regions
    const bedrockPolicy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'bedrock:InvokeModel',
        'bedrock:InvokeModelWithResponseStream',
      ],
      resources: [
        `arn:aws:bedrock:${this.region}::foundation-model/amazon.nova-*`,
        `arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-*`,
      ],
    });

    searchLambda.addToRolePolicy(bedrockPolicy);
    processUploadLambda.addToRolePolicy(bedrockPolicy);

    // Lambda invoke permissions
    // Process Upload Lambda needs to invoke Video Segmentation Lambda and PDF Pagination Lambda
    videoSegmentationLambda.grantInvoke(processUploadLambda);
    pdfPaginationLambda.grantInvoke(processUploadLambda);

    // ========== HTTP API Gateway ==========

    const httpApi = new apigatewayv2.HttpApi(this, 'HttpApi', {
      apiName: 'NovaMME-API',
      description: 'Nova Multimodal Embedding Playground API',
      corsPreflight: {
        allowOrigins: ['*'], // TODO: restrict to CloudFront domain
        allowMethods: [
          apigatewayv2.CorsHttpMethod.GET,
          apigatewayv2.CorsHttpMethod.POST,
          apigatewayv2.CorsHttpMethod.OPTIONS,
        ],
        allowHeaders: ['Content-Type', 'Authorization'],
        maxAge: cdk.Duration.minutes(10),
      },
    });

    // JWT Authorizer
    const authorizer = new apigatewayv2Authorizers.HttpJwtAuthorizer(
      'JwtAuthorizer',
      `https://cognito-idp.${this.region}.amazonaws.com/${userPool.userPoolId}`,
      {
        jwtAudience: [userPoolClient.userPoolClientId],
      }
    );

    // ========== API Routes ==========

    // GET /assets - List assets
    httpApi.addRoutes({
      path: '/assets',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'ListIntegration',
        listLambda
      ),
      authorizer,
    });

    // POST /assets/upload - Upload assets (legacy - small files only)
    httpApi.addRoutes({
      path: '/assets/upload',
      methods: [apigatewayv2.HttpMethod.POST],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'UploadIntegration',
        uploadLambda
      ),
      authorizer,
    });

    // POST /assets/presigned-url - Get presigned URL for direct S3 upload
    httpApi.addRoutes({
      path: '/assets/presigned-url',
      methods: [apigatewayv2.HttpMethod.POST],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'PresignedUrlIntegration',
        presignedUrlLambda
      ),
      authorizer,
    });

    // POST /assets/search - Search assets
    httpApi.addRoutes({
      path: '/assets/search',
      methods: [apigatewayv2.HttpMethod.POST],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'SearchIntegration',
        searchLambda
      ),
      authorizer,
    });

    // GET /categories - Get categories
    httpApi.addRoutes({
      path: '/categories',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'CategoriesIntegration',
        categoriesLambda
      ),
      authorizer,
    });

    // GET /health - Health check (no auth required)
    httpApi.addRoutes({
      path: '/health',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'HealthIntegration',
        healthLambda
      ),
    });

    // POST /assets/search/upload-temp - Get presigned URL for temp search file upload
    httpApi.addRoutes({
      path: '/assets/search/upload-temp',
      methods: [apigatewayv2.HttpMethod.POST],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        'SearchUploadTempIntegration',
        searchUploadTempLambda
      ),
      authorizer,
    });

    this.apiUrl = httpApi.apiEndpoint;

    // ========== CloudFormation Outputs ==========
    new cdk.CfnOutput(this, 'UserPoolIdOutput', {
      value: userPool.userPoolId,
      description: 'Cognito User Pool ID',
      exportName: 'NovaMMEUserPoolId',
    });

    new cdk.CfnOutput(this, 'UserPoolClientIdOutput', {
      value: userPoolClient.userPoolClientId,
      description: 'Cognito User Pool Client ID',
      exportName: 'NovaMMEUserPoolClientId',
    });

    new cdk.CfnOutput(this, 'AssetsBucketNameOutput', {
      value: assetsBucket.bucketName,
      description: 'S3 Assets Bucket Name',
      exportName: 'NovaMMEAssetsBucketName',
    });

    new cdk.CfnOutput(this, 'VectorsBucketNameOutput', {
      value: vectorStore.vectorBucketName,
      description: 'S3 Vectors Bucket Name',
      exportName: 'NovaMMEVectorsBucketName',
    });

    new cdk.CfnOutput(this, 'MetadataTableNameOutput', {
      value: metadataTable.tableName,
      description: 'DynamoDB Metadata Table Name',
      exportName: 'NovaMMEMetadataTableName',
    });

    new cdk.CfnOutput(this, 'APIUrlOutput', {
      value: this.apiUrl,
      description: 'HTTP API URL',
      exportName: 'NovaMMEAPIUrl',
    });
  }
}
