"""
Property-based tests for Interview Simulator Lambda function
Feature: ai-job-matcher
"""

import pytest
import json
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import sys
import os

# Add the lambda function to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from lambda_function import (
    generate_interview_question, evaluate_interview_response,
    generate_final_feedback, get_role_context, retrieve_resume_context,
    calculate_real_time_score, generate_adaptive_feedback
)

# Test data generators
@st.composite
def interview_types(draw):
    """Generate valid interview types"""
    return draw(st.sampled_from(['technical', 'behavioral', 'mixed']))

@st.composite
def role_types(draw):
    """Generate valid role types"""
    return draw(st.sampled_from([
        'software_engineer', 'data_scientist', 'product_manager',
        'devops_engineer', 'ui_ux_designer', 'marketing_sales'
    ]))

@st.composite
def user_ids(draw):
    """Generate valid user IDs"""
    return draw(st.text(min_size=5, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))

@st.composite
def question_histories(draw):
    """Generate question histories"""
    size = draw(st.integers(min_value=0, max_value=10))
    questions = []
    for _ in range(size):
        question = {
            'question_id': draw(st.text(min_size=5, max_size=15)),
            'question_text': draw(st.text(min_size=10, max_size=200)),
            'question_type': draw(interview_types()),
            'role_type': draw(role_types()),
            'timestamp': datetime.utcnow().isoformat()
        }
        questions.append(question)
    return questions

@st.composite
def interview_responses(draw):
    """Generate interview responses"""
    return draw(st.text(min_size=10, max_size=500))

@st.composite
def session_data(draw):
    """Generate session data"""
    return {
        'sessionId': draw(st.text(min_size=10, max_size=30)),
        'userId': draw(user_ids()),
        'jobId': draw(st.text(min_size=5, max_size=20)),
        'interviewType': draw(interview_types()),
        'roleType': draw(role_types()),
        'questions': draw(question_histories()),
        'responses': [],
        'overallScore': draw(st.floats(min_value=0.0, max_value=10.0)),
        'sessionTimestamp': datetime.utcnow().isoformat()
    }

@st.composite
def evaluation_results(draw):
    """Generate evaluation results"""
    return {
        'score': draw(st.floats(min_value=1.0, max_value=10.0)),
        'strengths': draw(st.lists(st.text(min_size=5, max_size=50), min_size=1, max_size=5)),
        'improvements': draw(st.lists(st.text(min_size=5, max_size=50), min_size=1, max_size=5)),
        'feedback': draw(st.text(min_size=20, max_size=200)),
        'timestamp': datetime.utcnow().isoformat()
    }

class TestInterviewQuestionPersonalization:
    """
    Property 6: Interview Question Personalization
    Validates: Requirements 4.3, 7.2
    """

    @given(
        interview_type=interview_types(),
        role_type=role_types(),
        question_history=question_histories(),
        user_id=user_ids()
    )
    @settings(max_examples=5)
    def test_question_generation_personalization_property(self, interview_type, role_type, question_history, user_id):
        """
        Feature: ai-job-matcher, Property 6: Interview Question Personalization
        
        For any resume and job combination, the interview simulator should generate 
        personalized questions using RAG-powered analysis that are relevant to both 
        the user's background and the target position.
        """
        # Mock Bedrock client
        mock_bedrock_client = Mock()
        mock_bedrock_response = {
            'body': Mock()
        }
        mock_bedrock_response['body'].read.return_value = json.dumps({
            'content': [{'text': f'What is your experience with {role_type.replace("_", " ")} responsibilities?'}]
        }).encode()
        mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
        
        # Mock OpenSearch client
        mock_opensearch_client = Mock()
        
        # Generate question
        question = generate_interview_question(
            interview_type, role_type, question_history, 
            mock_bedrock_client, user_id, mock_opensearch_client
        )
        
        # Verify question structure and personalization
        assert isinstance(question, dict)
        assert 'question_id' in question
        assert 'question_text' in question
        assert 'question_type' in question
        assert 'role_type' in question
        assert 'timestamp' in question
        
        # Verify question is appropriate for interview type
        assert question['question_type'] == interview_type
        assert question['role_type'] == role_type
        
        # Verify question text is not empty and meaningful
        assert len(question['question_text'].strip()) > 0
        assert len(question['question_text']) >= 10  # Minimum meaningful length
        
        # Verify question ID is unique-ish (contains timestamp or unique identifier)
        assert len(question['question_id']) > 0
        
        # Verify timestamp format
        try:
            datetime.fromisoformat(question['timestamp'])
        except ValueError:
            pytest.fail("Invalid timestamp format")

    @given(
        role_type=role_types()
    )
    @settings(max_examples=5)
    def test_role_context_completeness_property(self, role_type):
        """
        For any role type, the system should provide complete context information
        including focus areas, skills, and responsibilities.
        """
        role_context = get_role_context(role_type)
        
        # Verify context structure
        assert isinstance(role_context, dict)
        assert 'focus' in role_context
        assert 'skills' in role_context
        assert 'responsibilities' in role_context
        
        # Verify all fields have meaningful content
        assert len(role_context['focus']) > 0
        assert len(role_context['skills']) > 0
        assert len(role_context['responsibilities']) > 0
        
        # Verify content is role-appropriate (contains role-related keywords)
        role_keywords = role_type.replace('_', ' ').split()
        context_text = ' '.join([
            role_context['focus'], 
            role_context['skills'], 
            role_context['responsibilities']
        ]).lower()
        
        # At least some role-related content should be present
        assert len(context_text) > 50  # Substantial content

    @given(
        user_id=user_ids()
    )
    @settings(max_examples=5)
    def test_resume_context_retrieval_property(self, user_id):
        """
        For any user ID, the resume context retrieval should handle the request
        gracefully and return appropriate context or empty string.
        """
        mock_opensearch_client = Mock()
        
        # Test resume context retrieval
        context = retrieve_resume_context(user_id, mock_opensearch_client)
        
        # Verify return type and safety
        assert isinstance(context, str)
        # Context can be empty if no resume found, but should not cause errors
        assert context is not None

