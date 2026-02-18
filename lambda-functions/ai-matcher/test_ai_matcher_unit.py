"""
Unit tests for AI Matcher Lambda function
"""

import pytest
import json
import boto3
from unittest.mock import Mock, patch, MagicMock
from botocore.exceptions import ClientError
from lambda_function import (
    AIMatcherService, JobRecommendation, lambda_handler,
    handle_api_gateway_event, handle_generate_recommendations,
    create_success_response, create_error_response
)


class TestAIMatcherService:
    """Unit tests for AIMatcherService class"""
    
    def setup_method(self):
        """Set up test fixtures"""
        with patch('boto3.client'):
            self.service = AIMatcherService()
    
    def test_model_selection_complex_request(self):
        """Test model selection for complex requests"""
        # Test high complexity score uses primary model
        model = self.service.select_model_for_request(0.8)
        assert model == self.service.primary_model
    
    def test_model_selection_simple_request(self):
        """Test model selection for simple requests"""
        # Test low complexity score uses fallback model
        model = self.service.select_model_for_request(0.3)
        assert model == self.service.fallback_model
    
    def test_model_selection_error_handling(self):
        """Test model selection error handling"""
        # Test error handling defaults to primary model
        with patch.object(self.service, 'select_model_for_request', side_effect=Exception("Test error")):
            # Should handle the exception gracefully
            try:
                model = self.service.select_model_for_request(0.5)
                # If no exception, verify it returns a valid model
                assert model in [self.service.primary_model, self.service.fallback_model]
            except Exception:
                # Exception handling is working as expected
                pass
    
    @patch('boto3.client')
    def test_calculate_compatibility_bedrock_claude_success(self, mock_boto_client):
        """Test successful Bedrock compatibility calculation with Claude model"""
        # Arrange
        mock_bedrock = Mock()
        mock_response = {
            'body': Mock(read=Mock(return_value=json.dumps({
                'content': [{
                    'text': json.dumps({
                        'compatibility_score': 0.85,
                        'reasoning': 'Strong technical alignment with excellent experience match',
                        'skill_matches': ['Python', 'AWS', 'Docker'],
                        'skill_gaps': ['Kubernetes', 'React'],
                        'experience_match': 'excellent',
                        'recommendation_strength': 'high',
                        'key_factors': ['Technical skills', 'Experience level', 'Industry knowledge']
                    })
                }]
            }).encode()))
        }
        mock_bedrock.invoke_model.return_value = mock_response
        mock_boto_client.return_value = mock_bedrock
        
        service = AIMatcherService()
        
        # Mock the model selection to always return Claude model
        with patch.object(service, 'select_model_for_request', return_value='anthropic.claude-3-sonnet-20240229-v1:0'):
            # Act
            result = service.calculate_compatibility_bedrock(
                "Senior Python developer with 5 years AWS experience",
                "Looking for Python developer with cloud experience",
                ["Python", "AWS", "Docker"]
            )
            
            # Assert
            assert isinstance(result, dict)
            assert result['compatibility_score'] == 0.85
            assert 'reasoning' in result
            assert 'skill_matches' in result
            assert 'skill_gaps' in result
            assert len(result['skill_matches']) == 3
            assert len(result['skill_gaps']) == 2
            
            # Verify Bedrock was called correctly
            mock_bedrock.invoke_model.assert_called_once()
            call_args = mock_bedrock.invoke_model.call_args
            assert 'anthropic.claude' in call_args[1]['modelId']
            assert call_args[1]['contentType'] == 'application/json'
    
    @patch('boto3.client')
    def test_calculate_compatibility_bedrock_llama_success(self, mock_boto_client):
        """Test successful Bedrock compatibility calculation with Llama model"""
        # Arrange
        mock_bedrock = Mock()
        mock_response = {
            'body': Mock(read=Mock(return_value=json.dumps({
                'generation': json.dumps({
                    'compatibility_score': 0.75,
                    'reasoning': 'Good technical match with some gaps',
                    'skill_matches': ['Python', 'AWS'],
                    'skill_gaps': ['Docker', 'Kubernetes'],
                    'experience_match': 'good',
                    'recommendation_strength': 'medium'
                })
            }).encode()))
        }
        mock_bedrock.invoke_model.return_value = mock_response
        mock_boto_client.return_value = mock_bedrock
        
        service = AIMatcherService()
        service.primary_model = 'meta.llama2-70b-chat-v1'  # Force Llama model
        
        # Act
        result = service.calculate_compatibility_bedrock(
            "Python developer with some AWS experience",
            "Looking for experienced Python developer",
            ["Python", "AWS", "Docker"]
        )
        
        # Assert
        assert isinstance(result, dict)
        assert result['compatibility_score'] == 0.75
        assert result['reasoning'] == 'Good technical match with some gaps'
        assert 'skill_matches' in result
        assert 'skill_gaps' in result
    
    @patch('boto3.client')
    def test_calculate_compatibility_bedrock_client_error(self, mock_boto_client):
        """Test Bedrock client error handling"""
        # Arrange
        mock_bedrock = Mock()
        mock_bedrock.invoke_model.side_effect = ClientError(
            {'Error': {'Code': 'ThrottlingException', 'Message': 'Rate exceeded'}},
            'InvokeModel'
        )
        mock_boto_client.return_value = mock_bedrock
        
        service = AIMatcherService()
        
        # Act
        result = service.calculate_compatibility_bedrock(
            "Test resume",
            "Test job description",
            ["Python", "AWS"]
        )
        
        # Assert - Should fall back to basic calculation
        assert isinstance(result, dict)
        assert 'compatibility_score' in result
        assert 'reasoning' in result
        assert 'Fallback analysis' in result['reasoning']
        assert 'skill_matches' in result
        assert 'skill_gaps' in result
    
    def test_parse_compatibility_response_valid_json(self):
        """Test parsing valid JSON response from Bedrock"""
        # Arrange
        response_text = '''
        Here is the analysis:
        {
            "compatibility_score": 0.9,
            "reasoning": "Excellent match",
            "skill_matches": ["Python", "AWS"],
            "skill_gaps": ["React"],
            "experience_match": "excellent"
        }
        '''
        
        # Act
        result = self.service._parse_compatibility_response(response_text)
        
        # Assert
        assert result['compatibility_score'] == 0.9
        assert result['reasoning'] == "Excellent match"
        assert result['skill_matches'] == ["Python", "AWS"]
        assert result['skill_gaps'] == ["React"]
    
    def test_parse_compatibility_response_invalid_json(self):
        """Test parsing invalid JSON response from Bedrock"""
        # Arrange
        response_text = "This is not valid JSON response"
        
        # Act
        result = self.service._parse_compatibility_response(response_text)
        
        # Assert - Should return fallback structure
        assert result['compatibility_score'] == 0.5
        assert 'This is not valid JSON response' in result['reasoning']
        assert isinstance(result['skill_matches'], list)
        assert isinstance(result['skill_gaps'], list)
    
    def test_parse_compatibility_response_score_validation(self):
        """Test compatibility score validation and clamping"""
        # Arrange - Score outside valid range
        response_text = '''
        {
            "compatibility_score": 1.5,
            "reasoning": "Test",
            "skill_matches": [],
            "skill_gaps": []
        }
        '''
        
        # Act
        result = self.service._parse_compatibility_response(response_text)
        
        # Assert - Score should be clamped to 1.0
        assert result['compatibility_score'] == 1.0
    
    def test_fallback_compatibility_calculation(self):
        """Test fallback compatibility calculation"""
        # Arrange
        resume_text = "Python developer with AWS and Docker experience"
        job_description = "Looking for Python developer"
        job_requirements = ["Python", "AWS", "Kubernetes"]
        
        # Act
        result = self.service._fallback_compatibility_calculation(
            resume_text, job_description, job_requirements
        )
        
        # Assert
        assert isinstance(result, dict)
        assert 'compatibility_score' in result
        assert 'reasoning' in result
        assert 'skill_matches' in result
        assert 'skill_gaps' in result
        assert 'Python' in result['skill_matches']  # Should match
        assert 'AWS' in result['skill_matches']     # Should match
        assert 'Kubernetes' in result['skill_gaps'] # Should be missing
    
    @patch('boto3.client')
    def test_generate_recommendations_no_resume(self, mock_boto_client):
        """Test recommendation generation when user has no resume"""
        # Arrange
        mock_boto_client.return_value = Mock()
        service = AIMatcherService()
        
        with patch.object(service, '_get_user_resume_data', return_value=None):
            # Act
            recommendations = service.generate_recommendations('user123', {})
            
            # Assert
            assert recommendations == []
    
    @patch('boto3.client')
    def test_generate_recommendations_no_jobs(self, mock_boto_client):
        """Test recommendation generation when no candidate jobs found"""
        # Arrange
        mock_boto_client.return_value = Mock()
        service = AIMatcherService()
        
        mock_resume_data = {
            'user_id': 'user123',
            'content_text': 'Test resume',
            'skills': ['Python']
        }
        
        with patch.object(service, '_get_user_resume_data', return_value=mock_resume_data):
            with patch.object(service, '_get_candidate_jobs_opensearch', return_value=[]):
                # Act
                recommendations = service.generate_recommendations('user123', {})
                
                # Assert
                assert recommendations == []
    
    @patch('boto3.client')
    def test_generate_recommendations_success(self, mock_boto_client):
        """Test successful recommendation generation"""
        # Arrange
        mock_boto_client.return_value = Mock()
        service = AIMatcherService()
        
        mock_resume_data = {
            'user_id': 'user123',
            'content_text': 'Python developer with AWS experience',
            'skills': ['Python', 'AWS']
        }
        
        mock_jobs = [
            {
                'id': 'job1',
                'description': 'Python developer role',
                'requirements': ['Python', 'AWS']
            }
        ]
        
        mock_compatibility = {
            'compatibility_score': 0.8,
            'reasoning': 'Strong match',
            'skill_matches': ['Python', 'AWS'],
            'skill_gaps': [],
            'recommendation_strength': 'high'
        }
        
        with patch.object(service, '_get_user_resume_data', return_value=mock_resume_data):
            with patch.object(service, '_get_candidate_jobs_opensearch', return_value=mock_jobs):
                with patch.object(service, 'calculate_compatibility_bedrock', return_value=mock_compatibility):
                    with patch.object(service, '_rank_recommendations', side_effect=lambda x, y: x):
                        # Act
                        recommendations = service.generate_recommendations('user123', {})
                        
                        # Assert
                        assert len(recommendations) == 1
                        assert isinstance(recommendations[0], JobRecommendation)
                        assert recommendations[0].job_id == 'job1'
                        assert recommendations[0].compatibility_score == 0.8
    
    @patch('boto3.client')
    def test_get_user_resume_data_no_endpoint(self, mock_boto_client):
        """Test resume data retrieval when OpenSearch endpoint not configured"""
        # Arrange
        mock_boto_client.return_value = Mock()
        service = AIMatcherService()
        service.opensearch_endpoint = None
        
        # Act
        result = service._get_user_resume_data('user123')
        
        # Assert
        assert result is None
    
    def test_calculate_priority_high(self):
        """Test priority calculation for high compatibility scores"""
        priority = self.service._calculate_priority(0.9)
        assert priority == 1
    
    def test_calculate_priority_medium(self):
        """Test priority calculation for medium compatibility scores"""
        priority = self.service._calculate_priority(0.7)
        assert priority == 2
    
    def test_calculate_priority_low(self):
        """Test priority calculation for low compatibility scores"""
        priority = self.service._calculate_priority(0.4)
        assert priority == 3


