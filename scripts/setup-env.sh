#!/bin/bash

# Environment Setup Script for AI Job Matcher

set -e

echo "Setting up AI Job Matcher environment..."

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo "AWS CLI is not installed. Please install it first."
    exit 1
fi

# Check if CDK is installed
if ! command -v cdk &> /dev/null; then
    echo "Installing AWS CDK..."
    npm install -g aws-cdk
fi

# Bootstrap CDK (if not already done)
echo "Bootstrapping CDK..."
cdk bootstrap

# Create .env file for frontend
if [ ! -f "frontend/.env" ]; then
    echo "Creating frontend/.env file..."
    cp frontend/.env.example frontend/.env
    echo "Please update the values in frontend/.env with your AWS resources"
fi

# Make scripts executable
chmod +x scripts/*.sh
chmod +x lambda-layers/shared/build.sh

echo "Environment setup completed!"
echo "Run 'npm run deploy' to deploy the infrastructure."