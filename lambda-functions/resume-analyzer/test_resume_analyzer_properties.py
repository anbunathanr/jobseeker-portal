"""
Property-based tests for Resume Analyzer Lambda function
**Feature: ai-job-matcher, Property 2: Resume Analysis Pipeline Completeness**
**Validates: Requirements 2.1, 2.2, 2.3, 2.5**
"""

import pytest
import json
import numpy as np
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock
import boto3
import tempfile
import os

# Import the lambda function
from lambda_function import ResumeAnalyzer, lambda_handler, Resume


class TestResumeAnalysisPipelineProperties:
    """
    Property-based tests for resume analysis pipeline completeness
    """
    
    @given(
        user_id=st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyz0123456789'),
        filename=st.sampled_from(['resume.pdf', 'cv.docx', 'document.txt', 'profile.pdf']),
        resume_text=st.text(min_size=100, max_size=2000, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc', 'Pd', 'Pe', 'Pf', 'Pi', 'Po', 'Ps', 'Zs')))
    )
    @settings(max_examples=5, deadline=30000)
    def test_resume_analysis_pipeline_completeness(self, user_id, filename, resume_text):
        """
        Property 2: Resume Analysis Pipeline Completeness
        For any valid resume file (PDF or DOCX), the system should extract text using the specified libraries,
        generate embeddings using SentenceTransformers all-MiniLM-L6-v2, and identify skills, experience level,
        and career focus areas.
        **Validates: Requirements 2.1, 2.2, 2.3, 2.5**
        """
        
        # Mock AWS services
        with patch('boto3.client') as mock_boto_client:
            # Setup mocks
            mock_textract = Mock()
            mock_bedrock = Mock()
            mock_comprehend = Mock()
            mock_opensearch = Mock()
            mock_s3 = Mock()
            
            # Configure mock responses
            mock_textract.detect_document_text.return_value = {
                'Blocks': [
                    {'BlockType': 'LINE', 'Text': line}
                    for line in resume_text.split('\n')
                ]
            }
            
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=lambda: json.dumps({
                    'embedding': np.random.rand(1536).tolist()
                }).encode())
            }
            
            mock_comprehend.detect_key_phrases.return_value = {
                'KeyPhrases': [
                    {'Text': 'Python programming', 'Score': 0.9},
                    {'Text': 'machine learning', 'Score': 0.8},
                    {'Text': 'data analysis', 'Score': 0.85}
                ]
            }
            
            mock_comprehend.detect_entities.return_value = {
                'Entities': [
                    {'Text': 'AWS', 'Type': 'ORGANIZATION', 'Score': 0.9},
                    {'Text': 'Docker', 'Type': 'OTHER', 'Score': 0.8}
                ]
            }
            
            mock_s3.head_object.return_value = {'ContentLength': 1024}
            mock_s3.get_object.return_value = {'Body': Mock(read=lambda: resume_text.encode())}
            
            # Configure boto3 client mock
            def get_client(service_name):
                if service_name == 'textract':
                    return mock_textract
                elif service_name == 'bedrock-runtime':
                    return mock_bedrock
                elif service_name == 'comprehend':
                    return mock_comprehend
                elif service_name == 'opensearch-serverless':
                    return mock_opensearch
                elif service_name == 's3':
                    return mock_s3
                return Mock()
            
            mock_boto_client.side_effect = get_client
            
            # Initialize analyzer
            analyzer = ResumeAnalyzer()
            
            # Test the complete pipeline
            bucket = 'test-bucket'
            key = f'resumes/{user_id}/{filename}'
            
            # 1. Document processing should extract text (Requirement 2.1, 2.2)
            extracted_text = analyzer.process_document_from_s3(bucket, key)
            
            # Property: Text extraction should always return non-empty string for valid input
            assert isinstance(extracted_text, str), "Text extraction should return string"
            assert len(extracted_text) > 0, "Text extraction should return non-empty content"
            
            # 2. Embedding generation should produce valid vectors (Requirement 2.3)
            embeddings = analyzer.generate_embeddings_bedrock(extracted_text)
            
            # Property: Embeddings should always be valid numpy arrays with correct dimensions
            assert isinstance(embeddings, np.ndarray), "Embeddings should be numpy array"
            assert len(embeddings) == 1536, "Embeddings should have Titan dimension (1536)"
            assert not np.isnan(embeddings).any(), "Embeddings should not contain NaN values"
            assert not np.isinf(embeddings).any(), "Embeddings should not contain infinite values"
            
            # 3. Skill extraction should identify relevant skills (Requirement 2.5)
            skills = analyzer.extract_skills_comprehend(extracted_text)
            
            # Property: Skills extraction should always return a list
            assert isinstance(skills, list), "Skills should be returned as list"
            assert all(isinstance(skill, str) for skill in skills), "All skills should be strings"
            assert all(len(skill.strip()) > 0 for skill in skills), "All skills should be non-empty"
            
            # 4. Resume model creation should include all required fields
            resume = analyzer.create_resume_model(
                user_id=user_id,
                filename=filename,
                text_content=extracted_text,
                embeddings=embeddings,
                skills=skills
            )
            
            # Property: Resume model should always contain all required fields
            assert isinstance(resume, Resume), "Should return Resume object"
            assert resume.user_id == user_id, "User ID should be preserved"
            assert resume.filename == filename, "Filename should be preserved"
            assert resume.content_text == extracted_text, "Text content should be preserved"
            assert len(resume.embedding_vector) == 1536, "Embedding vector should have correct dimension"
            assert isinstance(resume.skills, list), "Skills should be list"
            assert isinstance(resume.experience_years, int), "Experience years should be integer"
            assert resume.experience_years >= 0, "Experience years should be non-negative"
            assert resume.education_level in ['PhD', 'Masters', 'Bachelors', 'Associate', 'Unknown'], "Education level should be valid"
            assert isinstance(resume.career_focus, str), "Career focus should be string"
            assert len(resume.career_focus) > 0, "Career focus should be non-empty"
            assert isinstance(resume.upload_timestamp, str), "Upload timestamp should be string"
            
            # 5. OpenSearch storage should handle the data properly
            metadata = {
                'filename': resume.filename,
                'skills': resume.skills,
                'experience_years': resume.experience_years,
                'education_level': resume.education_level,
                'career_focus': resume.career_focus
            }
            
            doc_id = analyzer.store_to_opensearch(
                user_id=user_id,
                embeddings=embeddings,
                metadata=metadata
            )
            
            # Property: OpenSearch storage should return valid document ID
            assert isinstance(doc_id, str), "Document ID should be string"
            assert len(doc_id) > 0, "Document ID should be non-empty"
    
    @given(
        file_extension=st.sampled_from(['.pdf', '.docx', '.doc', '.txt']),
        text_content=st.text(min_size=50, max_size=2000)
    )
    @settings(max_examples=5, deadline=15000)
    def test_supported_file_formats_processing(self, file_extension, text_content):
        """
        Property: All supported file formats should be processed successfully
        **Validates: Requirements 2.1**
        """
        
        with patch('boto3.client') as mock_boto_client:
            # Setup mocks for different file types
            mock_textract = Mock()
            mock_s3 = Mock()
            
            if file_extension == '.txt':
                # Text files are read directly from S3
                mock_s3.get_object.return_value = {'Body': Mock(read=lambda: text_content.encode())}
            else:
                # Other formats use Textract
                mock_textract.detect_document_text.return_value = {
                    'Blocks': [
                        {'BlockType': 'LINE', 'Text': line}
                        for line in text_content.split('\n')
                    ]
                }
            
            mock_s3.head_object.return_value = {'ContentLength': 1024}
            
            def get_client(service_name):
                if service_name == 'textract':
                    return mock_textract
                elif service_name == 's3':
                    return mock_s3
                return Mock()
            
            mock_boto_client.side_effect = get_client
            
            analyzer = ResumeAnalyzer()
            
            # Test file processing
            bucket = 'test-bucket'
            key = f'test-file{file_extension}'
            
            extracted_text = analyzer.process_document_from_s3(bucket, key)
            
            # Property: All supported formats should extract valid text
            assert isinstance(extracted_text, str), f"Should extract text from {file_extension}"
            assert len(extracted_text) > 0, f"Should extract non-empty text from {file_extension}"
    
    @given(
        skills_data=st.lists(
            st.fixed_dictionaries({
                'Text': st.text(min_size=2, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyz '),
                'Score': st.floats(min_value=0.7, max_value=1.0)
            }),
            min_size=1, max_size=10
        )
    )
    @settings(max_examples=5, deadline=10000)
    def test_skill_extraction_consistency(self, skills_data):
        """
        Property: Skill extraction should consistently identify high-confidence skills
        **Validates: Requirements 2.5**
        """
        
        with patch('boto3.client') as mock_boto_client:
            mock_comprehend = Mock()
            
            # Setup mock responses
            mock_comprehend.detect_key_phrases.return_value = {'KeyPhrases': skills_data}
            mock_comprehend.detect_entities.return_value = {'Entities': []}
            
            mock_boto_client.return_value = mock_comprehend
            
            analyzer = ResumeAnalyzer()
            
            # Create test text containing the skills
            test_text = ' '.join([skill['Text'] for skill in skills_data])
            
            extracted_skills = analyzer.extract_skills_comprehend(test_text)
            
            # Property: High-confidence skills should be extracted
            assert isinstance(extracted_skills, list), "Should return list of skills"
            
            # All extracted skills should be from high-confidence phrases
            expected_skills = [skill['Text'] for skill in skills_data if skill['Score'] > 0.7]
            
            # At least some skills should be extracted if they pass the relevance filter
            relevant_expected = [skill for skill in expected_skills if analyzer._is_relevant_skill(skill)]
            if relevant_expected:
                assert len(extracted_skills) > 0, "Should extract at least some relevant high-confidence skills"


if __name__ == "__main__":
    # Run the property tests
    pytest.main([__file__, "-v", "--tb=short"])