# AI Job Matcher - Pre-Deployment Verification Script
# This script checks if your environment is ready for AWS deployment

$ErrorActionPreference = "Continue"
$allChecksPassed = $true

Write-Host "🔍 AI Job Matcher - Deployment Readiness Check" -ForegroundColor Blue
Write-Host "================================================" -ForegroundColor Blue
Write-Host ""

# Function to check command existence
function Test-Command {
    param($CommandName)
    try {
        Get-Command $CommandName -ErrorAction Stop | Out-Null
        return $true
    }
    catch {
        return $false
    }
}

# Function to display check result
function Show-CheckResult {
    param(
        [string]$CheckName,
        [bool]$Passed,
        [string]$Details = ""
    )
    
    if ($Passed) {
        Write-Host "✅ $CheckName" -ForegroundColor Green
        if ($Details) {
            Write-Host "   $Details" -ForegroundColor Gray
        }
    }
    else {
        Write-Host "❌ $CheckName" -ForegroundColor Red
        if ($Details) {
            Write-Host "   $Details" -ForegroundColor Yellow
        }
        $script:allChecksPassed = $false
    }
}

# 1. Check Node.js
Write-Host "1. Checking Node.js..." -ForegroundColor Cyan
if (Test-Command "node") {
    $nodeVersion = node --version
    $versionNumber = [int]($nodeVersion -replace 'v(\d+)\..*', '$1')
    if ($versionNumber -ge 18) {
        Show-CheckResult "Node.js installed" $true "Version: $nodeVersion"
    }
    else {
        Show-CheckResult "Node.js version" $false "Version $nodeVersion found, but v18+ required"
    }
}
else {
    Show-CheckResult "Node.js installed" $false "Node.js not found. Install from https://nodejs.org/"
}
Write-Host ""

# 2. Check npm
Write-Host "2. Checking npm..." -ForegroundColor Cyan
if (Test-Command "npm") {
    $npmVersion = npm --version
    Show-CheckResult "npm installed" $true "Version: $npmVersion"
}
else {
    Show-CheckResult "npm installed" $false "npm not found"
}
Write-Host ""

# 3. Check Python
Write-Host "3. Checking Python..." -ForegroundColor Cyan
if (Test-Command "python") {
    $pythonVersion = python --version
    Show-CheckResult "Python installed" $true "Version: $pythonVersion"
}
else {
    Show-CheckResult "Python installed" $false "Python not found. Install from https://www.python.org/"
}
Write-Host ""

# 4. Check pip
Write-Host "4. Checking pip..." -ForegroundColor Cyan
if (Test-Command "pip") {
    $pipVersion = pip --version
    Show-CheckResult "pip installed" $true "Version: $pipVersion"
}
else {
    Show-CheckResult "pip installed" $false "pip not found"
}
Write-Host ""

# 5. Check AWS CLI
Write-Host "5. Checking AWS CLI..." -ForegroundColor Cyan
if (Test-Command "aws") {
    $awsVersion = aws --version
    Show-CheckResult "AWS CLI installed" $true "Version: $awsVersion"
    
    # Check AWS credentials
    try {
        $identity = aws sts get-caller-identity 2>&1
        if ($LASTEXITCODE -eq 0) {
            $identityObj = $identity | ConvertFrom-Json
            Show-CheckResult "AWS credentials configured" $true "Account: $($identityObj.Account), User: $($identityObj.Arn)"
        }
        else {
            Show-CheckResult "AWS credentials configured" $false "Run 'aws configure' to set up credentials"
        }
    }
    catch {
        Show-CheckResult "AWS credentials configured" $false "Run 'aws configure' to set up credentials"
    }
}
else {
    Show-CheckResult "AWS CLI installed" $false "Install from https://aws.amazon.com/cli/"
}
Write-Host ""

# 6. Check AWS CDK
Write-Host "6. Checking AWS CDK..." -ForegroundColor Cyan
if (Test-Command "cdk") {
    $cdkVersion = cdk --version
    Show-CheckResult "AWS CDK installed" $true "Version: $cdkVersion"
}
else {
    Show-CheckResult "AWS CDK installed" $false "Run 'npm install -g aws-cdk' to install"
}
Write-Host ""

# 7. Check TypeScript
Write-Host "7. Checking TypeScript..." -ForegroundColor Cyan
if (Test-Command "tsc") {
    $tscVersion = tsc --version
    Show-CheckResult "TypeScript installed" $true "Version: $tscVersion"
}
else {
    Show-CheckResult "TypeScript installed" $false "Run 'npm install -g typescript' to install"
}
Write-Host ""

# 8. Check Project Structure
Write-Host "8. Checking Project Structure..." -ForegroundColor Cyan
$requiredFiles = @(
    "package.json",
    "cdk.json",
    "lib/ai-job-matcher-stack.ts",
    "frontend/package.json",
    "frontend/src/App.tsx",
    "scripts/deploy-complete-system.ps1"
)

