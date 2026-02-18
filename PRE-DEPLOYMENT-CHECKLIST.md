# AI Job Matcher - AWS Deployment Checklist

## Pre-Deployment Checklist

### ✅ 1. AWS Account Setup
- [ ] AWS account created and active
- [ ] IAM user 'aldrin' created
- [ ] AWS CLI installed (`aws --version`)
- [ ] AWS credentials configured (`aws configure`)
- [ ] Verify AWS access: `aws sts get-caller-identity`

### ✅ 2. Required AWS Permissions
Add these managed policies to IAM user 'aldrin':
- [ ] AWSCloudFormationFullAccess
- [ ] AmazonSSMFullAccess
- [ ] IAMFullAccess
- [ ] AWSLambda_FullAccess
- [ ] AmazonS3FullAccess
- [ ] AmazonDynamoDBFullAccess
- [ ] AmazonCognitoPowerUser
- [ ] AmazonAPIGatewayAdministrator
- [ ] CloudWatchFullAccess
- [ ] AmazonEventBridgeFullAccess

**OR** use AdministratorAccess for quick setup (development only)

### ✅ 3. Local Development Environment
- [ ] Node.js installed (v18 or higher): `node --version`
- [ ] npm installed: `npm --version`
- [ ] Python installed (v3.11): `python --version`
- [ ] pip installed: `pip --version`
- [ ] AWS CDK installed: `npm install -g aws-cdk`
- [ ] TypeScript installed: `npm install -g typescript`

### ✅ 4. Project Dependencies
- [ ] Root dependencies installed: `npm install`
- [ ] Frontend dependencies installed: `cd frontend && npm install`
- [ ] CDK bootstrapped: `cdk bootstrap`

### ✅ 5. Configuration Files
- [ ] `cdk.json` exists and is valid
- [ ] `frontend/.env` has placeholder values
- [ ] Lambda function code exists in `lambda-functions/`
- [ ] All TypeScript files compile: `npm run build`

### ✅ 6. Cost Awareness
Estimated monthly costs for development:
- Lambda: $0-5 (free tier)
- S3: $0-2
- DynamoDB: $0-5
- API Gateway: $0-3
- Cognito: $0 (free tier)
- CloudWatch: $0-2
- **Total**: ~$0-20/month

### ✅ 7. Deployment Region
- [ ] Confirm AWS region: `us-east-1` (default)
- [ ] Or specify custom region in deployment command

### ✅ 8. Security Considerations
- [ ] MFA enabled on AWS account (recommended)
- [ ] Access keys rotated recently
- [ ] CloudTrail enabled for audit logging
- [ ] Cost alerts configured in AWS Billing

---

## Deployment Commands

### Quick Deployment (PowerShell)
```powershell
.\scripts\deploy-complete-system.ps1
```

### Custom Region Deployment
```powershell
.\scripts\deploy-complete-system.ps1 -AwsRegion "us-west-2"
```

### Manual Step-by-Step Deployment

#### 1. Install Dependencies
```powershell
npm install
cd frontend
npm install
cd ..
```

#### 2. Build Application
```powershell
npm run build
cd frontend
npm run build
cd ..
```

#### 3. Bootstrap CDK (First Time Only)
```powershell
cdk bootstrap
```

#### 4. Deploy Infrastructure
```powershell
cdk deploy --outputs-file cdk-outputs.json
```

#### 5. Update Frontend Environment
Copy values from `cdk-outputs.json` to `frontend/.env.production`

#### 6. Deploy Frontend
```powershell
cd frontend
npm run build
# Upload build folder to S3 or Amplify
```

---

## Post-Deployment Verification

### 1. Check CloudFormation Stack
```powershell
aws cloudformation describe-stacks --stack-name AiJobMatcherStack
```

### 2. Test API Gateway
```powershell
$apiUrl = (Get-Content cdk-outputs.json | ConvertFrom-Json).AiJobMatcherStack.RestApiUrl
Invoke-WebRequest -Uri "$apiUrl/health" -Method GET
```

### 3. Verify Cognito User Pool
```powershell
aws cognito-idp list-user-pools --max-results 10
```

### 4. Check Lambda Functions
```powershell
aws lambda list-functions --query "Functions[?starts_with(FunctionName, 'ai-job-matcher')]"
```

### 5. Verify S3 Buckets
```powershell
aws s3 ls | Select-String "ai-job-matcher"
```

### 6. Check DynamoDB Tables
```powershell
aws dynamodb list-tables --query "TableNames[?starts_with(@, 'ai-job-matcher')]"
```

---

## Troubleshooting

### Issue: "Insufficient permissions"
**Solution**: Add required IAM policies to user 'aldrin'

### Issue: "CDK bootstrap required"
**Solution**: Run `cdk bootstrap`

### Issue: "Python package compilation errors"
**Solution**: Script uses simplified requirements without pandas

### Issue: "Stack already exists"
**Solution**: Update existing stack with `cdk deploy` or destroy with `cdk destroy`

### Issue: "API Gateway 403 errors"
**Solution**: Check Cognito authorizer configuration

### Issue: "Lambda timeout errors"
**Solution**: Increase timeout in CDK stack (currently 5-15 minutes)

---

## Cleanup / Destroy Resources

### Destroy All AWS Resources
```powershell
cdk destroy
```

### Manual Cleanup
1. Delete CloudFormation stack
2. Empty and delete S3 buckets
3. Delete Cognito user pool
4. Delete DynamoDB tables
5. Delete Lambda functions
6. Delete API Gateway

---

## Support & Documentation

- AWS CDK Documentation: https://docs.aws.amazon.com/cdk/
- AWS Lambda Documentation: https://docs.aws.amazon.com/lambda/
- AWS Cognito Documentation: https://docs.aws.amazon.com/cognito/
- Project README: ./README.md

---

## Deployment Timeline

Estimated deployment time:
- Dependencies installation: 5-10 minutes
- CDK deployment: 10-15 minutes
- Frontend deployment: 5-10 minutes
- **Total**: 20-35 minutes

---

## Next Steps After Deployment

1. ✅ Access application at CloudFront URL
2. ✅ Create test user in Cognito
3. ✅ Upload test resume
4. ✅ Search for jobs
5. ✅ Test interview simulator
6. ✅ Generate reports
7. ✅ Monitor CloudWatch logs
8. ✅ Set up cost alerts
9. ✅ Configure custom domain (optional)
10. ✅ Enable WAF for security (optional)
