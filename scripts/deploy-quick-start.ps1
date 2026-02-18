# AI Job Matcher - Quick Start Deployment (Skip Lambda Layers)
# This script deploys the infrastructure without Lambda layer dependencies

param(
    [string]$AwsRegion = "us-east-1",
    [string]$StackName = "AiJobMatcherStack",
    [string]$Environment = "dev"
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 Starting AI Job Matcher Quick Start Deployment" -ForegroundColor Blue

Write-Host "Configuration:" -ForegroundColor Blue
Write-Host "  AWS Region: $AwsRegion"
Write-Host "  Stack Name: $StackName"
Write-Host "  Environment: $Environment"
Write-Host ""

# Function to check if AWS CLI is configured
function Test-AwsCli {
    Write-Host "Checking AWS CLI configuration..." -ForegroundColor Blue
    try {
        aws sts get-caller-identity | Out-Null
        Write-Host "✅ AWS CLI is configured" -ForegroundColor Green
    }
    catch {
        Write-Host "❌ AWS CLI is not configured or credentials are invalid" -ForegroundColor Red
        Write-Host "Please run 'aws configure' to set up your credentials"
        exit 1
    }
}

# Function to install dependencies (skip Lambda layers)
function Install-Dependencies {
    Write-Host "Installing dependencies..." -ForegroundColor Blue
    
    # Install CDK dependencies
    Write-Host "Installing CDK dependencies..."
    npm install
    if ($LASTEXITCODE -ne 0) { throw "Failed to install CDK dependencies" }
    
    # Install frontend dependencies
    Write-Host "Installing frontend dependencies..."
    Set-Location frontend
    npm install
    if ($LASTEXITCODE -ne 0) { throw "Failed to install frontend dependencies" }
    Set-Location ..
    
    Write-Host "⚠️  Skipping Lambda layer dependencies (will be handled by AWS Lambda runtime)" -ForegroundColor Yellow
    Write-Host "✅ Dependencies installed" -ForegroundColor Green
}

# Function to build the application
function Build-Application {
    Write-Host "Building application..." -ForegroundColor Blue
    
    # Build CDK
    Write-Host "Building CDK..."
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Failed to build CDK" }
    
    # Build frontend
    Write-Host "Building frontend..."
    Set-Location frontend
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Failed to build frontend" }
    Set-Location ..
    
    Write-Host "✅ Application built" -ForegroundColor Green
}

# Function to deploy AWS infrastructure
function Deploy-Infrastructure {
    Write-Host "Deploying AWS infrastructure..." -ForegroundColor Blue
    
    # Get AWS account ID
    $accountId = aws sts get-caller-identity --query Account --output text
    
    # Bootstrap CDK if needed
    Write-Host "Bootstrapping CDK..."
    npx cdk bootstrap "aws://$accountId/$AwsRegion"
    if ($LASTEXITCODE -ne 0) { throw "Failed to bootstrap CDK" }
    
    # Deploy the stack
    Write-Host "Deploying CDK stack..."
    npx cdk deploy $StackName --require-approval never --outputs-file cdk-outputs.json
    if ($LASTEXITCODE -ne 0) { throw "Failed to deploy CDK stack" }
    
    Write-Host "✅ AWS infrastructure deployed successfully" -ForegroundColor Green
}

# Function to extract outputs from CDK deployment
function Get-DeploymentOutputs {
    Write-Host "Extracting deployment outputs..." -ForegroundColor Blue
    
    if (-not (Test-Path "cdk-outputs.json")) {
        throw "CDK outputs file not found"
    }
    
    # Read and parse CDK outputs
    $outputs = Get-Content "cdk-outputs.json" | ConvertFrom-Json
    $stackOutputs = $outputs.$StackName
    
    $script:UserPoolId = $stackOutputs.UserPoolId
    $script:UserPoolClientId = $stackOutputs.UserPoolClientId
    $script:IdentityPoolId = $stackOutputs.IdentityPoolId
    $script:ApiUrl = $stackOutputs.RestApiUrl
    $script:WebSocketUrl = $stackOutputs.WebSocketApiUrl
    $script:ResumesBucket = $stackOutputs.ResumesBucketName
    $script:ReportsBucket = $stackOutputs.ReportsBucketName
    $script:CloudFrontUrl = $stackOutputs.CloudFrontDistributionUrl
    
    Write-Host "✅ Outputs extracted" -ForegroundColor Green
}

# Function to create frontend environment file
function New-FrontendEnvironment {
    Write-Host "Creating frontend environment configuration..." -ForegroundColor Blue
    
    $envContent = @"
# AWS Configuration
REACT_APP_AWS_REGION=$AwsRegion
REACT_APP_USER_POOL_ID=$UserPoolId
REACT_APP_USER_POOL_CLIENT_ID=$UserPoolClientId
REACT_APP_IDENTITY_POOL_ID=$IdentityPoolId

# API Configuration
REACT_APP_API_URL=$ApiUrl
REACT_APP_WEBSOCKET_URL=$WebSocketUrl

# S3 Configuration
REACT_APP_RESUMES_BUCKET=$ResumesBucket
REACT_APP_REPORTS_BUCKET=$ReportsBucket

# CloudFront Configuration
REACT_APP_CLOUDFRONT_URL=$CloudFrontUrl

# Feature Flags
REACT_APP_ENABLE_ANALYTICS=true
REACT_APP_ENABLE_NOTIFICATIONS=true
REACT_APP_DEBUG_MODE=false

# Performance Configuration
REACT_APP_MAX_FILE_SIZE_MB=10
REACT_APP_WEBSOCKET_TIMEOUT_MS=30000
REACT_APP_API_TIMEOUT_MS=10000
"@
    
    $envContent | Out-File -FilePath "frontend/.env.production" -Encoding UTF8
    $envContent | Out-File -FilePath "frontend/.env" -Encoding UTF8
    
    Write-Host "✅ Frontend environment configuration created" -ForegroundColor Green
}

# Function to display deployment summary
function Show-DeploymentSummary {
    Write-Host ""
    Write-Host "🎉 Quick Start Deployment completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Deployment Summary:" -ForegroundColor Blue
    Write-Host "  Stack Name: $StackName"
    Write-Host "  AWS Region: $AwsRegion"
    Write-Host "  Environment: $Environment"
    Write-Host ""
    Write-Host "Application URLs:" -ForegroundColor Blue
    Write-Host "  API Gateway: $ApiUrl"
    Write-Host "  WebSocket API: $WebSocketUrl"
    Write-Host "  CloudFront: $CloudFrontUrl"
    Write-Host ""
    Write-Host "AWS Resources:" -ForegroundColor Blue
    Write-Host "  User Pool ID: $UserPoolId"
    Write-Host "  Identity Pool ID: $IdentityPoolId"
    Write-Host "  Resumes Bucket: $ResumesBucket"
    Write-Host "  Reports Bucket: $ReportsBucket"
    Write-Host ""
    Write-Host "Next Steps:" -ForegroundColor Blue
    Write-Host "  1. Run frontend locally: cd frontend && npm start"
    Write-Host "  2. Access the application at: http://localhost:3000"
    Write-Host "  3. Monitor the application in AWS CloudWatch"
    Write-Host "  4. Lambda functions will install dependencies at runtime"
    Write-Host ""
    Write-Host "Note: Lambda layer dependencies will be installed automatically by AWS Lambda runtime." -ForegroundColor Yellow
}

# Main deployment flow
try {
    Write-Host "Starting quick deployment process..." -ForegroundColor Blue
    
    Test-AwsCli
    Install-Dependencies
    Build-Application
    Deploy-Infrastructure
    Get-DeploymentOutputs
    New-FrontendEnvironment
    Show-DeploymentSummary
    
    Write-Host "✅ Quick start deployment completed successfully!" -ForegroundColor Green
}
catch {
    Write-Host "❌ Deployment failed: $($_.Exception.Message)" -ForegroundColor Red
    
    # Cleanup temporary files
    if (Test-Path "cdk-outputs.json") { Remove-Item "cdk-outputs.json" }
    if (Test-Path "frontend/.env.production") { Remove-Item "frontend/.env.production" }
    
    Write-Host "⚠️  Manual cleanup may be required for AWS resources" -ForegroundColor Yellow
    exit 1
}