#!/usr/bin/env node
import 'source-map-support/register';
import * as cdk from 'aws-cdk-lib';
import { AiJobMatcherStack } from '../lib/ai-job-matcher-stack';

const app = new cdk.App();
new AiJobMatcherStack(app, 'AiJobMatcherStack', {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION,
  },
});