# PowerShell setup script for AI Job Matcher on Windows

Write-Host "Setting up AI Job Matcher environment..." -ForegroundColor Green

# Check if Node.js is installed
try {
    $nodeVersion = node --version
    Write-Host "Node.js version: $nodeVersion" -ForegroundColor Green
} catch {
    Write-Host "Node.js is not installed. Please install Node.js 18+ first." -ForegroundColor Red
    exit 1
}

# Check if npm is available
try {
    $npmVersion = npm --version
    Write-Host "npm version: $npmVersion" -ForegroundColor Green
} catch {
    Write-Host "npm is not available. Please ensure npm is installed." -ForegroundColor Red
    exit 1
}

# Install CDK dependencies
Write-Host "Installing CDK dependencies..." -ForegroundColor Yellow
npm install

# Install frontend dependencies
Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
Set-Location frontend
npm install
Set-Location ..

# Create .env file for frontend if it doesn't exist
if (-not (Test-Path "frontend\.env")) {
    Write-Host "Creating frontend .env file..." -ForegroundColor Yellow
    Copy-Item "frontend\.env.example" "frontend\.env"
    Write-Host "Please update the values in frontend\.env with your AWS resources" -ForegroundColor Cyan
}

# Build TypeScript
Write-Host "Building TypeScript..." -ForegroundColor Yellow
npm run build

Write-Host "Setup completed successfully!" -ForegroundColor Green
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Configure AWS CLI with 'aws configure'" -ForegroundColor White
Write-Host "2. Bootstrap CDK with 'npx cdk bootstrap'" -ForegroundColor White
Write-Host "3. Deploy infrastructure with 'npm run deploy'" -ForegroundColor White
Write-Host "4. Update frontend\.env with CDK output values" -ForegroundColor White