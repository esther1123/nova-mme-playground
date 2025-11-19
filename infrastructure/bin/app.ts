#!/usr/bin/env node
import 'source-map-support/register';
import * as cdk from 'aws-cdk-lib';
import { BackendStack } from '../lib/backend-stack';
import { FrontendStack } from '../lib/frontend-stack';

const app = new cdk.App();

const env = {
  account: process.env.CDK_DEFAULT_ACCOUNT,
  region: process.env.CDK_DEFAULT_REGION || 'us-east-1',
};

// Deploy backend stack
const backendStack = new BackendStack(app, 'NovaMmeBackend', { env });

// Deploy frontend stack (depends on backend outputs)
const frontendStack = new FrontendStack(app, 'NovaMmeFrontend', {
  env,
  apiUrl: backendStack.apiUrl,
  userPoolId: backendStack.userPoolId,
  userPoolClientId: backendStack.userPoolClientId,
});

// Set dependency
frontendStack.addDependency(backendStack);

app.synth();