$allFilesExist = $true
foreach ($file in $requiredFiles) {
    if (Test-Path $file) {
        Show-CheckResult "File exists: $file" $true
    }
    else {
        Show-CheckResult "File exists: $file" $false
        $allFilesExist = $false
    }
}
Write-Host ""

# 9. Check Lambda Functions
Write-Host "9. Checking Lambda Functions..." -ForegroundColor Cyan
$lambdaFunctions = @(
    "lambda-functions/job-scraper/lambda_function.py",
    "lambda-functions/resume-analyzer/lambda_function.py",
    "lambda-functions/ai-matcher/lambda_function.py",
    "lambda-functions/interview-simulator/lambda_function.py",
    "lambda-functions/report-generator/lambda_function.py"
)

$allLambdasExist = $true
foreach ($lambda in $lambdaFunctions) {
    if (Test-Path $lambda) {
        Show-CheckResult "Lambda exists: $(Split-Path $lambda -Parent | Split-Path -Leaf)" $true
    }
    else {
        Show-CheckResult "Lambda exists: $(Split-Path $lambda -Parent | Split-Path -Leaf)" $false
        $allLambdasExist = $false
    }
}
Write-Host ""

# 10. Check Dependencies
Write-Host "10. Checking Dependencies..." -ForegroundColor Cyan
if (Test-Path "node_modules") {
    Show-CheckResult "Root dependencies installed" $true
}
else {
    Show-CheckResult "Root dependencies installed" $false "Run 'npm install' in root directory"
}

if (Test-Path "frontend/node_modules") {
    Show-CheckResult "Frontend dependencies installed" $true
}
else {
    Show-CheckResult "Frontend dependencies installed" $false "Run 'npm install' in frontend directory"
}
Write-Host ""

# 11. Check AWS Permissions
Write-Host "11. Checking AWS Permissions..." -ForegroundColor Cyan
if (Test-Command "aws") {
    try {
        # Test CloudFormation access
        aws cloudformation list-stacks --max-items 1 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Show-CheckResult "CloudFormation access" $true
        }
        else {
            Show-CheckResult "CloudFormation access" $false "Missing CloudFormation permissions"
        }
        
        # Test S3 access
        aws s3 ls 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Show-CheckResult "S3 access" $true
        }
        else {
            Show-CheckResult "S3 access" $false "Missing S3 permissions"
        }
        
        # Test Lambda access
        aws lambda list-functions --max-items 1 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Show-CheckResult "Lambda access" $true
        }
        else {
            Show-CheckResult "Lambda access" $false "Missing Lambda permissions"
        }
    }
    catch {
        Show-CheckResult "AWS permissions check" $false "Unable to verify permissions"
    }
}
Write-Host ""

# 12. Check Disk Space
Write-Host "12. Checking Disk Space..." -ForegroundColor Cyan
$drive = Get-PSDrive -Name C
$freeSpaceGB = [math]::Round($drive.Free / 1GB, 2)
if ($freeSpaceGB -gt 5) {
    Show-CheckResult "Disk space available" $true "$freeSpaceGB GB free"
}
else {
    Show-CheckResult "Disk space available" $false "Only $freeSpaceGB GB free, recommend 5+ GB"
}
Write-Host ""

# Summary
Write-Host "================================================" -ForegroundColor Blue
Write-Host "Verification Summary" -ForegroundColor Blue
Write-Host "================================================" -ForegroundColor Blue
Write-Host ""

if ($allChecksPassed) {
    Write-Host "🎉 All checks passed! You're ready to deploy." -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "  1. Review PRE-DEPLOYMENT-CHECKLIST.md" -ForegroundColor White
    Write-Host "  2. Run: .\scripts\deploy-complete-system.ps1" -ForegroundColor White
    Write-Host ""
}
else {
    Write-Host "⚠️  Some checks failed. Please fix the issues above before deploying." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Common fixes:" -ForegroundColor Cyan
    Write-Host "  - Install missing tools (Node.js, Python, AWS CLI, CDK)" -ForegroundColor White
    Write-Host "  - Run 'aws configure' to set up AWS credentials" -ForegroundColor White
    Write-Host "  - Run 'npm install' in root and frontend directories" -ForegroundColor White
    Write-Host "  - Add required AWS permissions to your IAM user" -ForegroundColor White
    Write-Host ""
}

Write-Host "For detailed deployment instructions, see:" -ForegroundColor Cyan
Write-Host "  PRE-DEPLOYMENT-CHECKLIST.md" -ForegroundColor White
Write-Host ""

# Return exit code based on checks
if ($allChecksPassed) {
    exit 0
}
else {
    exit 1
}
