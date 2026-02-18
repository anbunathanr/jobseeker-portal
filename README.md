# AI Job Matcher

An intelligent job matching platform with integrated interview preparation, built on AWS serverless architecture.

## Features

- **Automated Job Scraping**: Collect job postings from multiple platforms using JobSpy
- **AI-Powered Resume Analysis**: Process resumes using AWS Textract and Comprehend
- **Intelligent Job Matching**: Match jobs to resumes using Amazon Bedrock AI models
- **Interview Simulation**: Practice interviews with personalized questions and real-time feedback
- **Performance Reports**: Generate detailed analytics and export capabilities
- **Modern Web Interface**: React frontend with AWS Amplify hosting

## Architecture

- **Backend**: AWS Lambda functions with Python 3.11
- **Frontend**: React with TypeScript hosted on AWS Amplify
- **Database**: Amazon RDS (PostgreSQL), DynamoDB, and OpenSearch
- **AI Services**: Amazon Bedrock, Textract, and Comprehend
- **Storage**: Amazon S3 for files and reports
- **Authentication**: AWS Cognito
- **APIs**: API Gateway (REST and WebSocket)

## Prerequisites

- Node.js 18+ and npm
- Python 3.11+
- AWS CLI configured with appropriate permissions
- AWS CDK CLI

## Quick Start

1. **Clone and setup environment**:
   ```bash
   git clone <repository-url>
   cd ai-job-matcher
   chmod +x scripts/setup-env.sh
   ./scripts/setup-env.sh
   ```

2. **Install dependencies**:
   ```bash
   npm install
   cd frontend && npm install && cd ..
   ```

3. **Deploy infrastructure**:
   ```bash
   chmod +x scripts/deploy.sh
   ./scripts/deploy.sh
   ```

4. **Configure frontend**:
   - Update `frontend/.env` with the CDK output values
   - Deploy to AWS Amplify or run locally with `npm start`

## Project Structure

```
ai-job-matcher/
├── bin/                    # CDK app entry point
├── lib/                    # CDK stack definitions
├── lambda-functions/       # Lambda function code
│   ├── job-scraper/
│   ├── resume-analyzer/
│   ├── ai-matcher/
│   ├── interview-simulator/
│   └── report-generator/
├── lambda-layers/          # Shared Lambda dependencies
├── frontend/               # React application
│   ├── src/
│   │   ├── components/
│   │   └── ...
│   └── public/
├── scripts/                # Deployment and setup scripts
└── .kiro/specs/           # Feature specifications
```

## Development

### Backend Development

Lambda functions are located in `lambda-functions/`. Each function has its own directory with:
- `lambda_function.py` - Main handler
- `requirements.txt` - Python dependencies (if needed)

### Frontend Development

The React frontend is in the `frontend/` directory. To run locally:

```bash
cd frontend
npm start
```

### Testing

Run tests for the CDK infrastructure:
```bash
npm test
```

## Deployment

### Infrastructure Deployment

Deploy the AWS infrastructure using CDK:
```bash
npm run deploy
```

### Frontend Deployment

The frontend can be deployed to AWS Amplify using the provided `amplify.yml` configuration.

## Configuration

### Environment Variables

Update `frontend/.env` with your AWS resource identifiers:
- `REACT_APP_USER_POOL_ID`
- `REACT_APP_USER_POOL_CLIENT_ID`
- `REACT_APP_IDENTITY_POOL_ID`
- `REACT_APP_API_URL`
- `REACT_APP_WEBSOCKET_URL`

### AWS Permissions

The CDK stack creates necessary IAM roles and policies. Ensure your AWS account has permissions to create:
- Lambda functions and layers
- API Gateway APIs
- Cognito User Pools
- S3 buckets
- DynamoDB tables
- RDS instances
- OpenSearch domains
- VPC resources

## Contributing

1. Follow the task-based development approach outlined in `.kiro/specs/ai-job-matcher/tasks.md`
2. Implement one task at a time
3. Write tests for new functionality
4. Update documentation as needed

## License

This project is licensed under the MIT License.