"""
Pytest configuration and fixtures for AI Job Matcher integration tests
"""

import pytest
import boto3
import os
import json
from moto import mock_aws
from datetime import datetime
import tempfile
import uuid

# Test configuration
TEST_CONFIG = {
    'aws_region': 'us-east-1',
    'stack_name': 'AiJobMatcherStack-Test',
    'resumes_bucket': 'test-ai-job-matcher-resumes',
    'reports_bucket': 'test-ai-job-matcher-reports',
    'user_pool_id': 'us-east-1_testpool',
    'api_timeout': 30,
    'websocket_timeout': 10
}

@pytest.fixture(scope="session")
def aws_credentials():
    """Mock AWS credentials for testing"""
    os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
    os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
    os.environ['AWS_SECURITY_TOKEN'] = 'testing'
    os.environ['AWS_SESSION_TOKEN'] = 'testing'
    os.environ['AWS_DEFAULT_REGION'] = TEST_CONFIG['aws_region']

@pytest.fixture
def s3_client(aws_credentials):
    """Create mock S3 client"""
    with mock_aws():
        client = boto3.client('s3', region_name=TEST_CONFIG['aws_region'])
        
        # Create test buckets
        client.create_bucket(Bucket=TEST_CONFIG['resumes_bucket'])
        client.create_bucket(Bucket=TEST_CONFIG['reports_bucket'])
        
        yield client

