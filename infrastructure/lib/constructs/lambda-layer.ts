import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as path from 'path';

export interface SharedLambdaLayerProps {
  /**
   * Path to the layer code directory
   */
  layerPath: string;

  /**
   * Layer description
   */
  description?: string;
}

/**
 * Shared Lambda Layer Construct
 *
 * Creates a Lambda layer with shared utilities and dependencies
 */
export class SharedLambdaLayer extends Construct {
  public readonly layer: lambda.LayerVersion;

  constructor(scope: Construct, id: string, props: SharedLambdaLayerProps) {
    super(scope, id);

    // Create Lambda layer with Docker bundling for compiled dependencies
    this.layer = new lambda.LayerVersion(this, 'Layer', {
      code: lambda.Code.fromAsset(props.layerPath, {
        bundling: {
          image: lambda.Runtime.PYTHON_3_12.bundlingImage,
          user: 'root',
          command: [
            'bash', '-c',
            [
              // Simple bundling for non-Docker Lambda functions
              // Note: Upload Lambda uses Docker container with its own dependencies
              'echo "Starting bundling process..."',
              'cd /asset-input',
              // Install only boto3 (main AWS SDK dependency)
              'pip install --no-cache-dir "boto3>=1.35.0" -t /asset-output/python',
              // Copy custom Python modules
              'cp -r python/* /asset-output/python/',
              // Verify output
              'echo "Bundling complete"',
            ].join(' && '),
          ],
          environment: {
            // Ensure the bundler uses the correct architecture
            CARGO_BUILD_TARGET: 'aarch64-unknown-linux-gnu',
          },
        },
      }),
      compatibleRuntimes: [
        lambda.Runtime.PYTHON_3_11,
        lambda.Runtime.PYTHON_3_12,
      ],
      description: props.description || 'Shared utilities and dependencies',
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    // Output layer ARN
    new cdk.CfnOutput(this, 'LayerArn', {
      value: this.layer.layerVersionArn,
      description: 'Lambda Layer ARN',
    });
  }
}
