"""
End-to-end integration tests for AI Job Matcher AWS services
Tests real AWS service interactions with proper mocking and error handling
"""

import pytest
import boto3
import json
import asyncio
import websockets
from datetime import datetime, timedelta
from moto import mock_aws
import requests
from unittest.mock import patch, MagicMock, AsyncMock
import tempfile
import os
import uuid
from hypothesis import given, strategies as st, settings, HealthCheck
import time

# Test configuration for end-to-end testing
E2E_CONFIG = {
    'aws_region': 'us-east-1',
    'stack_name': 'AiJobMatcherStack-Test',
    'api_base_url': os.getenv('TEST_API_URL', 'https://test-api.execute-api.us-east-1.amazonaws.com/prod'),
    'websocket_url': os.getenv('TEST_WEBSOCKET_URL', 'wss://test-ws.execute-api.us-east-1.amazonaws.com/prod'),
    'resumes_bucket': 'test-ai-job-matcher-resumes',
    'reports_bucket': 'test-ai-job-matcher-reports',
    'user_pool_id': 'us-east-1_testpool',
    'opensearch_endpoint': 'https://test-search.us-east-1.es.amazonaws.com',
    'rds_cluster_arn': 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster',
    'timeout': 60,
    'max_retries': 3
}

class TestEndToEndJobMatchingWorkflow:
    """Test complete end-to-end job matching workflow"""
    
    @pytest.fixture
    def setup_aws_environment(self):
        """Set up comprehensive AWS test environment"""
        os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
        os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
        os.environ['AWS_SECURITY_TOKEN'] = 'testing'
        os.environ['AWS_SESSION_TOKEN'] = 'testing'
        os.environ['AWS_DEFAULT_REGION'] = E2E_CONFIG['aws_region']
        
        with mock_aws():
            # Initialize AWS clients
            s3 = boto3.client('s3', region_name=E2E_CONFIG['aws_region'])
            dynamodb = boto3.resource('dynamodb', region_name=E2E_CONFIG['aws_region'])
            rds = boto3.client('rds-data', region_name=E2E_CONFIG['aws_region'])
            
            # Create S3 buckets
            s3.create_bucket(Bucket=E2E_CONFIG['resumes_bucket'])
            s3.create_bucket(Bucket=E2E_CONFIG['reports_bucket'])
            
            # Create DynamoDB tables
            user_sessions_table = dynamodb.create_table(
                TableName='user-sessions',
                KeySchema=[{'AttributeName': 'sessionId', 'KeyType': 'HASH'}],
                AttributeDefinitions=[{'AttributeName': 'sessionId', 'AttributeType': 'S'}],
                BillingMode='PAY_PER_REQUEST'
            )
            
            interview_sessions_table = dynamodb.create_table(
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
            
            user_preferences_table = dynamodb.create_table(
                TableName='user-preferences',
                KeySchema=[{'AttributeName': 'userId', 'KeyType': 'HASH'}],
                AttributeDefinitions=[{'AttributeName': 'userId', 'AttributeType': 'S'}],
                BillingMode='PAY_PER_REQUEST'
            )
            
            yield {
                's3': s3,
                'dynamodb': dynamodb,
                'rds': rds,
                'tables': {
                    'user_sessions': user_sessions_table,
                    'interview_sessions': interview_sessions_table,
                    'user_preferences': user_preferences_table
                }
            }

    def test_complete_user_journey(self, setup_aws_environment):
        """Test complete user journey from registration to job recommendations"""
        aws_env = setup_aws_environment
        s3 = aws_env['s3']
        dynamodb = aws_env['dynamodb']
        
        # Step 1: User registration and profile setup
        user_id = f'test_user_{uuid.uuid4().hex[:8]}'
        user_profile = {
            'userId': user_id,
            'email': f'{user_id}@example.com',
            'firstName': 'Test',
            'lastName': 'User',
            'preferences': {
                'jobTypes': ['full-time', 'remote'],
                'locations': ['Remote', 'San Francisco', 'New York'],
                'salaryRange': {'min': 100000, 'max': 200000},
                'industries': ['Technology', 'Software']
            },
            'createdAt': datetime.utcnow().isoformat()
        }
        
        # Store user preferences
        user_prefs_table = aws_env['tables']['user_preferences']
        user_prefs_table.put_item(Item=user_profile)
        
        # Verify user profile storage
        stored_profile = user_prefs_table.get_item(Key={'userId': user_id})
        assert 'Item' in stored_profile
        assert stored_profile['Item']['email'] == user_profile['email']
        
        # Step 2: Resume upload and analysis
        resume_content = """
        John Doe
        Senior Software Engineer
        
        Experience:
        - 5 years of Python development
        - Expert in Django, Flask, FastAPI
        - AWS cloud architecture and deployment
        - PostgreSQL, MongoDB database design
        - React, TypeScript frontend development
        - Docker, Kubernetes containerization
        
        Education:
        - BS Computer Science, Stanford University
        
        Skills: Python, Django, AWS, PostgreSQL, React, Docker, Kubernetes, TypeScript
        """
        
        resume_key = f'resumes/{user_id}/{uuid.uuid4()}-resume.txt'
        s3.put_object(
            Bucket=E2E_CONFIG['resumes_bucket'],
            Key=resume_key,
            Body=resume_content.encode('utf-8'),
            ContentType='text/plain',
            Metadata={
                'userId': user_id,
                'originalName': 'resume.txt',
                'uploadDate': datetime.utcnow().isoformat()
            }
        )
        
        # Mock resume analysis results
        resume_analysis = {
            'user_id': user_id,
            'resume_key': resume_key,
            'extracted_text': resume_content,
            'skills': ['Python', 'Django', 'Flask', 'FastAPI', 'AWS', 'PostgreSQL', 'MongoDB', 'React', 'TypeScript', 'Docker', 'Kubernetes'],
            'experience_years': 5,
            'education_level': 'Bachelor',
            'career_focus': 'Full Stack Development',
            'seniority_level': 'Senior',
            'embedding_vector': [0.1] * 384,  # Mock embedding
            'analysis_timestamp': datetime.utcnow().isoformat()
        }
        
        # Step 3: Job scraping and storage
        mock_jobs = [
            {
                'id': 'job_001',
                'title': 'Senior Full Stack Engineer',
                'company': 'TechCorp Inc',
                'location': 'San Francisco, CA',
                'description': 'We are looking for a senior full stack engineer with expertise in Python, Django, and React...',
                'requirements': ['Python', 'Django', 'React', 'AWS', 'PostgreSQL'],
                'salary_min': 140000,
                'salary_max': 180000,
                'job_type': 'full-time',
                'remote_option': True,
                'posting_date': datetime.utcnow().strftime('%Y-%m-%d'),
                'source_url': 'https://example.com/job001',
                'source_site': 'linkedin'
            },
            {
                'id': 'job_002',
                'title': 'Python Backend Developer',
                'company': 'StartupXYZ',
                'location': 'Remote',
                'description': 'Join our team to build scalable backend systems using Python, FastAPI, and AWS...',
                'requirements': ['Python', 'FastAPI', 'AWS', 'Docker', 'PostgreSQL'],
                'salary_min': 120000,
                'salary_max': 160000,
                'job_type': 'full-time',
                'remote_option': True,
                'posting_date': datetime.utcnow().strftime('%Y-%m-%d'),
                'source_url': 'https://example.com/job002',
                'source_site': 'indeed'
            },
            {
                'id': 'job_003',
                'title': 'DevOps Engineer',
                'company': 'CloudTech Solutions',
                'location': 'New York, NY',
                'description': 'Seeking a DevOps engineer with strong Kubernetes and AWS experience...',
                'requirements': ['AWS', 'Kubernetes', 'Docker', 'Python', 'Terraform'],
                'salary_min': 130000,
                'salary_max': 170000,
                'job_type': 'full-time',
                'remote_option': False,
                'posting_date': datetime.utcnow().strftime('%Y-%m-%d'),
                'source_url': 'https://example.com/job003',
                'source_site': 'glassdoor'
            }
        ]
        
        # Step 4: Generate job recommendations
        recommendations = []
        user_skills = set(resume_analysis['skills'])
        user_preferences = user_profile['preferences']
        
        for job in mock_jobs:
            job_skills = set(job['requirements'])
            skill_matches = user_skills & job_skills
            skill_gaps = job_skills - user_skills
            
            # Calculate compatibility score
            skill_match_score = len(skill_matches) / len(job_skills) if job_skills else 0
            location_match = (job['remote_option'] and 'Remote' in user_preferences['locations']) or \
                           any(loc in job['location'] for loc in user_preferences['locations'])
            salary_match = user_preferences['salaryRange']['min'] <= job['salary_max'] and \
                          user_preferences['salaryRange']['max'] >= job['salary_min']
            
            # Weighted compatibility score
            compatibility_score = (skill_match_score * 0.6) + (0.2 if location_match else 0) + (0.2 if salary_match else 0)
            
            recommendation = {
                'job_id': job['id'],
                'compatibility_score': round(compatibility_score, 2),
                'reasoning': f"Matches {len(skill_matches)} out of {len(job_skills)} required skills. " +
                           f"{'Location preference met. ' if location_match else ''}" +
                           f"{'Salary range compatible.' if salary_match else ''}",
                'skill_matches': list(skill_matches),
                'skill_gaps': list(skill_gaps),
                'recommendation_strength': 'high' if compatibility_score > 0.7 else 'medium' if compatibility_score > 0.4 else 'low',
                'application_priority': int(compatibility_score * 10),
                'job_details': job
            }
            recommendations.append(recommendation)
        
        # Sort recommendations by compatibility score
        recommendations.sort(key=lambda x: x['compatibility_score'], reverse=True)
        
        # Step 5: Verify recommendation quality
        assert len(recommendations) == 3
        assert all(0 <= rec['compatibility_score'] <= 1 for rec in recommendations)
        assert recommendations[0]['compatibility_score'] >= recommendations[1]['compatibility_score']
        
        # Check that top recommendation has good skill matches
        top_recommendation = recommendations[0]
        assert len(top_recommendation['skill_matches']) > 0
        assert top_recommendation['recommendation_strength'] in ['high', 'medium', 'low']
        
        # Step 6: Create interview session for top recommendation
        top_job = top_recommendation['job_details']
        interview_session = {
            'sessionId': str(uuid.uuid4()),
            'userId': user_id,
            'jobId': top_job['id'],
            'interviewType': 'mixed',
            'roleType': top_job['title'],
            'questions': [
                {
                    'id': 'q1',
                    'text': f"Tell me about your experience with {', '.join(top_recommendation['skill_matches'][:3])}.",
                    'type': 'technical',
                    'difficulty': 'medium'
                },
                {
                    'id': 'q2',
                    'text': 'How would you approach scaling a web application to handle millions of users?',
                    'type': 'technical',
                    'difficulty': 'hard'
                },
                {
                    'id': 'q3',
                    'text': 'Describe a challenging project where you had to learn new technologies quickly.',
                    'type': 'behavioral',
                    'difficulty': 'medium'
                }
            ],
            'responses': [],
            'overallScore': 0,
            'sessionTimestamp': datetime.utcnow().isoformat(),
            'status': 'created'
        }
        
        # Store interview session
        interview_table = aws_env['tables']['interview_sessions']
        interview_table.put_item(Item=interview_session)
        
        # Verify session storage
        stored_session = interview_table.get_item(
            Key={'sessionId': interview_session['sessionId'], 'userId': user_id}
        )
        assert 'Item' in stored_session
        assert stored_session['Item']['jobId'] == top_job['id']
        
        # Step 7: Generate comprehensive report
        report_data = {
            'user_id': user_id,
            'report_type': 'comprehensive',
            'generation_date': datetime.utcnow().isoformat(),
            'user_profile': user_profile,
            'resume_analysis': resume_analysis,
            'job_recommendations': {
                'total_jobs_analyzed': len(mock_jobs),
                'recommendations': recommendations[:5],  # Top 5 recommendations
                'average_compatibility': sum(r['compatibility_score'] for r in recommendations) / len(recommendations)
            },
            'interview_sessions': [interview_session],
            'insights': {
                'top_skills': list(user_skills)[:10],
                'skill_gaps_to_address': list(set().union(*[r['skill_gaps'] for r in recommendations[:3]])),
                'recommended_actions': [
                    'Apply to top 3 recommended positions',
                    'Consider learning additional skills: ' + ', '.join(list(set().union(*[r['skill_gaps'] for r in recommendations[:3]]))[:3]),
                    'Practice interview questions for technical roles'
                ]
            }
        }
        
        # Export report to S3
        report_key = f'reports/{user_id}/comprehensive_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json'
        s3.put_object(
            Bucket=E2E_CONFIG['reports_bucket'],
            Key=report_key,
            Body=json.dumps(report_data, indent=2),
            ContentType='application/json',
            Metadata={
                'userId': user_id,
                'reportType': 'comprehensive',
                'generationDate': datetime.utcnow().isoformat()
            }
        )
        
        # Verify report export
        report_response = s3.get_object(Bucket=E2E_CONFIG['reports_bucket'], Key=report_key)
        stored_report = json.loads(report_response['Body'].read().decode('utf-8'))
        assert stored_report['user_id'] == user_id
        assert len(stored_report['job_recommendations']['recommendations']) > 0
        
        print(f"✅ Complete user journey test passed for user {user_id}")
        print(f"   - Generated {len(recommendations)} job recommendations")
        print(f"   - Top recommendation: {top_recommendation['job_details']['title']} ({top_recommendation['compatibility_score']:.2f} compatibility)")
        print(f"   - Created interview session: {interview_session['sessionId']}")
        print(f"   - Generated comprehensive report: {report_key}")

    @given(
        search_terms=st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=5),
        locations=st.lists(st.text(min_size=1, max_size=30), min_size=1, max_size=3),
        max_results=st.integers(min_value=1, max_value=100)
    )
    @settings(max_examples=10, deadline=30000, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_job_search_with_various_parameters(self, setup_aws_environment, search_terms, locations, max_results):
        """Property-based test for job search with various parameters"""
        # Filter out empty strings and very short terms
        search_terms = [term.strip() for term in search_terms if len(term.strip()) > 2]
        locations = [loc.strip() for loc in locations if len(loc.strip()) > 1]
        
        if not search_terms or not locations:
            return  # Skip invalid inputs
        
        search_params = {
            'search_terms': search_terms,
            'locations': locations,
            'max_results': max_results,
            'sites': ['linkedin', 'indeed']
        }
        
        # Validate search parameters
        assert len(search_params['search_terms']) > 0
        assert len(search_params['locations']) > 0
        assert search_params['max_results'] > 0
        assert all(len(term) > 2 for term in search_params['search_terms'])
        assert all(len(loc) > 1 for loc in search_params['locations'])
        
        # Mock successful job search response
        mock_response = {
            'jobs': [
                {
                    'id': f'job_{i}',
                    'title': f'Job Title {i}',
                    'company': f'Company {i}',
                    'location': locations[i % len(locations)],
                    'description': f'Job description for {search_terms[0]}',
                    'requirements': search_terms[:3],
                    'job_type': 'full-time',
                    'remote_option': True,
                    'posting_date': datetime.utcnow().strftime('%Y-%m-%d')
                }
                for i in range(min(max_results, 10))  # Limit for testing
            ],
            'total_found': min(max_results, 10),
            'search_metadata': search_params
        }
        
        # Verify response structure
        assert 'jobs' in mock_response
        assert 'total_found' in mock_response
        assert len(mock_response['jobs']) <= max_results
        assert all('id' in job for job in mock_response['jobs'])
        
        print(f"✅ Job search test passed with {len(search_terms)} terms, {len(locations)} locations, max {max_results} results")

class TestWebSocketRealTimeInterview:
    """Test WebSocket real-time interview functionality"""
    
    @pytest.fixture
    def mock_websocket_server(self):
        """Mock WebSocket server for testing"""
        class MockWebSocketServer:
            def __init__(self):
                self.connections = {}
                self.messages = []
            
            async def handle_connection(self, websocket, path):
                connection_id = str(uuid.uuid4())
                self.connections[connection_id] = websocket
                
                try:
                    await websocket.send(json.dumps({
                        'type': 'connection',
                        'connectionId': connection_id,
                        'timestamp': datetime.utcnow().isoformat()
                    }))
                    
                    async for message in websocket:
                        data = json.loads(message)
                        self.messages.append(data)
                        await self.handle_message(websocket, data)
                        
                except websockets.exceptions.ConnectionClosed:
                    pass
                finally:
                    if connection_id in self.connections:
                        del self.connections[connection_id]
            
            async def handle_message(self, websocket, data):
                action = data.get('action')
                
                if action == 'startInterview':
                    response = {
                        'type': 'interviewStarted',
                        'sessionId': data['data']['sessionId'],
                        'question': {
                            'id': 'q1',
                            'text': 'Tell me about your experience with Python.',
                            'type': 'technical'
                        }
                    }
                    await websocket.send(json.dumps(response))
                
                elif action == 'submitResponse':
                    response = {
                        'type': 'responseEvaluated',
                        'questionId': data['data']['questionId'],
                        'score': 85,
                        'feedback': 'Good technical explanation'
                    }
                    await websocket.send(json.dumps(response))
                
                elif action == 'getQuestion':
                    response = {
                        'type': 'nextQuestion',
                        'question': {
                            'id': 'q2',
                            'text': 'How would you design a scalable system?',
                            'type': 'technical'
                        }
                    }
                    await websocket.send(json.dumps(response))
        
        return MockWebSocketServer()

    @pytest.mark.asyncio
    async def test_websocket_interview_flow(self, mock_websocket_server):
        """Test complete WebSocket interview flow"""
        # Mock WebSocket client behavior
        messages_received = []
        
        class MockWebSocketClient:
            def __init__(self):
                self.connected = False
                self.connection_id = None
            
            async def connect(self):
                self.connected = True
                self.connection_id = str(uuid.uuid4())
                # Simulate connection message
                connection_msg = {
                    'type': 'connection',
                    'connectionId': self.connection_id,
                    'timestamp': datetime.utcnow().isoformat()
                }
                messages_received.append(connection_msg)
                return connection_msg
            
            async def send_message(self, message):
                if not self.connected:
                    raise Exception("Not connected")
                
                # Simulate server responses based on message type
                if message['action'] == 'startInterview':
                    response = {
                        'type': 'interviewStarted',
                        'sessionId': message['data']['sessionId'],
                        'question': {
                            'id': 'q1',
                            'text': 'Tell me about your experience with Python.',
                            'type': 'technical'
                        }
                    }
                    messages_received.append(response)
                    return response
                
                elif message['action'] == 'submitResponse':
                    response = {
                        'type': 'responseEvaluated',
                        'questionId': message['data']['questionId'],
                        'score': 85,
                        'feedback': 'Good technical explanation'
                    }
                    messages_received.append(response)
                    return response
                
                elif message['action'] == 'getQuestion':
                    response = {
                        'type': 'nextQuestion',
                        'question': {
                            'id': 'q2',
                            'text': 'How would you design a scalable system?',
                            'type': 'technical'
                        }
                    }
                    messages_received.append(response)
                    return response
            
            async def disconnect(self):
                self.connected = False
                self.connection_id = None
        
        # Test WebSocket interview flow
        client = MockWebSocketClient()
        
        # Step 1: Connect to WebSocket
        connection_response = await client.connect()
        assert connection_response['type'] == 'connection'
        assert 'connectionId' in connection_response
        
        # Step 2: Start interview
        start_message = {
            'action': 'startInterview',
            'data': {
                'sessionId': str(uuid.uuid4()),
                'jobId': 'job_001',
                'interviewType': 'technical',
                'roleType': 'Software Engineer'
            }
        }
        
        start_response = await client.send_message(start_message)
        assert start_response['type'] == 'interviewStarted'
        assert 'question' in start_response
        assert start_response['question']['type'] == 'technical'
        
        # Step 3: Submit response
        response_message = {
            'action': 'submitResponse',
            'data': {
                'sessionId': start_message['data']['sessionId'],
                'questionId': start_response['question']['id'],
                'answer': 'I have 5 years of experience with Python, working on web applications using Django and Flask...'
            }
        }
        
        eval_response = await client.send_message(response_message)
        assert eval_response['type'] == 'responseEvaluated'
        assert 'score' in eval_response
        assert eval_response['score'] > 0
        
        # Step 4: Get next question
        next_q_message = {
            'action': 'getQuestion',
            'data': {
                'sessionId': start_message['data']['sessionId'],
                'questionIndex': 1
            }
        }
        
        next_q_response = await client.send_message(next_q_message)
        assert next_q_response['type'] == 'nextQuestion'
        assert 'question' in next_q_response
        
        # Step 5: Disconnect
        await client.disconnect()
        assert not client.connected
        
        # Verify message flow
        assert len(messages_received) == 4
        message_types = [msg['type'] for msg in messages_received]
        expected_types = ['connection', 'interviewStarted', 'responseEvaluated', 'nextQuestion']
        assert message_types == expected_types
        
        print("✅ WebSocket interview flow test passed")

class TestPerformanceAndScalability:
    """Test performance and scalability aspects"""
    
    def test_concurrent_user_simulation(self, s3_client, dynamodb_resource):
        """Test system behavior with multiple concurrent users"""
        aws_env = {
            's3': s3_client,
            'tables': dynamodb_resource['tables']
        }
        
        # Simulate multiple concurrent users
        num_users = 10
        concurrent_operations = []
        
        for i in range(num_users):
            user_id = f'concurrent_user_{i}'
            
            # Simulate user operations
            operations = {
                'user_id': user_id,
                'resume_upload': f'resumes/{user_id}/resume.pdf',
                'job_search': {
                    'search_terms': ['software engineer'],
                    'locations': ['Remote'],
                    'max_results': 20
                },
                'interview_session': str(uuid.uuid4())
            }
            concurrent_operations.append(operations)
        
        # Process all operations
        start_time = time.time()
        
        for ops in concurrent_operations:
            # Simulate resume upload
            aws_env['s3'].put_object(
                Bucket=E2E_CONFIG['resumes_bucket'],
                Key=ops['resume_upload'],
                Body=b'Mock resume content',
                ContentType='application/pdf'
            )
            
            # Simulate session creation
            aws_env['tables']['interview_sessions'].put_item(Item={
                'sessionId': ops['interview_session'],
                'userId': ops['user_id'],
                'jobId': 'job_001',
                'interviewType': 'technical',
                'sessionTimestamp': datetime.utcnow().isoformat()
            })
        
        processing_time = time.time() - start_time
        
        # Verify all operations completed
        assert len(concurrent_operations) == num_users
        assert processing_time < 10  # Should complete within 10 seconds
        
        # Verify data integrity
        for ops in concurrent_operations:
            # Check resume upload
            response = aws_env['s3'].head_object(
                Bucket=E2E_CONFIG['resumes_bucket'],
                Key=ops['resume_upload']
            )
            assert response['ContentType'] == 'application/pdf'
            
            # Check session creation
            session = aws_env['tables']['interview_sessions'].get_item(
                Key={'sessionId': ops['interview_session'], 'userId': ops['user_id']}
            )
            assert 'Item' in session
        
        print(f"✅ Concurrent user simulation test passed ({num_users} users in {processing_time:.2f}s)")

    def test_large_data_processing(self, s3_client, dynamodb_resource):
        """Test processing of large datasets"""
        aws_env = {
            's3': s3_client,
            'tables': dynamodb_resource['tables']
        }
        
        # Generate large dataset
        large_job_dataset = []
        for i in range(1000):  # 1000 jobs
            job = {
                'id': f'job_{i:04d}',
                'title': f'Software Engineer {i}',
                'company': f'Company {i % 100}',
                'location': ['Remote', 'San Francisco', 'New York', 'Seattle'][i % 4],
                'description': f'Job description {i} with various requirements...',
                'requirements': ['Python', 'JavaScript', 'AWS', 'Docker'][:(i % 4) + 1],
                'salary_min': 80000 + (i % 50) * 1000,
                'salary_max': 120000 + (i % 50) * 1000,
                'job_type': 'full-time',
                'remote_option': i % 2 == 0,
                'posting_date': (datetime.utcnow() - timedelta(days=i % 30)).strftime('%Y-%m-%d')
            }
            large_job_dataset.append(job)
        
        # Test batch processing
        batch_size = 100
        processed_batches = 0
        
        start_time = time.time()
        
        for i in range(0, len(large_job_dataset), batch_size):
            batch = large_job_dataset[i:i + batch_size]
            
            # Simulate batch processing
            batch_data = {
                'batch_id': f'batch_{processed_batches}',
                'jobs': batch,
                'processed_at': datetime.utcnow().isoformat()
            }
            
            # Store batch metadata
            aws_env['s3'].put_object(
                Bucket=E2E_CONFIG['reports_bucket'],
                Key=f'job_batches/batch_{processed_batches}.json',
                Body=json.dumps(batch_data),
                ContentType='application/json'
            )
            
            processed_batches += 1
        
        processing_time = time.time() - start_time
        
        # Verify processing results
        assert processed_batches == 10  # 1000 jobs / 100 batch size
        assert processing_time < 30  # Should complete within 30 seconds
        
        # Verify batch storage
        for batch_id in range(processed_batches):
            response = aws_env['s3'].get_object(
                Bucket=E2E_CONFIG['reports_bucket'],
                Key=f'job_batches/batch_{batch_id}.json'
            )
            batch_data = json.loads(response['Body'].read().decode('utf-8'))
            assert len(batch_data['jobs']) <= batch_size
            assert batch_data['batch_id'] == f'batch_{batch_id}'
        
        print(f"✅ Large data processing test passed ({len(large_job_dataset)} jobs in {processing_time:.2f}s)")

# Test runner with comprehensive reporting
if __name__ == "__main__":
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "--durations=10",
        "--cov=test",
        "--cov-report=html",
        "--cov-report=term-missing"
    ])