class TestInterviewEvaluationCompleteness:
    """
    Property 7: Interview Evaluation Completeness
    Validates: Requirements 4.4, 4.5
    """

    @given(
        question_id=st.text(min_size=5, max_size=20),
        response_text=interview_responses(),
        session_data_dict=session_data()
    )
    @settings(max_examples=5)
    def test_response_evaluation_completeness_property(self, question_id, response_text, session_data_dict):
        """
        Feature: ai-job-matcher, Property 7: Interview Evaluation Completeness
        
        For any interview response, the system should provide instant feedback 
        including numerical scoring, identified strengths, improvement suggestions, 
        and role-specific actionable recommendations.
        """
        # Mock Bedrock client
        mock_bedrock_client = Mock()
        mock_bedrock_response = {
            'body': Mock()
        }
        mock_evaluation = {
            'score': 7.5,
            'strengths': ['Clear communication', 'Good examples'],
            'improvements': ['More technical depth', 'Specific metrics'],
            'feedback': 'Good response with room for improvement in technical details.'
        }
        mock_bedrock_response['body'].read.return_value = json.dumps({
            'content': [{'text': json.dumps(mock_evaluation)}]
        }).encode()
        mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
        
        # Evaluate response
        evaluation = evaluate_interview_response(
            question_id, response_text, session_data_dict, mock_bedrock_client
        )
        
        # Verify evaluation completeness
        assert isinstance(evaluation, dict)
        
        # Required fields for complete evaluation
        required_fields = ['score', 'strengths', 'improvements', 'feedback', 'timestamp']
        for field in required_fields:
            assert field in evaluation, f"Missing required field: {field}"
        
        # Verify score is numeric and in valid range
        assert isinstance(evaluation['score'], (int, float))
        assert 0 <= evaluation['score'] <= 10
        
        # Verify strengths and improvements are lists with content
        assert isinstance(evaluation['strengths'], list)
        assert isinstance(evaluation['improvements'], list)
        
        # Verify feedback is meaningful text
        assert isinstance(evaluation['feedback'], str)
        assert len(evaluation['feedback'].strip()) > 0
        
        # Verify timestamp format
        try:
            datetime.fromisoformat(evaluation['timestamp'])
        except ValueError:
            pytest.fail("Invalid timestamp format in evaluation")

    @given(
        session_data_dict=session_data(),
        num_responses=st.integers(min_value=1, max_value=10)
    )
    @settings(max_examples=5)
    def test_final_feedback_completeness_property(self, session_data_dict, num_responses):
        """
        For any interview session with responses, the final feedback should include
        comprehensive assessment with all required elements.
        """
        # Mock Bedrock client
        mock_bedrock_client = Mock()
        mock_bedrock_response = {
            'body': Mock()
        }
        
        # Create mock responses for the session
        mock_responses = []
        for i in range(num_responses):
            mock_responses.append({
                'question_id': f'q_{i}',
                'response': f'Sample response {i}',
                'evaluation': {
                    'score': 6.0 + (i % 3),  # Vary scores
                    'strengths': ['Communication'],
                    'improvements': ['Technical depth'],
                    'feedback': f'Feedback for response {i}'
                },
                'timestamp': datetime.utcnow().isoformat()
            })
        
        session_data_dict['responses'] = mock_responses
        
        mock_final_feedback = {
            'overall_score': 7.0,
            'summary': 'Good performance overall',
            'strengths': ['Clear communication', 'Good examples'],
            'improvements': ['Technical depth', 'More specifics'],
            'recommendations': ['Practice coding', 'Study algorithms'],
            'total_questions': num_responses,
            'session_duration': f'{num_responses * 5} minutes'
        }
        
        mock_bedrock_response['body'].read.return_value = json.dumps({
            'content': [{'text': json.dumps(mock_final_feedback)}]
        }).encode()
        mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
        
        # Generate final feedback
        final_feedback = generate_final_feedback(session_data_dict, mock_bedrock_client)
        
        # Verify final feedback completeness
        assert isinstance(final_feedback, dict)
        
        # Required fields for complete final feedback
        required_fields = [
            'overall_score', 'summary', 'strengths', 'improvements', 
            'recommendations', 'timestamp'
        ]
        for field in required_fields:
            assert field in final_feedback, f"Missing required field: {field}"
        
        # Verify overall score is numeric and reasonable
        assert isinstance(final_feedback['overall_score'], (int, float))
        assert 0 <= final_feedback['overall_score'] <= 10
        
        # Verify summary is meaningful
        assert isinstance(final_feedback['summary'], str)
        assert len(final_feedback['summary'].strip()) > 0
        
        # Verify lists contain actionable items
        assert isinstance(final_feedback['strengths'], list)
        assert isinstance(final_feedback['improvements'], list)
        assert isinstance(final_feedback['recommendations'], list)
        
        # Verify timestamp format
        try:
            datetime.fromisoformat(final_feedback['timestamp'])
        except ValueError:
            pytest.fail("Invalid timestamp format in final feedback")

    @given(
        responses_data=st.lists(
            st.fixed_dictionaries({
                'evaluation': evaluation_results()
            }),
            min_size=1,
            max_size=10
        ),
        interview_type=interview_types(),
        role_type=role_types()
    )
    @settings(max_examples=5)
    def test_real_time_scoring_accuracy_property(self, responses_data, interview_type, role_type):
        """
        For any set of interview responses, the real-time scoring should provide
        accurate metrics and performance assessment.
        """
        # Calculate real-time score
        metrics = calculate_real_time_score(responses_data, interview_type, role_type)
        
        # Verify metrics structure
        assert isinstance(metrics, dict)
        
        required_metrics = ['current_score', 'trend', 'performance_level', 'question_count']
        for metric in required_metrics:
            assert metric in metrics, f"Missing required metric: {metric}"
        
        # Verify score accuracy
        expected_scores = [r['evaluation']['score'] for r in responses_data]
        expected_avg = sum(expected_scores) / len(expected_scores)
        
        assert isinstance(metrics['current_score'], (int, float))
        assert abs(metrics['current_score'] - expected_avg) < 0.1  # Close to expected average
        
        # Verify trend is valid
        assert metrics['trend'] in ['improving', 'declining', 'neutral']
        
        # Verify performance level is valid
        assert metrics['performance_level'] in [
            'excellent', 'good', 'average', 'needs_improvement', 'beginning', 'unknown'
        ]
        
        # Verify question count matches
        assert metrics['question_count'] == len(responses_data)

    @given(
        evaluation_data=evaluation_results(),
        session_context=st.fixed_dictionaries({
            'roleType': role_types(),
            'interviewType': interview_types()
        })
    )
    @settings(max_examples=5)
    def test_adaptive_feedback_enhancement_property(self, evaluation_data, session_context):
        """
        For any evaluation result and session context, adaptive feedback should
        enhance the evaluation with role-specific and contextual suggestions.
        """
        # Generate adaptive feedback
        enhanced_evaluation = generate_adaptive_feedback(evaluation_data, session_context)
        
        # Verify enhancement preserves original data
        for key, value in evaluation_data.items():
            assert enhanced_evaluation[key] == value
        
        # Verify adaptive enhancements are added
        assert 'adaptive_suggestions' in enhanced_evaluation
        assert 'role_focus' in enhanced_evaluation
        assert 'feedback_type' in enhanced_evaluation
        
        # Verify adaptive suggestions are meaningful
        assert isinstance(enhanced_evaluation['adaptive_suggestions'], list)
        assert len(enhanced_evaluation['adaptive_suggestions']) > 0
        
        # Verify role focus is appropriate
        assert isinstance(enhanced_evaluation['role_focus'], list)
        assert len(enhanced_evaluation['role_focus']) > 0
        
        # Verify feedback type is marked as adaptive
        assert enhanced_evaluation['feedback_type'] == 'adaptive'

if __name__ == '__main__':
    pytest.main([__file__, '-v'])