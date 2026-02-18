#!/bin/bash

# AI Job Matcher Deployment Script

set -e

echo "Starting AI Job Matcher deployment..."

# Install CDK dependencies
echo "Installing CDK dependencies..."
npm install

# Build Lambda layer
echo "Building Lambda layer..."
cd lambda-layers/shared
chmod +x build.sh
./build.sh
cd ../..

# Build TypeScript
echo "Building CDK TypeScript..."
npm run build

# Deploy CDK stack
echo "Deploying CDK stack..."
npm run deploy

# Install frontend dependencies
echo "Installing frontend dependencies..."
cd frontend
npm install
cd ..

echo "Deployment completed successfully!"
echo "Next steps:"
echo "1. Configure environment variables in frontend/.env"
echo "2. Deploy frontend to AWS Amplify"
echo "3. Update API Gateway endpoints in frontend configuration"