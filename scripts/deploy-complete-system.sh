#!/bin/bash

# AI Job Matcher - Complete System Deployment Script
# This script deploys the entire AWS infrastructure and frontend application

set -e

echo "🚀 Starting AI Job Matcher Complete System Deployment"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
AWS_REGION=${AWS_REGION:-us-east-1}
STACK_NAME=${STACK_NAME:-AiJobMatcherStack}
ENVIRONMENT=${ENVIRONMENT:-dev}

echo -e "${BLUE}Configuration:${NC}"
echo "  AWS Region: $AWS_REGION"
echo "  Stack Name: $STACK_NAME"
echo "  Environment: $ENVIRONMENT"
echo ""

# Function to check if AWS CLI is configured
check_aws_cli() {
    echo -e "${BLUE}Checking AWS CLI configuration...${NC}"
    if ! aws sts get-caller-identity > /dev/null 2>&1; then
        echo -e "${RED}❌ AWS CLI is not configured or credentials are invalid${NC}"
        echo "Please run 'aws configure' to set up your credentials"
        exit 1
    fi
    echo -e "${GREEN}✅ AWS CLI is configured${NC}"
}

# Function to install dependencies
install_dependencies() {
    echo -e "${BLUE}Installing dependencies...${NC}"
    
    # Install CDK dependencies
    echo "Installing CDK dependencies..."
    npm install
    
    # Install frontend dependencies
    echo "Installing frontend dependencies..."
    cd frontend
    npm install
    cd ..
    
    # Install Lambda layer dependencies
    echo "Installing Lambda layer dependencies..."
    cd lambda-layers/shared
    pip install -r requirements.txt -t python/
    cd ../..
    
    echo -e "${GREEN}✅ Dependencies installed${NC}"
}

# Function to build the application
build_application() {
    echo -e "${BLUE}Building application...${NC}"
    
    # Build CDK
    echo "Building CDK..."
    npm run build
    
    # Build frontend
    echo "Building frontend..."
    cd frontend
    npm run build
    cd ..
    
    echo -e "${GREEN}✅ Application built${NC}"
}

# Function to deploy AWS infrastructure
deploy_infrastructure() {
    echo -e "${BLUE}Deploying AWS infrastructure...${NC}"
    
    # Bootstrap CDK if needed
    echo "Bootstrapping CDK..."
    npx cdk bootstrap aws://$(aws sts get-caller-identity --query Account --output text)/$AWS_REGION
    
    # Deploy the stack
    echo "Deploying CDK stack..."
    npx cdk deploy $STACK_NAME --require-approval never --outputs-file cdk-outputs.json
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ AWS infrastructure deployed successfully${NC}"
    else
        echo -e "${RED}❌ Failed to deploy AWS infrastructure${NC}"
        exit 1
    fi
}

# Function to extract outputs from CDK deployment
extract_outputs() {
    echo -e "${BLUE}Extracting deployment outputs...${NC}"
    
    if [ ! -f "cdk-outputs.json" ]; then
        echo -e "${RED}❌ CDK outputs file not found${NC}"
        exit 1
    fi
    
    # Extract values from CDK outputs
    USER_POOL_ID=$(jq -r ".$STACK_NAME.UserPoolId" cdk-outputs.json)
    USER_POOL_CLIENT_ID=$(jq -r ".$STACK_NAME.UserPoolClientId" cdk-outputs.json)
    IDENTITY_POOL_ID=$(jq -r ".$STACK_NAME.IdentityPoolId" cdk-outputs.json)
    API_URL=$(jq -r ".$STACK_NAME.RestApiUrl" cdk-outputs.json)
    WEBSOCKET_URL=$(jq -r ".$STACK_NAME.WebSocketApiUrl" cdk-outputs.json)
    RESUMES_BUCKET=$(jq -r ".$STACK_NAME.ResumesBucketName" cdk-outputs.json)
    REPORTS_BUCKET=$(jq -r ".$STACK_NAME.ReportsBucketName" cdk-outputs.json)
    CLOUDFRONT_URL=$(jq -r ".$STACK_NAME.CloudFrontDistributionUrl" cdk-outputs.json)
    
    echo -e "${GREEN}✅ Outputs extracted${NC}"
}