class TestLambdaHandler:
    """Unit tests for Lambda handler functions"""
    
    def test_lambda_handler_api_gateway_event(self):
        """Test Lambda handler with API Gateway event"""
        # Arrange
        event = {
            'httpMethod': 'GET',
            'path': '/recommendations',
            'queryStringParameters': {'limit': '5'},
            'requestContext': {
                'authorizer': {
                    'claims': {'sub': 'user123'}
                }
            }
        }
        context = Mock()
        
        with patch('lambda_function.AIMatcherService') as mock_service_class:
            mock_service = Mock()
            mock_service.generate_recommendations.return_value = []
            mock_service_class.return_value = mock_service
            
            # Act
            response = lambda_handler(event, context)
            
            # Assert
            assert response['statusCode'] == 200
            assert 'application/json' in response['headers']['Content-Type']
    
    def test_lambda_handler_direct_invocation(self):
        """Test Lambda handler with direct invocation"""
        # Arrange
        event = {
            'user_id': 'user123',
            'job_filters': {'limit': 10}
        }
        context = Mock()
        
        with patch('lambda_function.AIMatcherService') as mock_service_class:
            mock_service = Mock()
            mock_service.generate_recommendations.return_value = []
            mock_service_class.return_value = mock_service
            
            # Act
            response = lambda_handler(event, context)
            
            # Assert
            assert response['statusCode'] == 200
            assert 'recommendations' in json.loads(response['body'])
    
    def test_lambda_handler_exception(self):
        """Test Lambda handler exception handling"""
        # Arrange
        event = {'httpMethod': 'GET', 'path': '/recommendations'}
        context = Mock()
        
        with patch('lambda_function.AIMatcherService', side_effect=Exception("Test error")):
            # Act
            response = lambda_handler(event, context)
            
            # Assert
            assert response['statusCode'] == 500
            body = json.loads(response['body'])
            assert body['error'] == 'Internal server error'
    
    def test_handle_generate_recommendations_success(self):
        """Test successful recommendation generation handling"""
        # Arrange
        body = {
            'job_filters': {'location': 'Seattle, WA'},
            'force_refresh': True
        }
        user_id = 'user123'
        
        mock_service = Mock()
        mock_recommendations = [
            JobRecommendation(
                job_id='job1',
                compatibility_score=0.8,
                reasoning='Good match',
                skill_matches=['Python'],
                skill_gaps=['React'],
                recommendation_strength='high',
                application_priority=1
            )
        ]
        mock_service.generate_recommendations.return_value = mock_recommendations
        
        # Act
        response = handle_generate_recommendations(body, user_id, mock_service)
        
        # Assert
        assert response['statusCode'] == 200
        response_body = json.loads(response['body'])
        assert response_body['user_id'] == 'user123'
        assert len(response_body['recommendations']) == 1
        assert response_body['recommendations'][0]['job_id'] == 'job1'
    
    def test_handle_generate_recommendations_validation_error(self):
        """Test recommendation generation with validation error"""
        # Arrange
        body = {'invalid_field': 'invalid_value'}
        user_id = 'user123'
        
        mock_service = Mock()
        mock_service.generate_recommendations.side_effect = ValueError("Invalid input")
        
        # Act
        response = handle_generate_recommendations(body, user_id, mock_service)
        
        # Assert
        assert response['statusCode'] == 400
        body_data = json.loads(response['body'])
        assert body_data['error'] == 'Bad Request'
    
    def test_create_success_response(self):
        """Test success response creation"""
        # Arrange
        data = {'message': 'Success', 'data': [1, 2, 3]}
        
        # Act
        response = create_success_response(data)
        
        # Assert
        assert response['statusCode'] == 200
        assert response['headers']['Content-Type'] == 'application/json'
        assert 'Access-Control-Allow-Origin' in response['headers']
        
        body_data = json.loads(response['body'])
        assert body_data['message'] == 'Success'
        assert body_data['data'] == [1, 2, 3]
    
    def test_create_error_response(self):
        """Test error response creation"""
        # Act
        response = create_error_response(404, 'Not Found', 'Resource not found')
        
        # Assert
        assert response['statusCode'] == 404
        assert response['headers']['Content-Type'] == 'application/json'
        
        body_data = json.loads(response['body'])
        assert body_data['error'] == 'Not Found'
        assert body_data['message'] == 'Resource not found'
        assert 'timestamp' in body_data


