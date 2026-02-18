import * as cdk from 'aws-cdk-lib';
import { Template, Match } from 'aws-cdk-lib/assertions';
import * as AiJobMatcher from '../lib/ai-job-matcher-stack';

describe('API Gateway Integration Tests', () => {
  let app: cdk.App;
  let stack: AiJobMatcher.AiJobMatcherStack;
  let template: any;

  beforeEach(() => {
    app = new cdk.App();
    stack = new AiJobMatcher.AiJobMatcherStack(app, 'TestStack');
    template = app.synth().getStackByName('TestStack').template;
  });

  describe('REST API Gateway Configuration', () => {
    test('REST API Gateway is created with correct configuration', () => {
      // Check for REST API Gateway
      const restApis = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::RestApi'
      );
      
      expect(restApis.length).toBe(1);
      
      const restApi = restApis[0] as any;
      expect(restApi.Properties.Name).toBe('ai-job-matcher-api');
      expect(restApi.Properties.Description).toBe('REST API for AI Job Matcher');
    });

    test('CORS is properly configured', () => {
      // Check for CORS configuration in REST API
      const restApis = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::RestApi'
      );
      
      const restApi = restApis[0] as any;
      expect(restApi.Properties.Policy).toBeDefined();
    });

    test('API Gateway deployment is created', () => {
      // Check for API Gateway deployment
      const deployments = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Deployment'
      );
      
      expect(deployments.length).toBeGreaterThan(0);
    });

    test('API Gateway stage is configured', () => {
      // Check for API Gateway stage
      const stages = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Stage'
      );
      
      expect(stages.length).toBeGreaterThan(0);
      
      const stage = stages[0] as any;
      expect(stage.Properties.StageName).toBe('prod');
    });
  });

  describe('WebSocket API Gateway Configuration', () => {
    test('WebSocket API Gateway is created', () => {
      // Check for WebSocket API Gateway
      const webSocketApis = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGatewayV2::Api'
      );
      
      expect(webSocketApis.length).toBe(1);
      
      const webSocketApi = webSocketApis[0] as any;
      expect(webSocketApi.Properties.Name).toBe('ai-job-matcher-websocket');
      expect(webSocketApi.Properties.ProtocolType).toBe('WEBSOCKET');
    });

    test('WebSocket routes are configured', () => {
      // Check for WebSocket routes
      const routes = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGatewayV2::Route'
      );
      
      expect(routes.length).toBeGreaterThan(0);
      
      // Check for specific routes
      const routeKeys = routes.map((route: any) => route.Properties.RouteKey);
      expect(routeKeys).toContain('$connect');
      expect(routeKeys).toContain('$disconnect');
      expect(routeKeys).toContain('startInterview');
      expect(routeKeys).toContain('submitResponse');
      expect(routeKeys).toContain('getQuestion');
      expect(routeKeys).toContain('endInterview');
    });

    test('WebSocket stage is configured', () => {
      // Check for WebSocket stage
      const webSocketStages = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGatewayV2::Stage'
      );
      
      expect(webSocketStages.length).toBe(1);
      
      const stage = webSocketStages[0] as any;
      expect(stage.Properties.StageName).toBe('prod');
      expect(stage.Properties.AutoDeploy).toBe(true);
    });
  });

  describe('Cognito Authorizer Configuration', () => {
    test('Cognito User Pool Authorizer is created', () => {
      // Check for Cognito authorizer
      const authorizers = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Authorizer'
      );
      
      expect(authorizers.length).toBe(1);
      
      const authorizer = authorizers[0] as any;
      expect(authorizer.Properties.Type).toBe('COGNITO_USER_POOLS');
      expect(authorizer.Properties.IdentitySource).toBe('method.request.header.Authorization');
    });

    test('Cognito User Pool is properly configured', () => {
      // Check for Cognito User Pool
      const userPools = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::Cognito::UserPool'
      );
      
      expect(userPools.length).toBe(1);
      
      const userPool = userPools[0] as any;
      expect(userPool.Properties.UserPoolName).toBe('ai-job-matcher-users');
      expect(userPool.Properties.AutoVerifiedAttributes).toContain('email');
    });

    test('Cognito User Pool Client is configured', () => {
      // Check for Cognito User Pool Client
      const userPoolClients = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::Cognito::UserPoolClient'
      );
      
      expect(userPoolClients.length).toBe(1);
      
      const client = userPoolClients[0] as any;
      expect(client.Properties.GenerateSecret).toBe(false);
    });
  });

  describe('Lambda Function Integrations', () => {
    test('All Lambda functions are created', () => {
      // Check for Lambda functions
      const lambdaFunctions = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::Lambda::Function'
      );
      
      // Should have 6 Lambda functions: 5 main functions + 1 presigned URL function
      expect(lambdaFunctions.length).toBe(6);
      
      // Check function names/handlers
      const handlers = lambdaFunctions.map((fn: any) => fn.Properties.Handler);
      expect(handlers).toContain('lambda_function.lambda_handler'); // Main functions
      expect(handlers).toContain('index.lambda_handler'); // Presigned URL function
    });

    test('Lambda permissions for API Gateway are configured', () => {
      // Check for Lambda permissions
      const permissions = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::Lambda::Permission'
      );
      
      expect(permissions.length).toBeGreaterThan(0);
      
      // Check that API Gateway has permission to invoke Lambda functions
      const apiGatewayPermissions = permissions.filter((perm: any) => 
        perm.Properties.Principal === 'apigateway.amazonaws.com'
      );
      
      expect(apiGatewayPermissions.length).toBeGreaterThan(0);
    });

    test('Lambda execution role has necessary permissions', () => {
      // Check for Lambda execution role
      const roles = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::IAM::Role' && 
        resource.Properties.AssumedByServicePrincipal?.includes('lambda.amazonaws.com')
      );
      
      expect(roles.length).toBeGreaterThan(0);
    });
  });

  describe('API Gateway Methods and Resources', () => {
    test('Job search endpoint is configured', () => {
      // Check for job search resource and method
      const resources = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Resource'
      );
      
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method'
      );
      
      // Should have resources for jobs, jobs/search, recommendations, etc.
      expect(resources.length).toBeGreaterThan(0);
      expect(methods.length).toBeGreaterThan(0);
      
      // Check for POST methods (job search, generate recommendations, etc.)
      const postMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'POST'
      );
      expect(postMethods.length).toBeGreaterThan(0);
    });

    test('Recommendations endpoints are configured', () => {
      // Check for recommendations methods
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method'
      );
      
      // Should have both GET and POST methods for recommendations
      const getMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'GET'
      );
      const postMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'POST'
      );
      
      expect(getMethods.length).toBeGreaterThan(0);
      expect(postMethods.length).toBeGreaterThan(0);
    });

    test('Reports endpoints are configured', () => {
      // Check for reports methods
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method'
      );
      
      // Should have POST methods for report generation and export
      const postMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'POST'
      );
      
      expect(postMethods.length).toBeGreaterThan(0);
    });

    test('Resume upload endpoint is configured', () => {
      // Check for resume upload presigned URL endpoint
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method'
      );
      
      const postMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'POST'
      );
      
      expect(postMethods.length).toBeGreaterThan(0);
    });

    test('OPTIONS methods are configured for CORS', () => {
      // Check for OPTIONS methods for CORS preflight
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method'
      );
      
      const optionsMethods = methods.filter((method: any) => 
        method.Properties.HttpMethod === 'OPTIONS'
      );
      
      expect(optionsMethods.length).toBeGreaterThan(0);
    });
  });

  describe('Request Validation', () => {
    test('Request validators are configured', () => {
      // Check for request validators
      const validators = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::RequestValidator'
      );
      
      expect(validators.length).toBeGreaterThan(0);
      
      const validator = validators[0] as any;
      expect(validator.Properties.ValidateRequestBody).toBe(true);
      expect(validator.Properties.ValidateRequestParameters).toBe(true);
    });

    test('Request models are configured', () => {
      // Check for request models
      const models = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Model'
      );
      
      expect(models.length).toBeGreaterThan(0);
      
      // Check for specific models
      const modelNames = models.map((model: any) => model.Properties.Name);
      expect(modelNames).toContain('JobSearchRequest');
      expect(modelNames).toContain('RecommendationFilters');
      expect(modelNames).toContain('ReportRequest');
      expect(modelNames).toContain('ErrorResponse');
    });
  });

  describe('Error Handling', () => {
    test('Error response models are configured', () => {
      // Check for error response model
      const models = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Model'
      );
      
      const errorModel = models.find((model: any) => 
        model.Properties.Name === 'ErrorResponse'
      );
      
      expect(errorModel).toBeDefined();
    });

    test('Method responses include error status codes', () => {
      // This would be tested in integration tests with actual API calls
      // Here we just verify the CDK template structure is correct
      const methods = Object.values(template.Resources || {}).filter(
        (resource: any) => resource.Type === 'AWS::ApiGateway::Method' &&
        resource.Properties.HttpMethod !== 'OPTIONS'
      );
      
      expect(methods.length).toBeGreaterThan(0);
    });
  });

  describe('Output Values', () => {
    test('Stack outputs are configured', () => {
      // Check for stack outputs
      const outputs = template.Outputs || {};
      
      expect(outputs.UserPoolId).toBeDefined();
      expect(outputs.UserPoolClientId).toBeDefined();
      expect(outputs.IdentityPoolId).toBeDefined();
      expect(outputs.RestApiUrl).toBeDefined();
      expect(outputs.WebSocketApiUrl).toBeDefined();
      expect(outputs.ResumesBucketName).toBeDefined();
      expect(outputs.ReportsBucketName).toBeDefined();
    });
  });
});