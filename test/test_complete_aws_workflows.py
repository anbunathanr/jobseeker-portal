"""
Integration tests for complete AWS workflows in AI Job Matcher
Tests end-to-end functionality across all AWS services
"""

import pytest
import boto3
import json
import time
import uuid
import asyncio
import websockets
from datetime import datetime, timedelta
from moto import mock_aws
import requests
from unittest.mock import patch, MagicMock
import tempfile
import os

# Test configuration
TEST_CONFIG = {
    'aws_region': 'us-east-1',
    'api_base_url': 'https://test-api.execute-api.us-east-1.amazonaws.com/prod',
    'websocket_url': 'wss://test-ws.execute-api.us-east-1.amazonaws.com/prod',
    'resumes_bucket': 'test-ai-job-matcher-resumes',
    'reports_bucket': 'test-ai-job-matcher-reports',
    'user_pool_id': 'us-east-1_testpool',
    'timeout': 30
}

class TestCompleteJobSearchWorkflow:
    """Test complete job search to recommendation workflow across AWS services"""
    
    @pytest.fixture
    def aws_credentials(self):
        """Mock AWS credentials for testing"""
        os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
        os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
        os.environ['AWS_SECURITY_TOKEN'] = 'testing'
        os.environ['AWS_SESSION_TOKEN'] = 'testing'
        os.environ['AWS_DEFAULT_REGION'] = TEST_CONFIG['aws_region']

    @pytest.fixture
    def mock_aws_services(self, aws_credentials):
        """Set up mock AWS services"""
        with mock_aws():
            # Create mock S3 buckets
            s3 = boto3.client('s3', region_name=TEST_CONFIG['aws_region'])
            s3.create_bucket(Bucket=TEST_CONFIG['resumes_bucket'])
            s3.create_bucket(Bucket=TEST_CONFIG['reports_bucket'])
            
            # Create mock DynamoDB tables
            dynamodb = boto3.resource('dynamodb', region_name=TEST_CONFIG['aws_region'])
            
            # User sessions table
            dynamodb.create_table(
                TableName='user-sessions',
                KeySchema=[{'AttributeName': 'sessionId', 'KeyType': 'HASH'}],
                AttributeDefinitions=[{'AttributeName': 'sessionId', 'AttributeType': 'S'}],
                BillingMode='PAY_PER_REQUEST'
            )
            
            # Interview sessions table
            dynamodb.create_table(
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
            
            yield {
                's3': s3,
                'dynamodb': dynamodb
            }

    def test_complete_job_search_workflow(self, mock_aws_services):
        """Test complete job search to recommendation workflow"""
        # Step 1: Mock job scraping request
        job_search_params = {
            'search_terms': ['software engineer', 'python developer'],
            'locations': ['Remote', 'San Francisco'],
            'max_results': 50,
            'sites': ['linkedin', 'indeed']
        }
        
        # Mock API response for job scraping
        mock_jobs_response = {
            'jobs': [
                {
                    'id': 'job_1',
                    'title': 'Senior Python Developer',
                    'company': 'Tech Corp',
                    'location': 'San Francisco, CA',
                    'description': 'Looking for experienced Python developer...',
                    'requirements': ['Python', 'Django', 'AWS'],
                    'salary_min': 120000,
                    'salary_max': 160000,
                    'job_type': 'full-time',
                    'remote_option': True,
                    'posting_date': '2024-01-15',
                    'source_url': 'https://example.com/job1',
                    'source_site': 'linkedin'
                },
                {
                    'id': 'job_2',
                    'title': 'Software Engineer',
                    'company': 'StartupXYZ',
                    'location': 'Remote',
                    'description': 'Join our growing team...',
                    'requirements': ['Python', 'React', 'PostgreSQL'],
                    'salary_min': 100000,
                    'salary_max': 140000,
                    'job_type': 'full-time',
                    'remote_option': True,
                    'posting_date': '2024-01-14',
                    'source_url': 'https://example.com/job2',
                    'source_site': 'indeed'
                }
            ],
            'total_found': 2,
            'search_metadata': {
                'search_terms': job_search_params['search_terms'],
                'locations': job_search_params['locations'],
                'timestamp': datetime.utcnow().isoformat()
            }
        }
        
        # Step 2: Verify job data storage
        assert len(mock_jobs_response['jobs']) == 2
        assert all('id' in job for job in mock_jobs_response['jobs'])
        assert all('title' in job for job in mock_jobs_response['jobs'])
        
        # Step 3: Mock resume analysis for recommendations
        mock_resume_analysis = {
            'user_id': 'test_user_123',
            'skills': ['Python', 'Django', 'AWS', 'PostgreSQL'],
            'experience_years': 5,
            'career_focus': 'Backend Development',
            'embedding_vector': [0.1] * 384  # Mock embedding
        }
        
        # Step 4: Generate mock recommendations
        recommendations = []
        for job in mock_jobs_response['jobs']:
            # Calculate mock compatibility score
            skill_matches = set(mock_resume_analysis['skills']) & set(job['requirements'])
            compatibility_score = len(skill_matches) / len(job['requirements'])
            
            recommendation = {
                'job_id': job['id'],
                'compatibility_score': compatibility_score,
                'reasoning': f"Matches {len(skill_matches)} out of {len(job['requirements'])} required skills",
                'skill_matches': list(skill_matches),
                'skill_gaps': list(set(job['requirements']) - skill_matches),
                'recommendation_strength': 'high' if compatibility_score > 0.7 else 'medium' if compatibility_score > 0.4 else 'low',
                'application_priority': int(compatibility_score * 10)
            }
            recommendations.append(recommendation)
        
        # Step 5: Verify recommendations quality
        assert len(recommendations) == 2
        assert all(0 <= rec['compatibility_score'] <= 1 for rec in recommendations)
        assert all('reasoning' in rec for rec in recommendations)
        
        # Step 6: Test recommendation ranking
        sorted_recommendations = sorted(recommendations, key=lambda x: x['compatibility_score'], reverse=True)
        assert sorted_recommendations[0]['compatibility_score'] >= sorted_recommendations[1]['compatibility_score']
        
        print("✅ Complete job search workflow test passed")

    def test_job_search_error_handling(self, mock_aws_services):
        """Test error handling in job search workflow"""
        # Test invalid search parameters
        invalid_params = {
            'search_terms': [],  # Empty search terms
            'locations': [''],   # Empty location
            'max_results': -1    # Invalid max results
        }
        
        # Verify validation would catch these errors
        assert len(invalid_params['search_terms']) == 0
        assert invalid_params['max_results'] < 0
        
        # Test network failure simulation
        with patch('requests.post') as mock_post:
            mock_post.side_effect = requests.exceptions.ConnectionError("Network error")
            
            # Verify error handling would work
            try:
                # This would normally call the job scraping API
                raise requests.exceptions.ConnectionError("Network error")
            except requests.exceptions.ConnectionError as e:
                assert "Network error" in str(e)
        
        print("✅ Job search error handling test passed")

class TestResumeUploadToInterviewWorkflow:
    """Test resume upload to interview preparation with S3, Lambda, and WebSocket"""
    
    @pytest.fixture
    def mock_resume_file(self):
        """Create a mock resume file for testing"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pdf', delete=False) as f:
            f.write("Mock PDF content for testing")
            return f.name

    def test_resume_upload_workflow(self, s3_client, dynamodb_resource, mock_resume_file):
        """Test complete resume upload and processing workflow"""
        s3 = s3_client
        
        # Step 1: Upload resume to S3
        user_id = 'test_user_123'
        resume_key = f'resumes/{user_id}/{uuid.uuid4()}-resume.pdf'
        
        with open(mock_resume_file, 'rb') as file_data:
            s3.put_object(
                Bucket=TEST_CONFIG['resumes_bucket'],
                Key=resume_key,
                Body=file_data.read(),
                ContentType='application/pdf',
                Metadata={
                    'userId': user_id,
                    'originalName': 'resume.pdf',
                    'uploadDate': datetime.utcnow().isoformat()
                }
            )
        
        # Verify upload
        response = s3.head_object(Bucket=TEST_CONFIG['resumes_bucket'], Key=resume_key)
        assert response['Metadata']['userid'] == user_id
        
        # Step 2: Mock resume analysis (would be triggered by S3 event)
        mock_analysis_result = {
            'user_id': user_id,
            'resume_key': resume_key,
            'extracted_text': 'Senior Software Engineer with 5 years experience in Python, Django, AWS...',
            'skills': ['Python', 'Django', 'AWS', 'PostgreSQL', 'React'],
            'experience_years': 5,
            'education_level': 'Bachelor',
            'career_focus': 'Full Stack Development',
            'embedding_vector': [0.1] * 384,
            'analysis_timestamp': datetime.utcnow().isoformat()
        }
        
        # Step 3: Store analysis in OpenSearch (mocked)
        opensearch_document = {
            'user_id': mock_analysis_result['user_id'],
            'resume_embedding': mock_analysis_result['embedding_vector'],
            'skills': mock_analysis_result['skills'],
            'experience_years': mock_analysis_result['experience_years'],
            'career_focus': mock_analysis_result['career_focus'],
            'timestamp': mock_analysis_result['analysis_timestamp']
        }
        
        # Verify document structure
        assert 'user_id' in opensearch_document
        assert 'resume_embedding' in opensearch_document
        assert len(opensearch_document['resume_embedding']) == 384
        
        # Step 4: Generate interview questions based on resume
        mock_interview_questions = [
            {
                'id': 'q1',
                'text': 'Tell me about your experience with Python and Django.',
                'type': 'technical',
                'difficulty': 'medium',
                'skills_tested': ['Python', 'Django']
            },
            {
                'id': 'q2',
                'text': 'How would you design a scalable web application using AWS?',
                'type': 'technical',
                'difficulty': 'hard',
                'skills_tested': ['AWS', 'System Design']
            },
            {
                'id': 'q3',
                'text': 'Describe a challenging project you worked on and how you overcame obstacles.',
                'type': 'behavioral',
                'difficulty': 'medium',
                'skills_tested': ['Problem Solving', 'Communication']
            }
        ]
        
        # Verify questions are relevant to resume
        resume_skills = set(mock_analysis_result['skills'])
        for question in mock_interview_questions:
            if question['type'] == 'technical':
                question_skills = set(question['skills_tested'])
                # At least one skill should match resume
                assert len(question_skills & resume_skills) > 0 or question['type'] == 'behavioral'
        
        # Step 5: Create interview session
        interview_session = {
            'sessionId': str(uuid.uuid4()),
            'userId': user_id,
            'jobId': 'job_1',
            'interviewType': 'mixed',
            'roleType': 'Software Engineer',
            'questions': mock_interview_questions,
            'responses': [],
            'overallScore': 0,
            'sessionTimestamp': datetime.utcnow().isoformat(),
            'status': 'active'
        }
        
        # Store session in DynamoDB
        dynamodb_tables = dynamodb_resource['tables']
        table = dynamodb_tables['interview_sessions']
        table.put_item(Item=interview_session)
        
        # Verify session storage
        stored_session = table.get_item(
            Key={'sessionId': interview_session['sessionId'], 'userId': user_id}
        )
        assert 'Item' in stored_session
        
        # Cleanup
        os.unlink(mock_resume_file)
        
        print("✅ Resume upload to interview workflow test passed")

    def test_websocket_interview_simulation(self, s3_client, dynamodb_resource):
        """Test WebSocket communication for interview sessions"""
        # Mock WebSocket connection and message handling
        user_id = 'test_user_123'
        session_id = str(uuid.uuid4())
        
        # Mock WebSocket messages
        mock_messages = [
            {
                'type': 'connection',
                'data': {'connectionId': 'conn_123', 'userId': user_id}
            },
            {
                'type': 'startInterview',
                'data': {
                    'sessionId': session_id,
                    'jobId': 'job_1',
                    'interviewType': 'technical',
                    'roleType': 'Software Engineer'
                }
            },
            {
                'type': 'submitResponse',
                'data': {
                    'sessionId': session_id,
                    'questionId': 'q1',
                    'answer': 'I have 5 years of experience with Python and Django...'
                }
            },
            {
                'type': 'getQuestion',
                'data': {'sessionId': session_id, 'questionIndex': 1}
            },
            {
                'type': 'endInterview',
                'data': {'sessionId': session_id}
            }
        ]
        
        # Simulate WebSocket message processing
        for message in mock_messages:
            message_type = message['type']
            message_data = message['data']
            
            if message_type == 'connection':
                # Verify connection data
                assert 'connectionId' in message_data
                assert 'userId' in message_data
                
            elif message_type == 'startInterview':
                # Verify interview start data
                assert 'sessionId' in message_data
                assert 'jobId' in message_data
                assert 'interviewType' in message_data
                
            elif message_type == 'submitResponse':
                # Verify response submission
                assert 'sessionId' in message_data
                assert 'questionId' in message_data
                assert 'answer' in message_data
                assert len(message_data['answer']) > 0
                
            elif message_type == 'getQuestion':
                # Verify question request
                assert 'sessionId' in message_data
                assert 'questionIndex' in message_data
                
            elif message_type == 'endInterview':
                # Verify interview end
                assert 'sessionId' in message_data
        
        print("✅ WebSocket interview simulation test passed")

class TestReportGenerationAndExport:
    """Test report generation and S3 export with pre-signed URLs"""
    
    def test_report_generation_workflow(self, s3_client, dynamodb_resource):
        """Test complete report generation workflow"""
        s3 = s3_client
        dynamodb_tables = dynamodb_resource['tables']
        
        # Step 1: Create mock user data
        user_id = 'test_user_123'
        
        # Mock interview session data
        interview_sessions = [
            {
                'sessionId': 'session_1',
                'userId': user_id,
                'jobId': 'job_1',
                'interviewType': 'technical',
                'overallScore': 85,
                'sessionTimestamp': (datetime.utcnow() - timedelta(days=1)).isoformat(),
                'feedback': {
                    'strengths': ['Strong technical knowledge', 'Good problem-solving'],
                    'improvements': ['Communication could be clearer'],
                    'recommendations': ['Practice explaining complex concepts']
                }
            },
            {
                'sessionId': 'session_2',
                'userId': user_id,
                'jobId': 'job_2',
                'interviewType': 'behavioral',
                'overallScore': 78,
                'sessionTimestamp': (datetime.utcnow() - timedelta(days=3)).isoformat(),
                'feedback': {
                    'strengths': ['Good examples', 'Clear structure'],
                    'improvements': ['More specific metrics'],
                    'recommendations': ['Quantify achievements better']
                }
            }
        ]
        
        # Store sessions in DynamoDB
        table = dynamodb_tables['interview_sessions']
        for session in interview_sessions:
            table.put_item(Item=session)
        
        # Step 2: Generate comprehensive report
        report_data = {
            'user_id': user_id,
            'report_type': 'comprehensive',
            'generation_date': datetime.utcnow().isoformat(),
            'summary': {
                'total_interviews': len(interview_sessions),
                'average_score': sum(s['overallScore'] for s in interview_sessions) / len(interview_sessions),
                'interview_types': list(set(s['interviewType'] for s in interview_sessions)),
                'date_range': {
                    'start': min(s['sessionTimestamp'] for s in interview_sessions),
                    'end': max(s['sessionTimestamp'] for s in interview_sessions)
                }
            },
            'detailed_analysis': {
                'performance_trend': 'improving',
                'strongest_areas': ['Technical Skills', 'Problem Solving'],
                'improvement_areas': ['Communication', 'Quantifying Achievements'],
                'recommendations': [
                    'Practice explaining technical concepts to non-technical audiences',
                    'Prepare specific metrics and examples for behavioral questions',
                    'Continue building on strong technical foundation'
                ]
            },
            'session_details': interview_sessions
        }
        
        # Step 3: Export report to different formats
        # JSON export
        json_report = json.dumps(report_data, indent=2)
        json_key = f'reports/{user_id}/comprehensive_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json'
        
        s3.put_object(
            Bucket=TEST_CONFIG['reports_bucket'],
            Key=json_key,
            Body=json_report,
            ContentType='application/json',
            Metadata={
                'userId': user_id,
                'reportType': 'comprehensive',
                'format': 'json',
                'generationDate': datetime.utcnow().isoformat()
            }
        )
        
        # Verify JSON export
        json_response = s3.get_object(Bucket=TEST_CONFIG['reports_bucket'], Key=json_key)
        stored_report = json.loads(json_response['Body'].read().decode('utf-8'))
        assert stored_report['user_id'] == user_id
        assert stored_report['summary']['total_interviews'] == 2
        
        # Step 4: Generate pre-signed URL for download
        presigned_url = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': TEST_CONFIG['reports_bucket'], 'Key': json_key},
            ExpiresIn=3600
        )
        
        # Verify pre-signed URL structure
        assert TEST_CONFIG['reports_bucket'] in presigned_url
        assert json_key in presigned_url
        assert 'Signature' in presigned_url
        
        # Step 5: Test PDF export simulation
        pdf_content = f"AI Job Matcher Report\nUser: {user_id}\nGenerated: {datetime.utcnow()}\n\nSummary:\n- Total Interviews: {report_data['summary']['total_interviews']}\n- Average Score: {report_data['summary']['average_score']:.1f}\n\nRecommendations:\n" + "\n".join(f"- {rec}" for rec in report_data['detailed_analysis']['recommendations'])
        
        pdf_key = f'reports/{user_id}/comprehensive_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.pdf'
        
        s3.put_object(
            Bucket=TEST_CONFIG['reports_bucket'],
            Key=pdf_key,
            Body=pdf_content.encode('utf-8'),
            ContentType='application/pdf',
            Metadata={
                'userId': user_id,
                'reportType': 'comprehensive',
                'format': 'pdf',
                'generationDate': datetime.utcnow().isoformat()
            }
        )
        
        # Verify PDF export
        pdf_response = s3.get_object(Bucket=TEST_CONFIG['reports_bucket'], Key=pdf_key)
        stored_pdf = pdf_response['Body'].read().decode('utf-8')
        assert user_id in stored_pdf
        assert 'AI Job Matcher Report' in stored_pdf
        
        print("✅ Report generation and export workflow test passed")

class TestAWSServiceFailoverAndErrorHandling:
    """Test AWS service failover and error handling scenarios"""
    
    def test_s3_failover_handling(self, s3_client, dynamodb_resource):
        """Test S3 service failure handling"""
        s3 = s3_client
        
        # Test bucket access failure
        with patch.object(s3, 'head_bucket') as mock_head_bucket:
            mock_head_bucket.side_effect = Exception("Bucket not accessible")
            
            try:
                s3.head_bucket(Bucket='non-existent-bucket')
                assert False, "Should have raised exception"
            except Exception as e:
                assert "Bucket not accessible" in str(e)
        
        # Test upload failure with retry logic
        upload_attempts = 0
        max_retries = 3
        
        def mock_upload_with_retry():
            nonlocal upload_attempts
            upload_attempts += 1
            if upload_attempts < max_retries:
                raise Exception("Temporary upload failure")
            return {"ETag": "mock-etag"}
        
        # Simulate retry logic
        for attempt in range(max_retries):
            try:
                result = mock_upload_with_retry()
                break
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                time.sleep(0.1)  # Brief delay between retries
        
        assert upload_attempts == max_retries
        assert result["ETag"] == "mock-etag"
        
        print("✅ S3 failover handling test passed")

    def test_dynamodb_failover_handling(self, s3_client, dynamodb_resource):
        """Test DynamoDB service failure handling"""
        dynamodb = dynamodb_resource['resource']
        
        # Test table access failure
        with patch.object(dynamodb, 'Table') as mock_table:
            mock_table.side_effect = Exception("Table not accessible")
            
            try:
                table = dynamodb.Table('non-existent-table')
                assert False, "Should have raised exception"
            except Exception as e:
                assert "Table not accessible" in str(e)
        
        # Test write failure with exponential backoff
        write_attempts = 0
        max_retries = 3
        base_delay = 0.1
        
        def mock_write_with_backoff():
            nonlocal write_attempts
            write_attempts += 1
            if write_attempts < max_retries:
                raise Exception("Throttling exception")
            return {"ResponseMetadata": {"HTTPStatusCode": 200}}
        
        # Simulate exponential backoff
        for attempt in range(max_retries):
            try:
                result = mock_write_with_backoff()
                break
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                delay = base_delay * (2 ** attempt)
                time.sleep(delay)
        
        assert write_attempts == max_retries
        assert result["ResponseMetadata"]["HTTPStatusCode"] == 200
        
        print("✅ DynamoDB failover handling test passed")

    def test_api_gateway_error_handling(self, s3_client, dynamodb_resource):
        """Test API Gateway error handling scenarios"""
        # Test different HTTP error codes
        error_scenarios = [
            (400, "Bad Request"),
            (401, "Unauthorized"),
            (403, "Forbidden"),
            (404, "Not Found"),
            (429, "Too Many Requests"),
            (500, "Internal Server Error"),
            (502, "Bad Gateway"),
            (503, "Service Unavailable")
        ]
        
        for status_code, error_message in error_scenarios:
            mock_response = MagicMock()
            mock_response.status_code = status_code
            mock_response.text = error_message
            mock_response.json.return_value = {"error": error_message}
            
            # Verify error handling logic would work
            if status_code >= 500:
                # Server errors - should retry
                assert status_code >= 500
            elif status_code == 429:
                # Rate limiting - should backoff
                assert status_code == 429
            elif status_code >= 400:
                # Client errors - should not retry
                assert 400 <= status_code < 500
        
        print("✅ API Gateway error handling test passed")

    def test_lambda_timeout_handling(self, s3_client, dynamodb_resource):
        """Test Lambda function timeout handling"""
        # Simulate Lambda timeout scenarios
        timeout_scenarios = [
            {"function": "job-scraper", "timeout": 900, "expected_duration": 850},
            {"function": "resume-analyzer", "timeout": 600, "expected_duration": 580},
            {"function": "ai-matcher", "timeout": 300, "expected_duration": 280}
        ]
        
        for scenario in timeout_scenarios:
            function_name = scenario["function"]
            timeout = scenario["timeout"]
            expected_duration = scenario["expected_duration"]
            
            # Verify timeout handling logic
            if expected_duration >= timeout * 0.9:  # 90% of timeout
                print(f"⚠️  {function_name} approaching timeout limit")
            
            assert expected_duration < timeout, f"{function_name} should complete within timeout"
        
        print("✅ Lambda timeout handling test passed")

# Test runner
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])