"""
Unit tests for Resume Analyzer Lambda function edge cases
Tests S3 trigger, Textract, Comprehend, Bedrock, and OpenSearch integration
**Requirements: 2.1, 2.2, 2.3, 2.4**
"""

import pytest
import json
import numpy as np
from unittest.mock import Mock, patch, MagicMock
import boto3
from botocore.exceptions import ClientError

# Import the lambda function
from lambda_function import ResumeAnalyzer, lambda_handler, Resume


class TestResumeAnalyzerUnitTests:
    """
    Unit tests for resume analyzer edge cases and error handling
    """
    
    def test_s3_trigger_event_processing(self):
        """
        Test S3 trigger and file processing
        **Requirements: 2.1**
        """
        # Mock S3 trigger event
        s3_event = {
            'Records': [{
                's3': {
                    'bucket': {'name': 'test-bucket'},
                    'object': {'key': 'resumes/user123/resume.pdf'}
                }
            }]
        }
        
        with patch('boto3.client') as mock_boto_client:
            # Setup comprehensive mocks
            mock_textract = Mock()
            mock_bedrock = Mock()
            mock_comprehend = Mock()
            mock_opensearch = Mock()
            mock_s3 = Mock()
            
            # Configure successful responses
            mock_textract.detect_document_text.return_value = {
                'Blocks': [
                    {'BlockType': 'LINE', 'Text': 'Software Engineer with 5 years experience'},
                    {'BlockType': 'LINE', 'Text': 'Python, JavaScript, AWS, Docker'}
                ]
            }
            
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=lambda: json.dumps({
                    'embedding': np.random.rand(1536).tolist()
                }).encode())
            }
            
            mock_comprehend.detect_key_phrases.return_value = {
                'KeyPhrases': [
                    {'Text': 'Python', 'Score': 0.9},
                    {'Text': 'JavaScript', 'Score': 0.8}
                ]
            }
            
            mock_comprehend.detect_entities.return_value = {
                'Entities': [
                    {'Text': 'AWS', 'Type': 'ORGANIZATION', 'Score': 0.9}
                ]
            }
            
            mock_s3.head_object.return_value = {'ContentLength': 2048}
            
            def get_client(service_name):
                clients = {
                    'textract': mock_textract,
                    'bedrock-runtime': mock_bedrock,
                    'comprehend': mock_comprehend,
                    'opensearch-serverless': mock_opensearch,
                    's3': mock_s3
                }
                return clients.get(service_name, Mock())
            
            mock_boto_client.side_effect = get_client
            
            # Test lambda handler with S3 event
            response = lambda_handler(s3_event, {})
            
            # Verify successful processing
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'Resume processed successfully' in body['message']
            assert 'result' in body
            assert body['result']['user_id'] == 'user123'
            assert body['result']['filename'] == 'resume.pdf'
            
            # Verify AWS service calls
            mock_textract.detect_document_text.assert_called_once()
            mock_bedrock.invoke_model.assert_called_once()
            mock_comprehend.detect_key_phrases.assert_called()
            mock_comprehend.detect_entities.assert_called()
    
    def test_unsupported_file_format_error(self):
        """
        Test error handling for unsupported file formats
        **Requirements: 2.1**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_s3 = Mock()
            mock_boto_client.return_value = mock_s3
            
            analyzer = ResumeAnalyzer()
            
            # Test unsupported file extension
            with pytest.raises(ValueError, match="Unsupported file format"):
                analyzer.process_document_from_s3('bucket', 'file.xyz')
    
    def test_file_size_limit_error(self):
        """
        Test error handling for files exceeding size limits
        **Requirements: 2.1**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_s3 = Mock()
            mock_s3.head_object.return_value = {'ContentLength': 15 * 1024 * 1024}  # 15MB
            mock_boto_client.return_value = mock_s3
            
            analyzer = ResumeAnalyzer()
            
            # Test file size limit
            with pytest.raises(ValueError, match="exceeds 10MB limit"):
                analyzer.process_document_from_s3('bucket', 'large_file.pdf')
    
    def test_textract_service_integration(self):
        """
        Test Textract service integration and error handling
        **Requirements: 2.2**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_textract = Mock()
            mock_s3 = Mock()
            
            # Test successful Textract processing
            mock_textract.detect_document_text.return_value = {
                'Blocks': [
                    {'BlockType': 'LINE', 'Text': 'Line 1'},
                    {'BlockType': 'LINE', 'Text': 'Line 2'},
                    {'BlockType': 'WORD', 'Text': 'Word'}  # Should be ignored
                ]
            }
            mock_s3.head_object.return_value = {'ContentLength': 1024}
            
            def get_client(service_name):
                return mock_textract if service_name == 'textract' else mock_s3
            
            mock_boto_client.side_effect = get_client
            
            analyzer = ResumeAnalyzer()
            result = analyzer.process_document_from_s3('bucket', 'test.pdf')
            
            assert result == 'Line 1\nLine 2\n'
            mock_textract.detect_document_text.assert_called_once()
        
        # Test Textract error handling
        with patch('boto3.client') as mock_boto_client:
            mock_textract = Mock()
            mock_s3 = Mock()
            
            mock_textract.detect_document_text.side_effect = ClientError(
                {'Error': {'Code': 'InvalidParameterException'}}, 'DetectDocumentText'
            )
            mock_s3.head_object.return_value = {'ContentLength': 1024}
            
            def get_client(service_name):
                return mock_textract if service_name == 'textract' else mock_s3
            
            mock_boto_client.side_effect = get_client
            
            analyzer = ResumeAnalyzer()
            
            with pytest.raises(ClientError):
                analyzer.process_document_from_s3('bucket', 'test.pdf')
    
    def test_text_file_direct_processing(self):
        """
        Test direct text file processing from S3
        **Requirements: 2.1**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_s3 = Mock()
            
            # Mock S3 response for text file
            test_content = "This is a test resume content"
            mock_s3.get_object.return_value = {
                'Body': Mock(read=lambda: test_content.encode('utf-8'))
            }
            mock_s3.head_object.return_value = {'ContentLength': len(test_content)}
            
            mock_boto_client.return_value = mock_s3
            
            analyzer = ResumeAnalyzer()
            result = analyzer.process_document_from_s3('bucket', 'resume.txt')
            
            assert result == test_content
            mock_s3.get_object.assert_called_once()
    
    def test_bedrock_embeddings_generation(self):
        """
        Test Bedrock embeddings generation and error handling
        **Requirements: 2.3**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_bedrock = Mock()
            
            # Test successful embedding generation
            test_embedding = np.random.rand(1536).tolist()
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=lambda: json.dumps({
                    'embedding': test_embedding
                }).encode())
            }
            
            mock_boto_client.return_value = mock_bedrock
            
            analyzer = ResumeAnalyzer()
            result = analyzer.generate_embeddings_bedrock("Test text content")
            
            assert isinstance(result, np.ndarray)
            assert len(result) == 1536
            mock_bedrock.invoke_model.assert_called_once()
        
        # Test empty text handling
        with patch('boto3.client') as mock_boto_client:
            mock_bedrock = Mock()
            mock_boto_client.return_value = mock_bedrock
            
            analyzer = ResumeAnalyzer()
            
            # Empty text should return zero vector, not raise exception
            result = analyzer.generate_embeddings_bedrock("")
            assert isinstance(result, np.ndarray)
            assert len(result) == 1536
            assert np.all(result == 0)  # Should return zero vector fallback
        
        # Test Bedrock error handling
        with patch('boto3.client') as mock_boto_client:
            mock_bedrock = Mock()
            mock_bedrock.invoke_model.side_effect = ClientError(
                {'Error': {'Code': 'ValidationException'}}, 'InvokeModel'
            )
            
            mock_boto_client.return_value = mock_bedrock
            
            analyzer = ResumeAnalyzer()
            result = analyzer.generate_embeddings_bedrock("Test text")
            
            # Should return zero vector as fallback
            assert isinstance(result, np.ndarray)
            assert len(result) == 1536
            assert np.all(result == 0)
    
    def test_comprehend_service_integration(self):
        """
        Test Comprehend service integration for skill extraction
        **Requirements: 2.2**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_comprehend = Mock()
            
            # Test successful skill extraction
            mock_comprehend.detect_key_phrases.return_value = {
                'KeyPhrases': [
                    {'Text': 'Python programming', 'Score': 0.9},
                    {'Text': 'machine learning', 'Score': 0.8},
                    {'Text': 'irrelevant phrase', 'Score': 0.6}  # Low score, should be filtered
                ]
            }
            
            mock_comprehend.detect_entities.return_value = {
                'Entities': [
                    {'Text': 'AWS', 'Type': 'ORGANIZATION', 'Score': 0.9},
                    {'Text': 'Docker', 'Type': 'OTHER', 'Score': 0.8},
                    {'Text': 'John Doe', 'Type': 'PERSON', 'Score': 0.9}  # Wrong type, should be filtered
                ]
            }
            
            mock_boto_client.return_value = mock_comprehend
            
            analyzer = ResumeAnalyzer()
            skills = analyzer.extract_skills_comprehend("Python programming and machine learning with AWS and Docker")
            
            assert isinstance(skills, list)
            assert len(skills) > 0
            # Should contain high-confidence, relevant skills
            extracted_skills = [skill.lower() for skill in skills]
            assert any('python' in skill for skill in extracted_skills)
            assert any('aws' in skill for skill in extracted_skills)
        
        # Test empty text handling
        with patch('boto3.client') as mock_boto_client:
            analyzer = ResumeAnalyzer()
            skills = analyzer.extract_skills_comprehend("")
            assert skills == []
        
        # Test Comprehend error handling
        with patch('boto3.client') as mock_boto_client:
            mock_comprehend = Mock()
            mock_comprehend.detect_key_phrases.side_effect = ClientError(
                {'Error': {'Code': 'TextSizeLimitExceededException'}}, 'DetectKeyPhrases'
            )
            
            mock_boto_client.return_value = mock_comprehend
            
            analyzer = ResumeAnalyzer()
            skills = analyzer.extract_skills_comprehend("Test text")
            
            # Should return empty list on error
            assert skills == []
    
    def test_opensearch_indexing_and_error_handling(self):
        """
        Test OpenSearch indexing and error handling
        **Requirements: 2.4**
        """
        with patch('boto3.client') as mock_boto_client:
            mock_opensearch = Mock()
            mock_boto_client.return_value = mock_opensearch
            
            analyzer = ResumeAnalyzer()
            
            # Test successful OpenSearch storage
            embeddings = np.random.rand(1536)
            metadata = {
                'filename': 'test.pdf',
                'skills': ['Python', 'AWS'],
                'experience_years': 5
            }
            
            doc_id = analyzer.store_to_opensearch('user123', embeddings, metadata)
            
            assert isinstance(doc_id, str)
            assert len(doc_id) > 0
        
        # Test with missing OpenSearch endpoint
        with patch('boto3.client') as mock_boto_client, \
             patch.dict('os.environ', {'OPENSEARCH_ENDPOINT': ''}):
            
            analyzer = ResumeAnalyzer()
            embeddings = np.random.rand(1536)
            metadata = {'test': 'data'}
            
            doc_id = analyzer.store_to_opensearch('user123', embeddings, metadata)
            assert doc_id == "skipped"
    
    def test_resume_model_creation(self):
        """
        Test Resume data model creation with AWS service integration
        **Requirements: 2.3, 2.4**
        """
        with patch('boto3.client') as mock_boto_client:
            analyzer = ResumeAnalyzer()
            
            # Test resume model creation
            user_id = 'test_user'
            filename = 'resume.pdf'
            text_content = 'Senior Software Engineer with 8 years experience in Python and machine learning. PhD in Computer Science.'
            embeddings = np.random.rand(1536)
            skills = ['Python', 'Machine Learning', 'AWS']
            
            resume = analyzer.create_resume_model(
                user_id=user_id,
                filename=filename,
                text_content=text_content,
                embeddings=embeddings,
                skills=skills
            )
            
            # Verify resume model properties
            assert isinstance(resume, Resume)
            assert resume.user_id == user_id
            assert resume.filename == filename
            assert resume.content_text == text_content
            assert len(resume.embedding_vector) == 1536
            assert resume.skills == skills
            assert resume.experience_years == 8  # Should detect from text
            assert resume.education_level == 'PhD'  # Should detect from text
            assert resume.career_focus in ['Software Engineering', 'Data Science', 'General']
            assert isinstance(resume.upload_timestamp, str)
    
    def test_experience_level_analysis(self):
        """
        Test experience level analysis from resume text
        **Requirements: 2.2**
        """
        with patch('boto3.client') as mock_boto_client:
            analyzer = ResumeAnalyzer()
            
            # Test senior level detection
            senior_text = "Senior Software Engineer with 10+ years experience"
            assert analyzer.analyze_experience_level(senior_text) == 'Senior'
            
            # Test mid-level detection
            mid_text = "Software Engineer with 5 years experience"
            assert analyzer.analyze_experience_level(mid_text) == 'Mid-level'
            
            # Test junior level detection
            junior_text = "Recent graduate seeking entry-level position"
            assert analyzer.analyze_experience_level(junior_text) == 'Junior'
            
            # Test default case
            unclear_text = "Software developer"
            assert analyzer.analyze_experience_level(unclear_text) == 'Mid-level'
    
    def test_skill_relevance_filtering(self):
        """
        Test skill relevance filtering logic
        **Requirements: 2.2**
        """
        with patch('boto3.client') as mock_boto_client:
            analyzer = ResumeAnalyzer()
            
            # Test relevant technical skills
            assert analyzer._is_relevant_skill('Python programming') == True
            assert analyzer._is_relevant_skill('machine learning') == True
            assert analyzer._is_relevant_skill('AWS') == True
            assert analyzer._is_relevant_skill('Docker') == True
            
            # Test irrelevant phrases
            assert analyzer._is_relevant_skill('years of experience') == False
            assert analyzer._is_relevant_skill('responsible for') == False
            assert analyzer._is_relevant_skill('managed team') == False
            
            # Test edge cases
            assert analyzer._is_relevant_skill('') == False
            assert analyzer._is_relevant_skill('a') == False
            assert analyzer._is_relevant_skill('x' * 60) == False  # Too long
    
    def test_lambda_handler_error_cases(self):
        """
        Test lambda handler error handling for various scenarios
        **Requirements: 2.1, 2.2, 2.3, 2.4**
        """
        # Test invalid event format
        invalid_event = {'invalid': 'format'}
        
        with patch('boto3.client') as mock_boto_client:
            # Mock boto3 client to avoid region errors
            mock_client = Mock()
            mock_boto_client.return_value = mock_client
            
            response = lambda_handler(invalid_event, {})
            
            assert response['statusCode'] == 400
            body = json.loads(response['body'])
            assert 'Validation error' in body['error']
        
        # Test S3 processing error
        s3_event = {
            'Records': [{
                's3': {
                    'bucket': {'name': 'test-bucket'},
                    'object': {'key': 'resumes/user123/resume.xyz'}  # Unsupported format
                }
            }]
        }
        
        with patch('boto3.client') as mock_boto_client:
            mock_s3 = Mock()
            mock_boto_client.return_value = mock_s3
            
            response = lambda_handler(s3_event, {})
            
            # Unsupported file format is caught as validation error (400)
            assert response['statusCode'] == 400
            body = json.loads(response['body'])
            assert 'Validation error' in body['error']
    
    def test_direct_api_call_processing(self):
        """
        Test direct API call processing (for testing purposes)
        **Requirements: 2.1, 2.2, 2.3**
        """
        direct_event = {
            'bucket': 'test-bucket',
            'key': 'test-resume.pdf',
            'user_id': 'test_user'
        }
        
        with patch('boto3.client') as mock_boto_client:
            # Setup mocks for successful processing
            mock_textract = Mock()
            mock_bedrock = Mock()
            mock_comprehend = Mock()
            mock_opensearch = Mock()
            mock_s3 = Mock()
            
            mock_textract.detect_document_text.return_value = {
                'Blocks': [{'BlockType': 'LINE', 'Text': 'Test resume content'}]
            }
            
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=lambda: json.dumps({
                    'embedding': np.random.rand(1536).tolist()
                }).encode())
            }
            
            mock_comprehend.detect_key_phrases.return_value = {'KeyPhrases': []}
            mock_comprehend.detect_entities.return_value = {'Entities': []}
            mock_s3.head_object.return_value = {'ContentLength': 1024}
            
            def get_client(service_name):
                clients = {
                    'textract': mock_textract,
                    'bedrock-runtime': mock_bedrock,
                    'comprehend': mock_comprehend,
                    'opensearch-serverless': mock_opensearch,
                    's3': mock_s3
                }
                return clients.get(service_name, Mock())
            
            mock_boto_client.side_effect = get_client
            
            response = lambda_handler(direct_event, {})
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'Resume processed successfully' in body['message']
            assert 'resume_id' in body


if __name__ == "__main__":
    # Run the unit tests
    pytest.main([__file__, "-v", "--tb=short"])