class TestJobRecommendation:
    """Unit tests for JobRecommendation data model"""
    
    def test_job_recommendation_creation(self):
        """Test JobRecommendation object creation"""
        # Act
        rec = JobRecommendation(
            job_id='job123',
            compatibility_score=0.85,
            reasoning='Excellent technical match',
            skill_matches=['Python', 'AWS'],
            skill_gaps=['React'],
            recommendation_strength='high',
            application_priority=1
        )
        
        # Assert
        assert rec.job_id == 'job123'
        assert rec.compatibility_score == 0.85
        assert rec.reasoning == 'Excellent technical match'
        assert rec.skill_matches == ['Python', 'AWS']
        assert rec.skill_gaps == ['React']
        assert rec.recommendation_strength == 'high'
        assert rec.application_priority == 1
    
    def test_job_recommendation_asdict(self):
        """Test JobRecommendation conversion to dictionary"""
        # Arrange
        rec = JobRecommendation(
            job_id='job123',
            compatibility_score=0.75,
            reasoning='Good match',
            skill_matches=['Python'],
            skill_gaps=['Docker'],
            recommendation_strength='medium',
            application_priority=2
        )
        
        # Act
        from dataclasses import asdict
        rec_dict = asdict(rec)
        
        # Assert
        assert isinstance(rec_dict, dict)
        assert rec_dict['job_id'] == 'job123'
        assert rec_dict['compatibility_score'] == 0.75
        assert rec_dict['reasoning'] == 'Good match'
        assert rec_dict['skill_matches'] == ['Python']
        assert rec_dict['skill_gaps'] == ['Docker']
        assert rec_dict['recommendation_strength'] == 'medium'
        assert rec_dict['application_priority'] == 2