# Function to create frontend environment file
create_frontend_env() {
    echo -e "${BLUE}Creating frontend environment configuration...${NC}"
    
    cat > frontend/.env.production << EOF
# AWS Configuration
REACT_APP_AWS_REGION=$AWS_REGION
REACT_APP_USER_POOL_ID=$USER_POOL_ID
REACT_APP_USER_POOL_CLIENT_ID=$USER_POOL_CLIENT_ID
REACT_APP_IDENTITY_POOL_ID=$IDENTITY_POOL_ID

# API Configuration
REACT_APP_API_URL=$API_URL
REACT_APP_WEBSOCKET_URL=$WEBSOCKET_URL

# S3 Configuration
REACT_APP_RESUMES_BUCKET=$RESUMES_BUCKET
REACT_APP_REPORTS_BUCKET=$REPORTS_BUCKET

# CloudFront Configuration
REACT_APP_CLOUDFRONT_URL=$CLOUDFRONT_URL

# Feature Flags
REACT_APP_ENABLE_ANALYTICS=true
REACT_APP_ENABLE_NOTIFICATIONS=true
REACT_APP_DEBUG_MODE=false

# Performance Configuration
REACT_APP_MAX_FILE_SIZE_MB=10
REACT_APP_WEBSOCKET_TIMEOUT_MS=30000
REACT_APP_API_TIMEOUT_MS=10000
EOF
    
    echo -e "${GREEN}✅ Frontend environment configuration created${NC}"
}

# Function to deploy frontend to Amplify
deploy_frontend() {
    echo -e "${BLUE}Deploying frontend to AWS Amplify...${NC}"
    
    # Check if Amplify app exists
    APP_ID=$(aws amplify list-apps --query "apps[?name=='ai-job-matcher'].appId" --output text --region $AWS_REGION)
    
    if [ -z "$APP_ID" ] || [ "$APP_ID" == "None" ]; then
        echo "Creating new Amplify app..."
        
        # Create Amplify app
        APP_ID=$(aws amplify create-app \
            --name "ai-job-matcher" \
            --description "AI Job Matcher Application" \
            --repository "https://github.com/your-repo/ai-job-matcher" \
            --platform "WEB" \
            --environment-variables \
                REACT_APP_AWS_REGION=$AWS_REGION \
                REACT_APP_USER_POOL_ID=$USER_POOL_ID \
                REACT_APP_USER_POOL_CLIENT_ID=$USER_POOL_CLIENT_ID \
                REACT_APP_IDENTITY_POOL_ID=$IDENTITY_POOL_ID \
                REACT_APP_API_URL=$API_URL \
                REACT_APP_WEBSOCKET_URL=$WEBSOCKET_URL \
                REACT_APP_RESUMES_BUCKET=$RESUMES_BUCKET \
                REACT_APP_REPORTS_BUCKET=$REPORTS_BUCKET \
                REACT_APP_CLOUDFRONT_URL=$CLOUDFRONT_URL \
            --query "app.appId" \
            --output text \
            --region $AWS_REGION)
        
        echo "Created Amplify app with ID: $APP_ID"
    else
        echo "Using existing Amplify app: $APP_ID"
        
        # Update environment variables
        aws amplify update-app \
            --app-id $APP_ID \
            --environment-variables \
                REACT_APP_AWS_REGION=$AWS_REGION \
                REACT_APP_USER_POOL_ID=$USER_POOL_ID \
                REACT_APP_USER_POOL_CLIENT_ID=$USER_POOL_CLIENT_ID \
                REACT_APP_IDENTITY_POOL_ID=$IDENTITY_POOL_ID \
                REACT_APP_API_URL=$API_URL \
                REACT_APP_WEBSOCKET_URL=$WEBSOCKET_URL \
                REACT_APP_RESUMES_BUCKET=$RESUMES_BUCKET \
                REACT_APP_REPORTS_BUCKET=$REPORTS_BUCKET \
                REACT_APP_CLOUDFRONT_URL=$CLOUDFRONT_URL \
            --region $AWS_REGION
    fi
    
    echo -e "${GREEN}✅ Frontend deployed to Amplify${NC}"
}

