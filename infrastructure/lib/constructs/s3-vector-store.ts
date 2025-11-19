import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as cr from 'aws-cdk-lib/custom-resources';

export interface S3VectorStoreProps {
  /**
   * Vector bucket name
   */
  vectorBucketName: string;

  /**
   * Vector index name
   */
  indexName: string;

  /**
   * Vector dimension (default: 3072 for Nova Embedding)
   */
  dimension?: number;

  /**
   * Distance metric (default: cosine)
   */
  distanceMetric?: 'cosine' | 'euclidean' | 'dot_product';

  /**
   * Removal policy (default: DESTROY)
   */
  removalPolicy?: cdk.RemovalPolicy;
}

/**
 * S3 Vector Store Construct
 *
 * Creates and manages an S3 Vector Bucket and index for embedding storage and retrieval.
 * Uses AWS S3 Vectors API via custom resources.
 */
export class S3VectorStore extends Construct {
  public readonly vectorBucketName: string;
  public readonly indexName: string;
  public readonly dimension: number;

  constructor(scope: Construct, id: string, props: S3VectorStoreProps) {
    super(scope, id);

    this.vectorBucketName = props.vectorBucketName;
    this.indexName = props.indexName;
    this.dimension = props.dimension || 3072;

    // Create S3 Vector Bucket using AwsCustomResource
    const createVectorBucket = new cr.AwsCustomResource(this, 'CreateVectorBucket', {
      onCreate: {
        service: 'S3Vectors',
        action: 'createVectorBucket',
        parameters: {
          vectorBucketName: this.vectorBucketName,
        },
        physicalResourceId: cr.PhysicalResourceId.of(`s3-vector-${this.vectorBucketName}-bucket`),
      },
      onDelete: {
        service: 'S3Vectors',
        action: 'deleteVectorBucket',
        parameters: {
          vectorBucketName: this.vectorBucketName,
        },
      },
      policy: cr.AwsCustomResourcePolicy.fromStatements([
        new iam.PolicyStatement({
          effect: iam.Effect.ALLOW,
          actions: ['s3vectors:*'],
          resources: ['*'],
        }),
      ]),
      removalPolicy: props.removalPolicy || cdk.RemovalPolicy.DESTROY,
    });

    // Create Vector Index using AwsCustomResource
    const createIndex = new cr.AwsCustomResource(this, 'CreateVectorIndex', {
      onCreate: {
        service: 'S3Vectors',
        action: 'createIndex',
        parameters: {
          vectorBucketName: this.vectorBucketName,
          indexName: this.indexName,
          dataType: 'float32',
          dimension: this.dimension,
          distanceMetric: props.distanceMetric || 'cosine',
        },
        physicalResourceId: cr.PhysicalResourceId.of(`s3-vector-${this.vectorBucketName}-index-${this.indexName}`),
      },
      onDelete: {
        service: 'S3Vectors',
        action: 'deleteIndex',
        parameters: {
          vectorBucketName: this.vectorBucketName,
          indexName: this.indexName,
        },
      },
      policy: cr.AwsCustomResourcePolicy.fromStatements([
        new iam.PolicyStatement({
          effect: iam.Effect.ALLOW,
          actions: ['s3vectors:*'],
          resources: ['*'],
        }),
      ]),
      removalPolicy: props.removalPolicy || cdk.RemovalPolicy.DESTROY,
    });

    // Ensure bucket is created before index
    createIndex.node.addDependency(createVectorBucket);

    // Output information
    new cdk.CfnOutput(scope, `${id}IndexName`, {
      value: this.indexName,
      description: 'S3 Vector Store Index Name',
    });

    new cdk.CfnOutput(scope, `${id}Dimension`, {
      value: this.dimension.toString(),
      description: 'Vector Dimension',
    });
  }

  /**
   * Grant permissions to a Lambda function to read/write vectors
   */
  public grantVectorAccess(grantee: iam.IGrantable): void {
    iam.Grant.addToPrincipal({
      grantee,
      actions: [
        's3vectors:PutVectors',
        's3vectors:GetVectors',
        's3vectors:QueryVectors',
        's3vectors:DeleteVectors',
        's3vectors:DescribeVectorIndex',
      ],
      resourceArns: ['*'],
    });
  }
}
