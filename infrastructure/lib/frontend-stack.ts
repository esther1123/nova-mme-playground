import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront';
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins';
import * as s3deploy from 'aws-cdk-lib/aws-s3-deployment';

export interface FrontendStackProps extends cdk.StackProps {
  apiUrl: string;
  userPoolId: string;
  userPoolClientId: string;
}

export class FrontendStack extends cdk.Stack {
  public readonly distributionUrl: string;

  constructor(scope: Construct, id: string, props: FrontendStackProps) {
    super(scope, id, props);

    // ========== S3 Bucket for static website ==========
    const websiteBucket = new s3.Bucket(this, 'WebsiteBucket', {
      bucketName: `nova-mme-frontend-${this.account}-${this.region}`,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For demo purposes
      autoDeleteObjects: true, // For demo purposes
    });

    // ========== CloudFront Origin Access Identity ==========
    const originAccessIdentity = new cloudfront.OriginAccessIdentity(
      this,
      'OAI',
      {
        comment: 'OAI for Nova MME Frontend',
      }
    );
    websiteBucket.grantRead(originAccessIdentity);

    // ========== CloudFront Distribution ==========
    const distribution = new cloudfront.Distribution(this, 'Distribution', {
      defaultBehavior: {
        origin: new origins.S3Origin(websiteBucket, {
          originAccessIdentity,
        }),
        viewerProtocolPolicy:
          cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        cachePolicy: cloudfront.CachePolicy.CACHING_OPTIMIZED,
        allowedMethods: cloudfront.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
      },
      defaultRootObject: 'index.html',
      // Handle SPA client-side routing
      errorResponses: [
        {
          httpStatus: 403,
          responsePagePath: '/index.html',
          responseHttpStatus: 200,
          ttl: cdk.Duration.minutes(5),
        },
        {
          httpStatus: 404,
          responsePagePath: '/index.html',
          responseHttpStatus: 200,
          ttl: cdk.Duration.minutes(5),
        },
      ],
    });

    // ========== Generate Frontend Environment Config ==========
    const envConfig = {
      VITE_API_URL: props.apiUrl,
      VITE_USER_POOL_ID: props.userPoolId,
      VITE_USER_POOL_CLIENT_ID: props.userPoolClientId,
      VITE_REGION: this.region,
    };

    // ========== Deploy Frontend Static Files ==========
    // Note: This assumes the frontend has been built (npm run build in app/)
    // and the dist/ directory exists
    new s3deploy.BucketDeployment(this, 'DeployWebsite', {
      sources: [
        s3deploy.Source.asset('../app/dist'), // Vite build output
        s3deploy.Source.jsonData('env-config.json', envConfig), // Environment config
      ],
      destinationBucket: websiteBucket,
      distribution,
      distributionPaths: ['/*'], // Invalidate all CloudFront cache
    });

    this.distributionUrl = `https://${distribution.distributionDomainName}`;

    // ========== CloudFormation Outputs ==========
    new cdk.CfnOutput(this, 'WebsiteURL', {
      value: this.distributionUrl,
      description: 'CloudFront Distribution URL',
      exportName: 'NovaMmeFrontendUrl',
    });

    new cdk.CfnOutput(this, 'DistributionId', {
      value: distribution.distributionId,
      description: 'CloudFront Distribution ID',
    });

    new cdk.CfnOutput(this, 'BucketName', {
      value: websiteBucket.bucketName,
      description: 'S3 Bucket Name',
    });
  }
}
