import json
import pytest
import sys
import os
from unittest.mock import patch, MagicMock

# Add lambda functions to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lambda-functions', 'job-scraper'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lambda-functions', 'ai-matcher'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lambda-functions', 'interview-simulator'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lambda-functions', 'report-generator'))

# Import Lambda functions
try:
    import lambda_function as job_scraper
except ImportError:
    job_scraper = None

try:
    import lambda_function as ai_matcher
except ImportError:
    ai_matcher = None

try:
    import lambda_function as interview_simulator
except ImportError:
    interview_simulator = None

try:
    import lambda_function as report_generator
except ImportError:
    report_generator = None

class TestJobScraperAPIIntegration:
    """Test Job Scraper Lambda API Gateway integration"""
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_api_gateway_event_handling(self):
        """Test API Gateway event parsing and routing"""
        # Mock API Gateway event
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': json.dumps({
                'search_terms': ['software engineer'],
                'locations': ['San Francisco'],
                'max_results': 10
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            },
            'queryStringParameters': None
        }
        
        context = MagicMock()
        
        with patch('lambda_function.scrape_jobs_from_sites') as mock_scrape, \
             patch('lambda_function.store_to_rds') as mock_store, \
             patch('lambda_function.publish_to_eventbridge') as mock_publish:
            
            mock_scrape.return_value = MagicMock()
            mock_scrape.return_value.empty = False
            mock_scrape.return_value.__len__ = lambda x: 5
            mock_store.return_value = True
            mock_publish.return_value = True
            
            response = job_scraper.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            assert 'application/json' in response['headers']['Content-Type']
            assert 'Access-Control-Allow-Origin' in response['headers']
            
            body = json.loads(response['body'])
            assert 'message' in body
            assert 'jobs_count' in body
            assert 'user_id' in body
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_invalid_json_handling(self):
        """Test handling of invalid JSON in request body"""
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': 'invalid json',
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        response = job_scraper.lambda_handler(event, context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert body['error'] == 'Bad Request'
        assert 'Invalid JSON' in body['message']
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_missing_required_fields(self):
        """Test validation of required fields"""
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': json.dumps({
                'locations': ['San Francisco']
                # Missing search_terms
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        response = job_scraper.lambda_handler(event, context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert 'search_terms' in body['message']
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_cors_headers(self):
        """Test CORS headers are properly set"""
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': json.dumps({
                'search_terms': ['developer'],
                'locations': ['Remote']
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch('lambda_function.scrape_jobs_from_sites') as mock_scrape, \
             patch('lambda_function.store_to_rds') as mock_store, \
             patch('lambda_function.publish_to_eventbridge') as mock_publish:
            
            mock_scrape.return_value = MagicMock()
            mock_scrape.return_value.empty = False
            mock_scrape.return_value.__len__ = lambda x: 3
            mock_store.return_value = True
            mock_publish.return_value = True
            
            response = job_scraper.lambda_handler(event, context)
            
            headers = response['headers']
            assert headers['Access-Control-Allow-Origin'] == '*'
            assert 'Access-Control-Allow-Headers' in headers
            assert 'Access-Control-Allow-Methods' in headers


class TestAIMatcherAPIIntegration:
    """Test AI Matcher Lambda API Gateway integration"""
    
    @pytest.mark.skipif(ai_matcher is None, reason="AI matcher module not available")
    def test_get_recommendations_endpoint(self):
        """Test GET recommendations endpoint"""
        event = {
            'httpMethod': 'GET',
            'path': '/recommendations',
            'queryStringParameters': {
                'limit': '5',
                'offset': '0',
                'job_type': 'full-time'
            },
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch.object(ai_matcher.AIMatcherService, 'generate_recommendations') as mock_gen:
            mock_gen.return_value = []
            
            response = ai_matcher.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'recommendations' in body
            assert 'user_id' in body
            assert body['limit'] == 5
            assert body['offset'] == 0
    
    @pytest.mark.skipif(ai_matcher is None, reason="AI matcher module not available")
    def test_post_generate_recommendations_endpoint(self):
        """Test POST generate recommendations endpoint"""
        event = {
            'httpMethod': 'POST',
            'path': '/recommendations/generate',
            'body': json.dumps({
                'job_filters': {
                    'job_type': 'full-time',
                    'location': 'San Francisco'
                },
                'force_refresh': True
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch.object(ai_matcher.AIMatcherService, 'generate_recommendations') as mock_gen:
            mock_gen.return_value = []
            
            response = ai_matcher.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'recommendations' in body
            assert 'job_filters' in body
            assert body['force_refresh'] is True
    
    @pytest.mark.skipif(ai_matcher is None, reason="AI matcher module not available")
    def test_invalid_path_handling(self):
        """Test handling of invalid API paths"""
        event = {
            'httpMethod': 'GET',
            'path': '/invalid/path',
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        response = ai_matcher.lambda_handler(event, context)
        
        assert response['statusCode'] == 404
        body = json.loads(response['body'])
        assert body['error'] == 'Not Found'


class TestInterviewSimulatorWebSocketIntegration:
    """Test Interview Simulator Lambda WebSocket API Gateway integration"""
    
    @pytest.mark.skipif(interview_simulator is None, reason="Interview simulator module not available")
    def test_websocket_connect_handling(self):
        """Test WebSocket connection handling"""
        event = {
            'requestContext': {
                'routeKey': '$connect',
                'connectionId': 'test-connection-123',
                'domainName': 'test.execute-api.us-east-1.amazonaws.com',
                'stage': 'prod'
            }
        }
        
        context = MagicMock()
        
        with patch.dict(os.environ, {
            'USER_SESSIONS_TABLE': 'user-sessions',
            'INTERVIEW_SESSIONS_TABLE': 'interview-sessions'
        }), \
        patch('boto3.resource') as mock_resource:
            mock_table = MagicMock()
            mock_resource.return_value.Table.return_value = mock_table
            
            response = interview_simulator.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
    
    @pytest.mark.skipif(interview_simulator is None, reason="Interview simulator module not available")
    def test_websocket_disconnect_handling(self):
        """Test WebSocket disconnection handling"""
        event = {
            'requestContext': {
                'routeKey': '$disconnect',
                'connectionId': 'test-connection-123',
                'domainName': 'test.execute-api.us-east-1.amazonaws.com',
                'stage': 'prod'
            }
        }
        
        context = MagicMock()
        
        with patch.dict(os.environ, {
            'USER_SESSIONS_TABLE': 'user-sessions',
            'INTERVIEW_SESSIONS_TABLE': 'interview-sessions'
        }), \
        patch('boto3.resource') as mock_resource:
            mock_table = MagicMock()
            mock_resource.return_value.Table.return_value = mock_table
            
            response = interview_simulator.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
    
    @pytest.mark.skipif(interview_simulator is None, reason="Interview simulator module not available")
    def test_start_interview_handling(self):
        """Test start interview WebSocket message handling"""
        event = {
            'requestContext': {
                'routeKey': 'startInterview',
                'connectionId': 'test-connection-123',
                'domainName': 'test.execute-api.us-east-1.amazonaws.com',
                'stage': 'prod'
            },
            'body': json.dumps({
                'user_id': 'test-user-123',
                'job_id': 'test-job-456',
                'interview_type': 'technical',
                'role_type': 'software_engineer'
            })
        }
        
        context = MagicMock()
        
        with patch.dict(os.environ, {
            'USER_SESSIONS_TABLE': 'user-sessions',
            'INTERVIEW_SESSIONS_TABLE': 'interview-sessions'
        }), \
        patch('boto3.resource') as mock_resource, \
        patch('lambda_function.send_websocket_message') as mock_send:
            mock_table = MagicMock()
            mock_resource.return_value.Table.return_value = mock_table
            mock_send.return_value = {'statusCode': 200}
            
            response = interview_simulator.lambda_handler(event, context)
            
            assert response['statusCode'] == 200


class TestReportGeneratorAPIIntegration:
    """Test Report Generator Lambda API Gateway integration"""
    
    @pytest.mark.skipif(report_generator is None, reason="Report generator module not available")
    def test_generate_report_endpoint(self):
        """Test generate report endpoint"""
        event = {
            'httpMethod': 'POST',
            'path': '/reports/generate',
            'body': json.dumps({
                'report_type': 'job_match',
                'include_details': True
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch.dict(os.environ, {
            'REPORTS_BUCKET': 'ai-job-matcher-reports',
            'USER_SESSIONS_TABLE': 'user-sessions',
            'INTERVIEW_SESSIONS_TABLE': 'interview-sessions'
        }), \
        patch('boto3.resource') as mock_resource:
            mock_table = MagicMock()
            mock_resource.return_value.Table.return_value = mock_table
            
            response = report_generator.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'report_id' in body
            assert body['report_type'] == 'job_match'
            assert 'data' in body
    
    @pytest.mark.skipif(report_generator is None, reason="Report generator module not available")
    def test_export_report_endpoint(self):
        """Test export report endpoint"""
        event = {
            'httpMethod': 'POST',
            'path': '/reports/export',
            'body': json.dumps({
                'report_type': 'interview_performance',
                'export_format': 'json',
                'include_details': False
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch.dict(os.environ, {
            'REPORTS_BUCKET': 'ai-job-matcher-reports',
            'USER_SESSIONS_TABLE': 'user-sessions',
            'INTERVIEW_SESSIONS_TABLE': 'interview-sessions'
        }), \
        patch('boto3.resource') as mock_resource, \
        patch('boto3.client') as mock_client:
            mock_table = MagicMock()
            mock_resource.return_value.Table.return_value = mock_table
            mock_s3 = MagicMock()
            mock_client.return_value = mock_s3
            mock_s3.generate_presigned_url.return_value = 'https://example.com/report.json'
            
            response = report_generator.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'export_url' in body
            assert body['export_format'] == 'json'
            assert 'expires_in' in body
    
    @pytest.mark.skipif(report_generator is None, reason="Report generator module not available")
    def test_invalid_report_type(self):
        """Test handling of invalid report type"""
        event = {
            'httpMethod': 'POST',
            'path': '/reports/generate',
            'body': json.dumps({
                'report_type': 'invalid_type'
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        response = report_generator.lambda_handler(event, context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert 'Invalid report_type' in body['message']
    
    @pytest.mark.skipif(report_generator is None, reason="Report generator module not available")
    def test_invalid_export_format(self):
        """Test handling of invalid export format"""
        event = {
            'httpMethod': 'POST',
            'path': '/reports/export',
            'body': json.dumps({
                'report_type': 'job_match',
                'export_format': 'invalid_format'
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
        
        context = MagicMock()
        response = report_generator.lambda_handler(event, context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert 'Invalid export_format' in body['message']


class TestAuthenticationAndAuthorization:
    """Test authentication and authorization flows"""
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_missing_authorization_header(self):
        """Test handling when authorization header is missing"""
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': json.dumps({
                'search_terms': ['developer']
            }),
            'requestContext': {}  # No authorizer context
        }
        
        context = MagicMock()
        
        # The Lambda function should handle missing user context gracefully
        with patch('lambda_function.scrape_jobs_from_sites') as mock_scrape, \
             patch('lambda_function.store_to_rds') as mock_store, \
             patch('lambda_function.publish_to_eventbridge') as mock_publish:
            
            mock_scrape.return_value = MagicMock()
            mock_scrape.return_value.empty = False
            mock_scrape.return_value.__len__ = lambda x: 1
            mock_store.return_value = True
            mock_publish.return_value = True
            
            response = job_scraper.lambda_handler(event, context)
            
            # Should still work but with anonymous user
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['user_id'] == 'anonymous'
    
    @pytest.mark.skipif(job_scraper is None, reason="Job scraper module not available")
    def test_user_id_extraction_from_cognito_claims(self):
        """Test proper extraction of user ID from Cognito claims"""
        event = {
            'httpMethod': 'POST',
            'path': '/jobs/search',
            'body': json.dumps({
                'search_terms': ['engineer']
            }),
            'requestContext': {
                'authorizer': {
                    'claims': {
                        'sub': 'cognito-user-12345',
                        'email': 'test@example.com'
                    }
                }
            }
        }
        
        context = MagicMock()
        
        with patch('lambda_function.scrape_jobs_from_sites') as mock_scrape, \
             patch('lambda_function.store_to_rds') as mock_store, \
             patch('lambda_function.publish_to_eventbridge') as mock_publish:
            
            mock_scrape.return_value = MagicMock()
            mock_scrape.return_value.empty = False
            mock_scrape.return_value.__len__ = lambda x: 1
            mock_store.return_value = True
            mock_publish.return_value = True
            
            response = job_scraper.lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['user_id'] == 'cognito-user-12345'


# Simple test to verify basic functionality
def test_basic_functionality():
    """Test that basic test functionality works"""
    assert True


def test_json_operations():
    """Test JSON operations work correctly"""
    test_data = {'test': 'value', 'number': 123}
    json_str = json.dumps(test_data)
    parsed_data = json.loads(json_str)
    assert parsed_data == test_data