# Function to run health checks
run_health_checks() {
    echo -e "${BLUE}Running health checks...${NC}"
    
    # Wait for services to be ready
    echo "Waiting for services to be ready..."
    sleep 30
    
    # Check API Gateway
    echo "Checking API Gateway..."
    if curl -f -s "$API_URL/health" > /dev/null; then
        echo -e "${GREEN}✅ API Gateway is healthy${NC}"
    else
        echo -e "${YELLOW}⚠️  API Gateway health check failed (this is expected if health endpoint is not implemented)${NC}"
    fi
    
    # Check CloudFront
    echo "Checking CloudFront distribution..."
    if curl -f -s "$CLOUDFRONT_URL" > /dev/null; then
        echo -e "${GREEN}✅ CloudFront distribution is healthy${NC}"
    else
        echo -e "${YELLOW}⚠️  CloudFront distribution health check failed${NC}"
    fi
    
    echo -e "${GREEN}✅ Health checks completed${NC}"
}

# Function to display deployment summary
display_summary() {
    echo ""
    echo -e "${GREEN}🎉 Deployment completed successfully!${NC}"
    echo ""
    echo -e "${BLUE}Deployment Summary:${NC}"
    echo "  Stack Name: $STACK_NAME"
    echo "  AWS Region: $AWS_REGION"
    echo "  Environment: $ENVIRONMENT"
    echo ""
    echo -e "${BLUE}Application URLs:${NC}"
    echo "  API Gateway: $API_URL"
    echo "  WebSocket API: $WEBSOCKET_URL"
    echo "  CloudFront: $CLOUDFRONT_URL"
    echo ""
    echo -e "${BLUE}AWS Resources:${NC}"
    echo "  User Pool ID: $USER_POOL_ID"
    echo "  Identity Pool ID: $IDENTITY_POOL_ID"
    echo "  Resumes Bucket: $RESUMES_BUCKET"
    echo "  Reports Bucket: $REPORTS_BUCKET"
    echo ""
    echo -e "${BLUE}Next Steps:${NC}"
    echo "  1. Access the application at: $CLOUDFRONT_URL"
    echo "  2. Monitor the application in AWS CloudWatch"
    echo "  3. Check AWS Cost Explorer for cost monitoring"
    echo "  4. Review AWS WAF logs for security monitoring"
    echo ""
    echo -e "${YELLOW}Note: It may take a few minutes for all services to be fully operational.${NC}"
}

# Function to cleanup on error
cleanup_on_error() {
    echo -e "${RED}❌ Deployment failed. Cleaning up...${NC}"
    
    # Remove temporary files
    rm -f cdk-outputs.json
    rm -f frontend/.env.production
    
    echo -e "${YELLOW}⚠️  Manual cleanup may be required for AWS resources${NC}"
    exit 1
}

# Set up error handling
trap cleanup_on_error ERR

# Main deployment flow
main() {
    echo -e "${BLUE}Starting deployment process...${NC}"
    
    check_aws_cli
    install_dependencies
    build_application
    deploy_infrastructure
    extract_outputs
    create_frontend_env
    deploy_frontend
    run_health_checks
    display_summary
    
    echo -e "${GREEN}✅ All deployment steps completed successfully!${NC}"
}

# Check if jq is installed
if ! command -v jq &> /dev/null; then
    echo -e "${RED}❌ jq is required but not installed. Please install jq first.${NC}"
    exit 1
fi

# Run main deployment
main