@pytest.fixture
def dynamodb_resource(aws_credentials):
    """Create mock DynamoDB resource with tables"""
    with mock_aws():
        resource = boto3.resource('dynamodb', region_name=TEST_CONFIG['aws_region'])
        
        # Create user sessions table
        user_sessions_table = resource.create_table(
            TableName='user-sessions',
            KeySchema=[{'AttributeName': 'sessionId', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'sessionId', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        
        # Create interview sessions table
        interview_sessions_table = resource.create_table(
            TableName='interview-sessions',
            KeySchema=[
                {'AttributeName': 'sessionId', 'KeyType': 'HASH'},
                {'AttributeName': 'userId', 'KeyType': 'RANGE'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'sessionId', 'AttributeType': 'S'},
                {'AttributeName': 'userId', 'AttributeType': 'S'}
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        
        # Create user preferences table
        user_preferences_table = resource.create_table(
            TableName='user-preferences',
            KeySchema=[{'AttributeName': 'userId', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'userId', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        
        yield {
            'resource': resource,
            'tables': {
                'user_sessions': user_sessions_table,
                'interview_sessions': interview_sessions_table,
                'user_preferences': user_preferences_table
            }
        }

@pytest.fixture
def sample_user_data():
    """Generate sample user data for testing"""
    user_id = f'test_user_{uuid.uuid4().hex[:8]}'
    return {
        'user_id': user_id,
        'email': f'{user_id}@example.com',
        'profile': {
            'firstName': 'Test',
            'lastName': 'User',
            'preferences': {
                'jobTypes': ['full-time', 'remote'],
                'locations': ['Remote', 'San Francisco'],
                'salaryRange': {'min': 100000, 'max': 200000}
            }
        },
        'resume': {
            'content': 'Senior Software Engineer with 5 years experience...',
            'skills': ['Python', 'Django', 'AWS', 'React'],
            'experience_years': 5
        }
    }

@pytest.fixture
def sample_job_data():
    """Generate sample job data for testing"""
    return [
        {
            'id': 'job_001',
            'title': 'Senior Python Developer',
            'company': 'TechCorp',
            'location': 'San Francisco, CA',
            'description': 'Looking for experienced Python developer...',
            'requirements': ['Python', 'Django', 'AWS'],
            'salary_min': 140000,
            'salary_max': 180000,
            'job_type': 'full-time',
            'remote_option': True,
            'posting_date': datetime.utcnow().strftime('%Y-%m-%d')
        },
        {
            'id': 'job_002',
            'title': 'Full Stack Engineer',
            'company': 'StartupXYZ',
            'location': 'Remote',
            'description': 'Join our growing team...',
            'requirements': ['Python', 'React', 'PostgreSQL'],
            'salary_min': 120000,
            'salary_max': 160000,
            'job_type': 'full-time',
            'remote_option': True,
            'posting_date': datetime.utcnow().strftime('%Y-%m-%d')
        }
    ]

@pytest.fixture
def mock_resume_file():
    """Create a temporary resume file for testing"""
    content = """
    John Doe
    Senior Software Engineer
    
    Experience:
    - 5 years Python development
    - Django, Flask, FastAPI
    - AWS cloud architecture
    - PostgreSQL, MongoDB
    - React, TypeScript
    
    Skills: Python, Django, AWS, PostgreSQL, React, TypeScript
    """
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write(content)
        yield f.name
    
    # Cleanup
    os.unlink(f.name)

@pytest.fixture
def mock_api_responses():
    """Mock API responses for testing"""
    return {
        'job_search': {
            'jobs': [
                {
                    'id': 'job_001',
                    'title': 'Python Developer',
                    'company': 'Tech Corp',
                    'location': 'Remote',
                    'requirements': ['Python', 'Django']
                }
            ],
            'total_found': 1
        },
        'recommendations': {
            'recommendations': [
                {
                    'job_id': 'job_001',
                    'compatibility_score': 0.85,
                    'reasoning': 'Strong skill match',
                    'skill_matches': ['Python', 'Django']
                }
            ]
        },
        'interview_start': {
            'session_id': 'session_123',
            'questions': [
                {
                    'id': 'q1',
                    'text': 'Tell me about Python',
                    'type': 'technical'
                }
            ]
        }
    }

@pytest.fixture
def integration_test_environment(s3_client, dynamodb_resource, sample_user_data, sample_job_data):
    """Complete integration test environment"""
    return {
        's3': s3_client,
        'dynamodb': dynamodb_resource,
        'user_data': sample_user_data,
        'job_data': sample_job_data,
        'config': TEST_CONFIG
    }

# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "aws: mark test as requiring AWS services"
    )
    config.addinivalue_line(
        "markers", "websocket: mark test as requiring WebSocket functionality"
    )

def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically"""
    for item in items:
        # Add integration marker to integration tests
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        
        # Add aws marker to AWS-related tests
        if any(keyword in item.nodeid.lower() for keyword in ["aws", "s3", "dynamodb", "lambda"]):
            item.add_marker(pytest.mark.aws)
        
        # Add websocket marker to WebSocket tests
        if "websocket" in item.nodeid.lower():
            item.add_marker(pytest.mark.websocket)

# Custom assertions
def assert_valid_job_recommendation(recommendation):
    """Assert that a job recommendation has valid structure"""
    required_fields = ['job_id', 'compatibility_score', 'reasoning', 'skill_matches']
    for field in required_fields:
        assert field in recommendation, f"Missing required field: {field}"
    
    assert 0 <= recommendation['compatibility_score'] <= 1, "Compatibility score must be between 0 and 1"
    assert isinstance(recommendation['skill_matches'], list), "Skill matches must be a list"
    assert len(recommendation['reasoning']) > 0, "Reasoning must not be empty"

def assert_valid_interview_session(session):
    """Assert that an interview session has valid structure"""
    required_fields = ['sessionId', 'userId', 'jobId', 'interviewType', 'questions']
    for field in required_fields:
        assert field in session, f"Missing required field: {field}"
    
    assert isinstance(session['questions'], list), "Questions must be a list"
    assert len(session['questions']) > 0, "Session must have at least one question"
    
    for question in session['questions']:
        assert 'id' in question, "Question must have an ID"
        assert 'text' in question, "Question must have text"
        assert 'type' in question, "Question must have a type"

def assert_valid_report(report):
    """Assert that a report has valid structure"""
    required_fields = ['user_id', 'report_type', 'generation_date']
    for field in required_fields:
        assert field in report, f"Missing required field: {field}"
    
    assert report['report_type'] in ['job_match', 'interview_performance', 'comprehensive'], "Invalid report type"
    
    # Validate timestamp format
    try:
        datetime.fromisoformat(report['generation_date'].replace('Z', '+00:00'))
    except ValueError:
        assert False, "Invalid generation_date format"

# Helper functions for tests
def create_test_user_session(dynamodb_resource, user_id, session_data=None):
    """Create a test user session in DynamoDB"""
    if session_data is None:
        session_data = {
            'sessionId': str(uuid.uuid4()),
            'userId': user_id,
            'createdAt': datetime.utcnow().isoformat(),
            'status': 'active'
        }
    
    table = dynamodb_resource['tables']['user_sessions']
    table.put_item(Item=session_data)
    return session_data

def create_test_interview_session(dynamodb_resource, user_id, job_id, session_data=None):
    """Create a test interview session in DynamoDB"""
    if session_data is None:
        session_data = {
            'sessionId': str(uuid.uuid4()),
            'userId': user_id,
            'jobId': job_id,
            'interviewType': 'technical',
            'questions': [
                {
                    'id': 'q1',
                    'text': 'Test question',
                    'type': 'technical'
                }
            ],
            'responses': [],
            'overallScore': 0,
            'sessionTimestamp': datetime.utcnow().isoformat()
        }
    
    table = dynamodb_resource['tables']['interview_sessions']
    table.put_item(Item=session_data)
    return session_data

def upload_test_resume(s3_client, user_id, content=None):
    """Upload a test resume to S3"""
    if content is None:
        content = "Test resume content for user"
    
    resume_key = f'resumes/{user_id}/{uuid.uuid4()}-resume.txt'
    s3_client.put_object(
        Bucket=TEST_CONFIG['resumes_bucket'],
        Key=resume_key,
        Body=content.encode('utf-8'),
        ContentType='text/plain',
        Metadata={
            'userId': user_id,
            'uploadDate': datetime.utcnow().isoformat()
        }
    )
    return resume_key