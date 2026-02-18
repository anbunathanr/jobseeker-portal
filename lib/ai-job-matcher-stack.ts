import * as cdk from 'aws-cdk-lib';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as apigateway from 'aws-cdk-lib/aws-apigateway';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as iam from 'aws-cdk-lib/aws-iam';
import { Construct } from 'constructs';

export class AiJobMatcherStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // S3 Buckets for file storage
    const resumesBucket = new s3.Bucket(this, 'ResumesBucket', {
      bucketName: `ai-job-matcher-resumes-${this.account}-${this.region}`,
      versioned: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    const reportsBucket = new s3.Bucket(this, 'ReportsBucket', {
      bucketName: `ai-job-matcher-reports-${this.account}-${this.region}`,
      versioned: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    // DynamoDB Tables
    const jobsTable = new dynamodb.Table(this, 'JobsTable', {
      tableName: 'ai-job-matcher-jobs',
      partitionKey: { name: 'jobId', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'timestamp', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    const usersTable = new dynamodb.Table(this, 'UsersTable', {
      tableName: 'ai-job-matcher-users',
      partitionKey: { name: 'userId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    const matchesTable = new dynamodb.Table(this, 'MatchesTable', {
      tableName: 'ai-job-matcher-matches',
      partitionKey: { name: 'userId', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'jobId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    // Cognito User Pool
    const userPool = new cognito.UserPool(this, 'UserPool', {
      userPoolName: 'ai-job-matcher-users',
      selfSignUpEnabled: true,
      signInAliases: {
        email: true,
      },
      autoVerify: {
        email: true,
      },
      standardAttributes: {
        email: {
          required: true,
          mutable: true,
        },
        givenName: {
          required: true,
          mutable: true,
        },
        familyName: {
          required: true,
          mutable: true,
        },
      },
      passwordPolicy: {
        minLength: 8,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: true,
      },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // For development
    });

    const userPoolClient = new cognito.UserPoolClient(this, 'UserPoolClient', {
      userPool,
      userPoolClientName: 'ai-job-matcher-client',
      generateSecret: false,
      authFlows: {
        adminUserPassword: true,
        userPassword: true,
        userSrp: true,
      },
    });

    const identityPool = new cognito.CfnIdentityPool(this, 'IdentityPool', {
      identityPoolName: 'ai-job-matcher-identity',
      allowUnauthenticatedIdentities: false,
      cognitoIdentityProviders: [
        {
          clientId: userPoolClient.userPoolClientId,
          providerName: userPool.userPoolProviderName,
        },
      ],
    });

    // IAM Role for Lambda functions
    const lambdaExecutionRole = new iam.Role(this, 'LambdaExecutionRole', {
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
      inlinePolicies: {
        DynamoDBAccess: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: [
                'dynamodb:GetItem',
                'dynamodb:PutItem',
                'dynamodb:UpdateItem',
                'dynamodb:DeleteItem',
                'dynamodb:Query',
                'dynamodb:Scan',
              ],
              resources: [
                jobsTable.tableArn,
                usersTable.tableArn,
                matchesTable.tableArn,
              ],
            }),
          ],
        }),
        S3Access: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: [
                's3:GetObject',
                's3:PutObject',
                's3:DeleteObject',
              ],
              resources: [
                `${resumesBucket.bucketArn}/*`,
                `${reportsBucket.bucketArn}/*`,
              ],
            }),
          ],
        }),
        BedrockAccess: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: [
                'bedrock:InvokeModel',
                'bedrock:InvokeModelWithResponseStream',
              ],
              resources: ['*'],
            }),
          ],
        }),
        TextractAccess: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: [
                'textract:DetectDocumentText',
                'textract:AnalyzeDocument',
              ],
              resources: ['*'],
            }),
          ],
        }),
        ComprehendAccess: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: [
                'comprehend:DetectEntities',
                'comprehend:DetectKeyPhrases',
                'comprehend:DetectSentiment',
              ],
              resources: ['*'],
            }),
          ],
        }),
      },
    });

    // Lambda Functions
    const jobScraperLambda = new lambda.Function(this, 'JobScraperLambda', {
      functionName: 'ai-job-matcher-job-scraper',
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'lambda_function.lambda_handler',
      code: lambda.Code.fromAsset('lambda-functions/job-scraper'),
      timeout: cdk.Duration.minutes(15),
      memorySize: 1024,
      role: lambdaExecutionRole,
      environment: {
        JOBS_TABLE_NAME: jobsTable.tableName,
        RESUMES_BUCKET_NAME: resumesBucket.bucketName,
      },
    });

    const resumeAnalyzerLambda = new lambda.Function(this, 'ResumeAnalyzerLambda', {
      functionName: 'ai-job-matcher-resume-analyzer',
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'lambda_function.lambda_handler',
      code: lambda.Code.fromAsset('lambda-functions/resume-analyzer'),
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      role: lambdaExecutionRole,
      environment: {
        USERS_TABLE_NAME: usersTable.tableName,
        RESUMES_BUCKET_NAME: resumesBucket.bucketName,
      },
    });

    const aiMatcherLambda = new lambda.Function(this, 'AiMatcherLambda', {
      functionName: 'ai-job-matcher-ai-matcher',
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'lambda_function.lambda_handler',
      code: lambda.Code.fromAsset('lambda-functions/ai-matcher'),
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      role: lambdaExecutionRole,
      environment: {
        JOBS_TABLE_NAME: jobsTable.tableName,
        USERS_TABLE_NAME: usersTable.tableName,
        MATCHES_TABLE_NAME: matchesTable.tableName,
      },
    });

    const interviewSimulatorLambda = new lambda.Function(this, 'InterviewSimulatorLambda', {
      functionName: 'ai-job-matcher-interview-simulator',
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'lambda_function.lambda_handler',
      code: lambda.Code.fromAsset('lambda-functions/interview-simulator'),
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      role: lambdaExecutionRole,
      environment: {
        USERS_TABLE_NAME: usersTable.tableName,
        JOBS_TABLE_NAME: jobsTable.tableName,
      },
    });

    const reportGeneratorLambda = new lambda.Function(this, 'ReportGeneratorLambda', {
      functionName: 'ai-job-matcher-report-generator',
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: 'lambda_function.lambda_handler',
      code: lambda.Code.fromAsset('lambda-functions/report-generator'),
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      role: lambdaExecutionRole,
      environment: {
        MATCHES_TABLE_NAME: matchesTable.tableName,
        REPORTS_BUCKET_NAME: reportsBucket.bucketName,
      },
    });

    // API Gateway
    const api = new apigateway.RestApi(this, 'AiJobMatcherApi', {
      restApiName: 'AI Job Matcher API',
      description: 'API for AI Job Matcher application',
      defaultCorsPreflightOptions: {
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: apigateway.Cors.ALL_METHODS,
        allowHeaders: ['Content-Type', 'X-Amz-Date', 'Authorization', 'X-Api-Key'],
      },
    });

    // Cognito Authorizer
    const authorizer = new apigateway.CognitoUserPoolsAuthorizer(this, 'ApiAuthorizer', {
      cognitoUserPools: [userPool],
    });

    // API Resources and Methods
    const jobsResource = api.root.addResource('jobs');
    jobsResource.addMethod('GET', new apigateway.LambdaIntegration(jobScraperLambda), {
      authorizer,
    });
    jobsResource.addMethod('POST', new apigateway.LambdaIntegration(jobScraperLambda), {
      authorizer,
    });

    const resumesResource = api.root.addResource('resumes');
    resumesResource.addMethod('POST', new apigateway.LambdaIntegration(resumeAnalyzerLambda), {
      authorizer,
    });

    const matchesResource = api.root.addResource('matches');
    matchesResource.addMethod('GET', new apigateway.LambdaIntegration(aiMatcherLambda), {
      authorizer,
    });
    matchesResource.addMethod('POST', new apigateway.LambdaIntegration(aiMatcherLambda), {
      authorizer,
    });

    const interviewResource = api.root.addResource('interview');
    interviewResource.addMethod('POST', new apigateway.LambdaIntegration(interviewSimulatorLambda), {
      authorizer,
    });

    const reportsResource = api.root.addResource('reports');
    reportsResource.addMethod('GET', new apigateway.LambdaIntegration(reportGeneratorLambda), {
      authorizer,
    });
    reportsResource.addMethod('POST', new apigateway.LambdaIntegration(reportGeneratorLambda), {
      authorizer,
    });

    // CloudFormation Outputs
    new cdk.CfnOutput(this, 'UserPoolId', {
      value: userPool.userPoolId,
      description: 'Cognito User Pool ID',
    });

    new cdk.CfnOutput(this, 'UserPoolClientId', {
      value: userPoolClient.userPoolClientId,
      description: 'Cognito User Pool Client ID',
    });

    new cdk.CfnOutput(this, 'IdentityPoolId', {
      value: identityPool.ref,
      description: 'Cognito Identity Pool ID',
    });

    new cdk.CfnOutput(this, 'RestApiUrl', {
      value: api.url,
      description: 'REST API Gateway URL',
    });

    new cdk.CfnOutput(this, 'ResumesBucketName', {
      value: resumesBucket.bucketName,
      description: 'S3 Bucket for resumes',
    });

    new cdk.CfnOutput(this, 'ReportsBucketName', {
      value: reportsBucket.bucketName,
      description: 'S3 Bucket for reports',
    });
  }
}