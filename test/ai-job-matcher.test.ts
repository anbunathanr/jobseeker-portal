import * as cdk from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';
import * as AiJobMatcher from '../lib/ai-job-matcher-stack';

// Simple test to verify CDK stack can be created
test('CDK Stack Creation', () => {
  const app = new cdk.App();
  
  // This should not throw an error
  expect(() => {
    new AiJobMatcher.AiJobMatcherStack(app, 'TestStack');
  }).not.toThrow();
});

test('S3 Buckets Created', () => {
  const app = new cdk.App();
  const stack = new AiJobMatcher.AiJobMatcherStack(app, 'MyTestStack');
  
  // Use synth instead of Template.fromStack to avoid the authorizer issue
  const template = app.synth().getStackByName('MyTestStack').template;

  // Check for S3 buckets in the template
  const s3Buckets = Object.values(template.Resources || {}).filter(
    (resource: any) => resource.Type === 'AWS::S3::Bucket'
  );
  
  expect(s3Buckets.length).toBeGreaterThan(0);
});

test('DynamoDB Tables Created', () => {
  const app = new cdk.App();
  const stack = new AiJobMatcher.AiJobMatcherStack(app, 'MyTestStack2');
  
  const template = app.synth().getStackByName('MyTestStack2').template;

  // Check for DynamoDB tables in the template
  const dynamoTables = Object.values(template.Resources || {}).filter(
    (resource: any) => resource.Type === 'AWS::DynamoDB::Table'
  );
  
  expect(dynamoTables.length).toBeGreaterThan(0);
});

test('Cognito User Pool Created', () => {
  const app = new cdk.App();
  const stack = new AiJobMatcher.AiJobMatcherStack(app, 'MyTestStack3');
  
  const template = app.synth().getStackByName('MyTestStack3').template;

  // Check for Cognito User Pool in the template
  const userPools = Object.values(template.Resources || {}).filter(
    (resource: any) => resource.Type === 'AWS::Cognito::UserPool'
  );
  
  expect(userPools.length).toBeGreaterThan(0);
});