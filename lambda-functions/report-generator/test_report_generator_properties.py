"""
Property-based tests for Report Generator Lambda function
Tests universal properties that should hold for all report generation scenarios
"""

import pytest
import json
import boto3
from moto import mock_aws
from hypothesis import given, strategies as st, settings, HealthCheck
from hypothesis.strategies import composite
from datetime import datetime, timedelta
import os
from unittest.mock import patch, MagicMock

# Import the lambda function
from lambda_function import (
    lambda_handler, 
    generate_job_match_report,
    generate_interview_report,
    generate_comprehensive_report,
    ReportGeneratorService
)

# Test data generators
@composite
def generate_user_id(draw):
    """Generate valid user IDs"""
    return draw(st.text(min_size=8, max_size=36, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))))

@composite
def generate_report_type(draw):
    """Generate valid report types"""
    return draw(st.sampled_from(['job_match', 'interview_performance', 'comprehensive']))

@composite
def generate_job_match_data(draw):
    """Generate job match data for testing"""
    num_jobs = draw(st.integers(min_value=0, max_value=5))  # Reduced from 100 to 5
    jobs = []
    
    for _ in range(num_jobs):
        job = {
            'job_id': draw(st.text(min_size=5, max_size=10)),  # Reduced max size
            'title': draw(st.text(min_size=5, max_size=20)),   # Reduced max size
            'company': draw(st.text(min_size=3, max_size=15)), # Reduced max size
            'location': draw(st.text(min_size=3, max_size=15)), # Reduced max size
            'compatibility_score': draw(st.floats(min_value=0.0, max_value=10.0)),
            'reasoning': draw(st.text(min_size=10, max_size=50)), # Reduced max size
            'skill_matches': draw(st.lists(st.text(min_size=2, max_size=10), min_size=0, max_size=3)), # Reduced sizes
            'skill_gaps': draw(st.lists(st.text(min_size=2, max_size=10), min_size=0, max_size=3)), # Reduced sizes
            'salary_min': draw(st.integers(min_value=30000, max_value=200000)),
            'salary_max': draw(st.integers(min_value=50000, max_value=300000)),
            'remote_option': draw(st.booleans()),
            'created_at': datetime.utcnow().isoformat()
        }
        jobs.append(job)
    
    return jobs

@composite
def generate_interview_session_data(draw):
    """Generate interview session data for testing"""
    num_sessions = draw(st.integers(min_value=0, max_value=3))  # Reduced from 50 to 3
    sessions = []
    
    for _ in range(num_sessions):
        session = {
            'sessionId': draw(st.text(min_size=10, max_size=15)),  # Reduced max size
            'userId': draw(st.text(min_size=8, max_size=20)),      # Reduced max size
            'interviewType': draw(st.sampled_from(['technical', 'behavioral', 'mixed'])),
            'roleType': draw(st.sampled_from(['Software Engineer', 'Data Scientist', 'PM', 'DevOps', 'UI/UX'])),
            'overallScore': draw(st.floats(min_value=0.0, max_value=10.0)),
            'status': draw(st.sampled_from(['completed', 'in_progress', 'cancelled'])),
            'sessionTimestamp': datetime.utcnow().isoformat(),
            'durationMinutes': draw(st.integers(min_value=15, max_value=120)),
            'responses': draw(st.lists(
                st.fixed_dictionaries({
                    'questionType': st.sampled_from(['technical', 'behavioral', 'coding']),
                    'score': st.floats(min_value=0.0, max_value=10.0)
                }),
                min_size=0, max_size=3  # Reduced from 10 to 3
            )),
            'feedback': {
                'strengths': draw(st.lists(st.text(min_size=5, max_size=20), min_size=0, max_size=2)),  # Reduced sizes
                'improvementAreas': draw(st.lists(st.text(min_size=5, max_size=20), min_size=0, max_size=2)),  # Reduced sizes
                'summary': draw(st.text(min_size=10, max_size=50))  # Reduced max size
            }
        }
        sessions.append(session)
    
    return sessions

@composite
def generate_user_profile_data(draw):
    """Generate user profile data for testing"""
    return {
        'skill_distribution': draw(st.dictionaries(
            st.text(min_size=2, max_size=20),
            st.lists(st.text(min_size=2, max_size=20), min_size=1, max_size=5),
            min_size=0, max_size=10
        )),
        'experience_level': draw(st.sampled_from(['Entry Level', 'Junior', 'Mid-Level', 'Senior', 'Lead'])),
        'preferred_locations': draw(st.lists(st.text(min_size=3, max_size=30), min_size=0, max_size=5)),
        'salary_expectations': draw(st.text(min_size=5, max_size=30)),
        'career_focus': draw(st.text(min_size=5, max_size=50)),
        'education_level': draw(st.sampled_from(['High School', 'Bachelor\'s', 'Master\'s', 'PhD']))
    }

class TestReportGeneratorProperties:
    """Property-based tests for report generator functionality"""
    
    def setup_method(self):
        """Set up test environment"""
        os.environ['REPORTS_BUCKET'] = 'test-reports-bucket'
        os.environ['USER_SESSIONS_TABLE'] = 'test-user-sessions'
        os.environ['INTERVIEW_SESSIONS_TABLE'] = 'test-interview-sessions'
        os.environ['RDS_CLUSTER_ARN'] = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        os.environ['RDS_SECRET_ARN'] = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        os.environ['RDS_DATABASE'] = 'test_db'

    @given(
        user_id=generate_user_id(),
        report_type=generate_report_type(),
        job_matches=generate_job_match_data(),
        user_profile=generate_user_profile_data()
    )
    @settings(max_examples=10, deadline=None)
    def test_property_8_report_generation_completeness(self, user_id, report_type, job_matches, user_profile):
        """
        **Feature: ai-job-matcher, Property 8: Report Generation Completeness**
        **Validates: Requirements 5.1, 5.2**
        
        For any user data (job matches or interview sessions), the report generator should include 
        all required elements: compatibility scores, reasoning, performance metrics, strengths, 
        improvement areas, and actionable next steps.
        """
        with mock_aws():
            # Mock AWS services
            with patch('lambda_function.boto3') as mock_boto3:
                # Mock RDS client
                mock_rds_client = MagicMock()
                mock_rds_response = {
                    'records': []
                }
                
                # Convert job matches to RDS format
                for job in job_matches:
                    record = [
                        {'stringValue': job['job_id']},
                        {'stringValue': job['title']},
                        {'stringValue': job['company']},
                        {'stringValue': job['location']},
                        {'longValue': job.get('salary_min', 0)},
                        {'longValue': job.get('salary_max', 0)},
                        {'booleanValue': job.get('remote_option', False)},
                        {'doubleValue': job['compatibility_score']},
                        {'stringValue': job['reasoning']},
                        {'stringValue': json.dumps(job['skill_matches'])},
                        {'stringValue': json.dumps(job['skill_gaps'])},
                        {'stringValue': job['created_at']}
                    ]
                    mock_rds_response['records'].append(record)
                
                mock_rds_client.execute_statement.return_value = mock_rds_response
                
                # Mock user profile response
                profile_response = {
                    'records': [[
                        {'stringValue': json.dumps(user_profile.get('skill_distribution', {}))},
                        {'stringValue': user_profile.get('experience_level', 'Not specified')},
                        {'stringValue': json.dumps(user_profile.get('preferred_locations', []))},
                        {'stringValue': user_profile.get('salary_expectations', 'Not specified')},
                        {'stringValue': user_profile.get('career_focus', 'Not specified')},
                        {'stringValue': user_profile.get('education_level', 'Not specified')}
                    ]]
                }
                
                # Mock Bedrock client for recommendations
                mock_bedrock_client = MagicMock()
                mock_bedrock_response = {
                    'body': MagicMock()
                }
                mock_bedrock_response['body'].read.return_value = json.dumps({
                    'content': [{
                        'text': """
                        1. Focus on developing the most common skill gaps
                        2. Apply to your top compatibility matches
                        3. Practice interview skills regularly
                        4. Update your resume with recent achievements
                        5. Network with professionals in target companies
                        """
                    }]
                }).encode()
                mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
                
                # Mock DynamoDB table
                mock_dynamodb_table = MagicMock()
                mock_dynamodb_table.query.return_value = {'Items': []}
                
                # Configure boto3 mocks
                mock_boto3.resource.return_value.Table.return_value = mock_dynamodb_table
                mock_boto3.client.side_effect = lambda service: {
                    'rds-data': mock_rds_client,
                    'bedrock-runtime': mock_bedrock_client,
                    's3': MagicMock(),
                    'cloudwatch': MagicMock()
                }.get(service, MagicMock())
                
                # Create report service
                report_service = ReportGeneratorService()
                report_service.rds_client = mock_rds_client
                report_service.bedrock_client = mock_bedrock_client
                
                # Set up different RDS responses for different queries
                def mock_execute_statement(*args, **kwargs):
                    sql = kwargs.get('sql', '')
                    if 'user_profiles' in sql:
                        return profile_response
                    elif 'job_applications' in sql:
                        return {'records': []}  # Empty application history
                    else:
                        return mock_rds_response
                
                mock_rds_client.execute_statement.side_effect = mock_execute_statement
                
                # Generate report based on type
                if report_type == 'job_match':
                    report_data = generate_job_match_report(user_id, report_service, True, {})
                elif report_type == 'interview_performance':
                    report_data = generate_interview_report(user_id, report_service, True, {})
                else:  # comprehensive
                    report_data = generate_comprehensive_report(user_id, report_service, True, {})
                
                # Property: Report must contain all required elements
                assert report_data is not None, "Report data should not be None"
                assert isinstance(report_data, dict), "Report data should be a dictionary"
                
                # Universal required fields
                assert 'user_id' in report_data, "Report must include user_id"
                assert 'report_type' in report_data, "Report must include report_type"
                assert 'generated_at' in report_data, "Report must include generated_at timestamp"
                
                assert report_data['user_id'] == user_id, "Report user_id must match input"
                assert report_data['report_type'] == report_type, "Report type must match input"
                
                # Type-specific required elements
                if report_type == 'job_match':
                    # Job match reports must have summary and recommendations
                    assert 'summary' in report_data, "Job match report must include summary"
                    assert 'top_matches' in report_data, "Job match report must include top_matches"
                    assert 'recommendations' in report_data, "Job match report must include recommendations"
                    
                    # Summary must have compatibility metrics
                    summary = report_data['summary']
                    assert 'total_jobs_analyzed' in summary, "Summary must include total_jobs_analyzed"
                    assert 'average_compatibility_score' in summary, "Summary must include average_compatibility_score"
                    
                    # Each top match must have required fields
                    for match in report_data['top_matches']:
                        assert 'job_id' in match, "Each match must have job_id"
                        assert 'compatibility_score' in match, "Each match must have compatibility_score"
                        assert 'reasoning' in match, "Each match must have reasoning"
                        
                        # Compatibility score must be valid
                        score = match['compatibility_score']
                        assert isinstance(score, (int, float)), "Compatibility score must be numeric"
                        assert 0 <= score <= 10, f"Compatibility score {score} must be between 0 and 10"
                    
                    # Must have actionable recommendations
                    assert isinstance(report_data['recommendations'], list), "Recommendations must be a list"
                    assert len(report_data['recommendations']) > 0, "Must provide at least one recommendation"
                    
                elif report_type == 'interview_performance':
                    # Interview reports must have performance metrics and feedback
                    assert 'summary' in report_data, "Interview report must include summary"
                    assert 'strengths' in report_data, "Interview report must include strengths"
                    assert 'improvement_areas' in report_data, "Interview report must include improvement_areas"
                    assert 'recommendations' in report_data, "Interview report must include recommendations"
                    
                    # Summary must have performance metrics
                    summary = report_data['summary']
                    assert 'total_sessions' in summary, "Summary must include total_sessions"
                    assert 'average_score' in summary, "Summary must include average_score"
                    
                    # Performance metrics must be valid
                    if summary['average_score'] is not None:
                        avg_score = summary['average_score']
                        assert isinstance(avg_score, (int, float)), "Average score must be numeric"
                        assert 0 <= avg_score <= 10, f"Average score {avg_score} must be between 0 and 10"
                    
                    # Must have actionable feedback
                    assert isinstance(report_data['recommendations'], list), "Recommendations must be a list"
                    
                elif report_type == 'comprehensive':
                    # Comprehensive reports must combine both types
                    assert 'job_matching' in report_data, "Comprehensive report must include job_matching"
                    assert 'interview_performance' in report_data, "Comprehensive report must include interview_performance"
                    assert 'overall_insights' in report_data, "Comprehensive report must include overall_insights"
                    
                    # Each sub-report must be complete
                    job_section = report_data['job_matching']
                    interview_section = report_data['interview_performance']
                    
                    assert 'summary' in job_section, "Job section must have summary"
                    assert 'summary' in interview_section, "Interview section must have summary"
                    
                    # Overall insights must provide career guidance
                    insights = report_data['overall_insights']
                    assert 'career_readiness_score' in insights, "Must include career readiness score"
                    assert 'recommended_next_steps' in insights, "Must include recommended next steps"
                    
                    # Career readiness score must be valid
                    readiness_score = insights['career_readiness_score']
                    assert isinstance(readiness_score, (int, float)), "Career readiness score must be numeric"
                    assert 0 <= readiness_score <= 10, f"Career readiness score {readiness_score} must be between 0 and 10"

    @given(
        user_id=generate_user_id(),
        interview_sessions=generate_interview_session_data()
    )
    @settings(max_examples=10, deadline=None)
    def test_interview_report_completeness_with_sessions(self, user_id, interview_sessions):
        """
        Test that interview reports are complete when session data is available
        """
        with mock_aws():
            with patch('lambda_function.boto3') as mock_boto3:
                # Mock DynamoDB table with session data
                mock_dynamodb_table = MagicMock()
                mock_dynamodb_table.query.return_value = {'Items': interview_sessions}
                
                # Mock Bedrock client
                mock_bedrock_client = MagicMock()
                mock_bedrock_response = {
                    'body': MagicMock()
                }
                mock_bedrock_response['body'].read.return_value = json.dumps({
                    'content': [{
                        'text': """
                        1. Practice technical problem-solving
                        2. Improve behavioral question responses
                        3. Work on time management
                        """
                    }]
                }).encode()
                mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
                
                # Configure boto3 mocks
                mock_boto3.resource.return_value.Table.return_value = mock_dynamodb_table
                mock_boto3.client.return_value = mock_bedrock_client
                
                # Create report service
                report_service = ReportGeneratorService()
                report_service.bedrock_client = mock_bedrock_client
                report_service.interview_sessions_table = mock_dynamodb_table
                
                # Generate interview report
                report_data = generate_interview_report(user_id, report_service, True, {})
                
                # Verify completeness when sessions exist
                if interview_sessions:
                    completed_sessions = [s for s in interview_sessions if s.get('status') == 'completed']
                    
                    if completed_sessions:
                        # Should have detailed performance analysis
                        assert 'performance_by_type' in report_data, "Should analyze performance by interview type"
                        assert 'performance_by_role' in report_data, "Should analyze performance by role type"
                        
                        # Should extract insights from actual feedback
                        assert 'strengths' in report_data, "Should identify strengths from feedback"
                        assert 'improvement_areas' in report_data, "Should identify improvement areas"
                        
                        # Performance metrics should reflect actual data
                        summary = report_data['summary']
                        assert summary['completed_sessions'] == len(completed_sessions), "Should count completed sessions correctly"
                        
                        # Should have session details when requested
                        if 'session_details' in report_data:
                            details = report_data['session_details']
                            assert isinstance(details, list), "Session details should be a list"
                            for detail in details:
                                assert 'session_id' in detail, "Each session detail must have session_id"
                                assert 'score' in detail, "Each session detail must have score"

    @given(
        user_id=generate_user_id(),
        report_type=generate_report_type(),
        export_format=st.sampled_from(['json', 'pdf']),
        job_matches=generate_job_match_data()
    )
    @settings(max_examples=5, deadline=None, suppress_health_check=[HealthCheck.data_too_large])
    def test_property_9_export_format_consistency(self, user_id, report_type, export_format, job_matches):
        """
        **Feature: ai-job-matcher, Property 9: Export Format Consistency**
        **Validates: Requirements 5.3**
        
        For any generated report, the export function should produce valid JSON format 
        containing comprehensive data that accurately represents all report elements.
        """
        with mock_aws():
            with patch('lambda_function.boto3') as mock_boto3:
                # Mock S3 client
                mock_s3_client = MagicMock()
                mock_s3_client.put_object.return_value = {}
                mock_s3_client.generate_presigned_url.return_value = f"https://test-bucket.s3.amazonaws.com/reports/{user_id}/test_report.{export_format}"
                
                # Mock RDS client
                mock_rds_client = MagicMock()
                mock_rds_response = {
                    'records': []
                }
                
                # Convert job matches to RDS format
                for job in job_matches:
                    record = [
                        {'stringValue': job['job_id']},
                        {'stringValue': job['title']},
                        {'stringValue': job['company']},
                        {'stringValue': job['location']},
                        {'longValue': job.get('salary_min', 0)},
                        {'longValue': job.get('salary_max', 0)},
                        {'booleanValue': job.get('remote_option', False)},
                        {'doubleValue': job['compatibility_score']},
                        {'stringValue': job['reasoning']},
                        {'stringValue': json.dumps(job['skill_matches'])},
                        {'stringValue': json.dumps(job['skill_gaps'])},
                        {'stringValue': job['created_at']}
                    ]
                    mock_rds_response['records'].append(record)
                
                # Mock user profile response
                profile_response = {
                    'records': [[
                        {'stringValue': '{}'},
                        {'stringValue': 'Mid-Level'},
                        {'stringValue': '[]'},
                        {'stringValue': '$80,000 - $120,000'},
                        {'stringValue': 'Software Development'},
                        {'stringValue': 'Bachelor\'s'}
                    ]]
                }
                
                # Mock Bedrock client
                mock_bedrock_client = MagicMock()
                mock_bedrock_response = {
                    'body': MagicMock()
                }
                mock_bedrock_response['body'].read.return_value = json.dumps({
                    'content': [{
                        'text': """
                        1. Focus on developing key skills
                        2. Apply to top matches
                        3. Practice interviews
                        """
                    }]
                }).encode()
                mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
                
                # Mock DynamoDB
                mock_dynamodb_table = MagicMock()
                mock_dynamodb_table.query.return_value = {'Items': []}
                mock_dynamodb_table.put_item.return_value = {}
                
                # Mock CloudWatch
                mock_cloudwatch_client = MagicMock()
                mock_cloudwatch_client.put_metric_data.return_value = {}
                
                # Configure boto3 mocks
                def mock_client(service):
                    if service == 'rds-data':
                        return mock_rds_client
                    elif service == 'bedrock-runtime':
                        return mock_bedrock_client
                    elif service == 's3':
                        return mock_s3_client
                    elif service == 'cloudwatch':
                        return mock_cloudwatch_client
                    else:
                        return MagicMock()
                
                mock_boto3.client.side_effect = mock_client
                mock_boto3.resource.return_value.Table.return_value = mock_dynamodb_table
                
                # Set up different RDS responses for different queries
                def mock_execute_statement(*args, **kwargs):
                    sql = kwargs.get('sql', '')
                    if 'user_profiles' in sql:
                        return profile_response
                    elif 'job_applications' in sql:
                        return {'records': []}
                    else:
                        return mock_rds_response
                
                mock_rds_client.execute_statement.side_effect = mock_execute_statement
                
                # Create report service
                report_service = ReportGeneratorService()
                report_service.rds_client = mock_rds_client
                report_service.bedrock_client = mock_bedrock_client
                report_service.s3_client = mock_s3_client
                report_service.reports_bucket = 'test-reports-bucket'
                
                # Generate report data first
                if report_type == 'job_match':
                    report_data = generate_job_match_report(user_id, report_service, True, {})
                elif report_type == 'interview_performance':
                    report_data = generate_interview_report(user_id, report_service, True, {})
                else:  # comprehensive
                    report_data = generate_comprehensive_report(user_id, report_service, True, {})
                
                # Import the export function
                from lambda_function import export_report_to_s3
                
                # Test export functionality
                export_url = export_report_to_s3(
                    report_data, export_format, user_id, report_type, 
                    mock_s3_client, 'test-reports-bucket'
                )
                
                # Property: Export must produce valid format
                assert export_url is not None, "Export should return a valid URL"
                assert isinstance(export_url, str), "Export URL should be a string"
                assert export_url.startswith('https://'), "Export URL should be a valid HTTPS URL"
                
                # Verify S3 put_object was called
                mock_s3_client.put_object.assert_called_once()
                put_call_args = mock_s3_client.put_object.call_args
                
                # Check S3 key structure
                s3_key = put_call_args[1]['Key']
                assert s3_key.startswith(f'reports/{user_id}/'), f"S3 key should start with reports/{user_id}/"
                assert s3_key.endswith(f'.{export_format}'), f"S3 key should end with .{export_format}"
                
                # Check content type
                content_type = put_call_args[1]['ContentType']
                if export_format == 'json':
                    assert content_type == 'application/json', "JSON exports should have application/json content type"
                elif export_format == 'pdf':
                    assert content_type == 'application/pdf', "PDF exports should have application/pdf content type"
                
                # Check metadata
                metadata = put_call_args[1]['Metadata']
                assert 'user_id' in metadata, "Export metadata should include user_id"
                assert 'report_type' in metadata, "Export metadata should include report_type"
                assert 'export_format' in metadata, "Export metadata should include export_format"
                assert 'generated_at' in metadata, "Export metadata should include generated_at"
                
                assert metadata['user_id'] == user_id, "Metadata user_id should match input"
                assert metadata['report_type'] == report_type, "Metadata report_type should match input"
                assert metadata['export_format'] == export_format, "Metadata export_format should match input"
                
                # Check exported content
                exported_content = put_call_args[1]['Body']
                assert exported_content is not None, "Exported content should not be None"
                
                if export_format == 'json':
                    # For JSON exports, verify the content is valid JSON and contains all report data
                    if isinstance(exported_content, bytes):
                        content_str = exported_content.decode('utf-8')
                    else:
                        content_str = exported_content
                    
                    # Should be valid JSON
                    try:
                        exported_data = json.loads(content_str)
                    except json.JSONDecodeError:
                        pytest.fail("JSON export should contain valid JSON")
                    
                    # Should contain all original report data
                    assert isinstance(exported_data, dict), "JSON export should be a dictionary"
                    
                    # Check that key report elements are preserved
                    assert 'user_id' in exported_data, "JSON export should preserve user_id"
                    assert 'report_type' in exported_data, "JSON export should preserve report_type"
                    assert 'generated_at' in exported_data, "JSON export should preserve generated_at"
                    
                    assert exported_data['user_id'] == user_id, "JSON export user_id should match original"
                    assert exported_data['report_type'] == report_type, "JSON export report_type should match original"
                    
                    # Type-specific content checks
                    if report_type == 'job_match':
                        assert 'summary' in exported_data, "Job match JSON export should include summary"
                        assert 'top_matches' in exported_data, "Job match JSON export should include top_matches"
                        assert 'recommendations' in exported_data, "Job match JSON export should include recommendations"
                        
                        # Verify data integrity
                        original_summary = report_data['summary']
                        exported_summary = exported_data['summary']
                        assert exported_summary['total_jobs_analyzed'] == original_summary['total_jobs_analyzed'], "Summary data should be preserved"
                        
                    elif report_type == 'interview_performance':
                        assert 'summary' in exported_data, "Interview JSON export should include summary"
                        assert 'strengths' in exported_data, "Interview JSON export should include strengths"
                        assert 'improvement_areas' in exported_data, "Interview JSON export should include improvement_areas"
                        
                    elif report_type == 'comprehensive':
                        assert 'job_matching' in exported_data, "Comprehensive JSON export should include job_matching"
                        assert 'interview_performance' in exported_data, "Comprehensive JSON export should include interview_performance"
                        assert 'overall_insights' in exported_data, "Comprehensive JSON export should include overall_insights"
                
                elif export_format == 'pdf':
                    # For PDF exports, verify content exists and has reasonable structure
                    if isinstance(exported_content, bytes):
                        content_str = exported_content.decode('utf-8')
                    else:
                        content_str = exported_content
                    
                    # Should contain report information
                    assert len(content_str) > 0, "PDF export should not be empty"
                    assert report_type.replace('_', ' ').title() in content_str, "PDF should contain report type"
                    assert user_id in content_str, "PDF should contain user ID"
                
                # Verify pre-signed URL generation
                mock_s3_client.generate_presigned_url.assert_called_once()
                presigned_call_args = mock_s3_client.generate_presigned_url.call_args
                
                assert presigned_call_args[0][0] == 'get_object', "Should generate presigned URL for get_object"
                params = presigned_call_args[1]['Params']
                assert params['Bucket'] == 'test-reports-bucket', "Presigned URL should use correct bucket"
                assert params['Key'] == s3_key, "Presigned URL should use correct S3 key"
                
                expires_in = presigned_call_args[1]['ExpiresIn']
                assert expires_in > 0, "Presigned URL should have positive expiration time"
                assert expires_in <= 7200, "Presigned URL expiration should not exceed 2 hours"

    @given(
        user_id=generate_user_id(),
        interview_sessions=generate_interview_session_data(),
        job_matches=generate_job_match_data()
    )
    @settings(max_examples=5, deadline=None, suppress_health_check=[HealthCheck.data_too_large])
    def test_property_10_historical_data_persistence(self, user_id, interview_sessions, job_matches):
        """
        **Feature: ai-job-matcher, Property 10: Historical Data Persistence**
        **Validates: Requirements 5.4, 5.5**
        
        For any user activity (job searches, interviews, reports), the system should maintain 
        historical records that enable progress tracking over time without data loss.
        """
        with mock_aws():
            with patch('lambda_function.boto3') as mock_boto3:
                # Mock DynamoDB for interview sessions
                mock_interview_table = MagicMock()
                mock_interview_table.query.return_value = {'Items': interview_sessions}
                
                # Mock RDS client for job data
                mock_rds_client = MagicMock()
                
                # Create historical job matches with timestamps
                historical_records = []
                for i, job in enumerate(job_matches):
                    # Create records with different timestamps to simulate history
                    timestamp = (datetime.utcnow() - timedelta(days=i)).isoformat()
                    record = [
                        {'stringValue': job['job_id']},
                        {'stringValue': job['title']},
                        {'stringValue': job['company']},
                        {'stringValue': job['location']},
                        {'longValue': job.get('salary_min', 0)},
                        {'longValue': job.get('salary_max', 0)},
                        {'booleanValue': job.get('remote_option', False)},
                        {'doubleValue': job['compatibility_score']},
                        {'stringValue': job['reasoning']},
                        {'stringValue': json.dumps(job['skill_matches'])},
                        {'stringValue': json.dumps(job['skill_gaps'])},
                        {'stringValue': timestamp}
                    ]
                    historical_records.append(record)
                
                # Mock historical applications
                historical_applications = []
                for i in range(min(len(job_matches), 10)):  # Limit to 10 applications
                    app_timestamp = (datetime.utcnow() - timedelta(days=i*7)).isoformat()
                    app_record = [
                        {'stringValue': f'job_{i}'},
                        {'stringValue': app_timestamp},
                        {'stringValue': 'applied'},
                        {'stringValue': None},  # interview_date
                        {'stringValue': None},  # offer_date
                        {'longValue': None}     # salary_offered
                    ]
                    historical_applications.append(app_record)
                
                # Convert to expected dictionary format for the function
                historical_app_dicts = []
                for record in historical_applications:
                    app_dict = {
                        'job_id': record[0].get('stringValue'),
                        'applied_at': record[1].get('stringValue'),
                        'status': record[2].get('stringValue'),
                        'interview_date': record[3].get('stringValue'),
                        'offer_date': record[4].get('stringValue'),
                        'salary_offered': record[5].get('longValue')
                    }
                    historical_app_dicts.append(app_dict)
                
                # Mock user profile
                profile_response = {
                    'records': [[
                        {'stringValue': '{}'},
                        {'stringValue': 'Mid-Level'},
                        {'stringValue': '[]'},
                        {'stringValue': '$80,000 - $120,000'},
                        {'stringValue': 'Software Development'},
                        {'stringValue': 'Bachelor\'s'}
                    ]]
                }
                
                # Mock Bedrock client
                mock_bedrock_client = MagicMock()
                mock_bedrock_response = {
                    'body': MagicMock()
                }
                mock_bedrock_response['body'].read.return_value = json.dumps({
                    'content': [{
                        'text': """
                        {
                            "career_readiness_score": 7.5,
                            "market_positioning": "Strong mid-level candidate",
                            "top_skill_gaps": ["System Design", "Leadership", "Cloud Architecture"],
                            "recommended_next_steps": ["Apply to top matches", "Develop leadership skills", "Practice system design"],
                            "career_trajectory": "Positive growth trajectory",
                            "competitive_advantages": ["Strong technical skills", "Good communication"],
                            "priority_focus_areas": ["System design", "Leadership development"]
                        }
                        """
                    }]
                }).encode()
                mock_bedrock_client.invoke_model.return_value = mock_bedrock_response
                
                # Configure boto3 mocks
                def mock_client(service):
                    if service == 'rds-data':
                        return mock_rds_client
                    elif service == 'bedrock-runtime':
                        return mock_bedrock_client
                    else:
                        return MagicMock()
                
                mock_boto3.client.side_effect = mock_client
                mock_boto3.resource.return_value.Table.return_value = mock_interview_table
                
                # Set up different RDS responses for different queries
                def mock_execute_statement(*args, **kwargs):
                    sql = kwargs.get('sql', '')
                    if 'user_profiles' in sql:
                        return profile_response
                    elif 'job_applications' in sql:
                        return {'records': historical_applications}
                    elif 'job_matches' in sql:
                        return {'records': historical_records}
                    else:
                        return {'records': []}
                
                mock_rds_client.execute_statement.side_effect = mock_execute_statement
                
                # Create report service
                report_service = ReportGeneratorService()
                report_service.rds_client = mock_rds_client
                report_service.bedrock_client = mock_bedrock_client
                report_service.interview_sessions_table = mock_interview_table
                
                # Import historical data functions
                from lambda_function import (
                    get_historical_performance_data,
                    analyze_performance_trend,
                    analyze_application_trend
                )
                
                # Test historical data retrieval
                historical_data = get_historical_performance_data(user_id, report_service)
                
                # Property: Historical data must be retrievable and complete
                assert historical_data is not None, "Historical data should not be None"
                assert isinstance(historical_data, dict), "Historical data should be a dictionary"
                
                # Must contain trend analysis
                assert 'interview_performance_trend' in historical_data, "Should include interview performance trend"
                assert 'application_success_trend' in historical_data, "Should include application success trend"
                
                # Must contain data counts
                assert 'total_historical_sessions' in historical_data, "Should include total historical sessions"
                assert 'total_historical_applications' in historical_data, "Should include total historical applications"
                
                # Data counts should match input data
                expected_sessions = len(interview_sessions)
                expected_applications = len(historical_app_dicts)
                
                assert historical_data['total_historical_sessions'] == expected_sessions, f"Session count should match: expected {expected_sessions}, got {historical_data['total_historical_sessions']}"
                assert historical_data['total_historical_applications'] == expected_applications, f"Application count should match: expected {expected_applications}, got {historical_data['total_historical_applications']}"
                
                # Test interview performance trend analysis
                interview_trend = analyze_performance_trend(interview_sessions)
                assert isinstance(interview_trend, dict), "Interview trend should be a dictionary"
                
                if interview_sessions:
                    completed_sessions = [s for s in interview_sessions if s.get('status') == 'completed']
                    
                    if len(completed_sessions) >= 2:
                        # Should have valid trend analysis
                        assert 'trend' in interview_trend, "Should include trend analysis"
                        assert 'improvement_rate' in interview_trend, "Should include improvement rate"
                        assert 'sessions_analyzed' in interview_trend, "Should include sessions analyzed count"
                        
                        # Trend should be one of valid values
                        valid_trends = ['improving', 'declining', 'stable', 'insufficient_data', 'no_data', 'error']
                        assert interview_trend['trend'] in valid_trends, f"Trend should be one of {valid_trends}"
                        
                        # Sessions analyzed should match completed sessions
                        assert interview_trend['sessions_analyzed'] == len(completed_sessions), "Sessions analyzed should match completed sessions"
                        
                        # Should have score range information
                        if 'score_range' in interview_trend:
                            score_range = interview_trend['score_range']
                            assert 'min' in score_range, "Score range should include min"
                            assert 'max' in score_range, "Score range should include max"
                            assert 'latest' in score_range, "Score range should include latest"
                            
                            # Scores should be valid
                            assert 0 <= score_range['min'] <= 10, "Min score should be between 0 and 10"
                            assert 0 <= score_range['max'] <= 10, "Max score should be between 0 and 10"
                            assert score_range['min'] <= score_range['max'], "Min score should not exceed max score"
                    else:
                        # Should handle insufficient data gracefully
                        assert interview_trend['trend'] in ['insufficient_data', 'no_data'], "Should indicate insufficient data"
                else:
                    # Should handle no data gracefully
                    assert interview_trend['trend'] == 'no_data', "Should indicate no data available"
                
                # Test application trend analysis
                application_trend = analyze_application_trend(historical_app_dicts)
                assert isinstance(application_trend, dict), "Application trend should be a dictionary"
                
                if historical_app_dicts:
                    # Should have success metrics
                    assert 'interview_rate' in application_trend, "Should include interview rate"
                    assert 'offer_rate' in application_trend, "Should include offer rate"
                    assert 'total_applications' in application_trend, "Should include total applications"
                    
                    # Rates should be valid percentages
                    assert 0 <= application_trend['interview_rate'] <= 100, "Interview rate should be between 0 and 100"
                    assert 0 <= application_trend['offer_rate'] <= 100, "Offer rate should be between 0 and 100"
                    
                    # Total applications should match input
                    assert application_trend['total_applications'] == len(historical_app_dicts), "Total applications should match input"
                    
                    # Should have trend analysis
                    assert 'trend' in application_trend, "Should include trend analysis"
                    valid_app_trends = ['improving', 'declining', 'stable', 'insufficient_data', 'no_data', 'error']
                    assert application_trend['trend'] in valid_app_trends, f"Application trend should be one of {valid_app_trends}"
                else:
                    # Should handle no data gracefully
                    assert application_trend['success_rate'] == 0, "Success rate should be 0 when no data"
                    assert application_trend['trend'] == 'no_data', "Should indicate no data available"
                
                # Test comprehensive report with historical data
                comprehensive_report = generate_comprehensive_report(user_id, report_service, True, {})
                
                # Should include historical trends in comprehensive report
                assert 'historical_trends' in comprehensive_report, "Comprehensive report should include historical trends"
                
                historical_section = comprehensive_report['historical_trends']
                assert isinstance(historical_section, dict), "Historical trends should be a dictionary"
                
                # Should preserve all historical data
                assert 'interview_performance_trend' in historical_section, "Should preserve interview performance trend"
                assert 'application_success_trend' in historical_section, "Should preserve application success trend"
                
                # Data integrity check - historical data should be consistent
                assert historical_section['total_historical_sessions'] == len(interview_sessions), "Historical session count should be preserved"
                assert historical_section['total_historical_applications'] == len(historical_app_dicts), "Historical application count should be preserved"
                
                # Should have data period information
                assert 'data_period_months' in historical_section, "Should specify data period"
                assert historical_section['data_period_months'] == 6, "Should use 6-month historical period"
                
                # Property: Historical data enables progress tracking
                # If we have multiple data points, we should be able to track progress
                if len(interview_sessions) > 1 or len(historical_app_dicts) > 1:
                    # Should have trend information that enables progress tracking
                    interview_perf_trend = historical_section['interview_performance_trend']
                    app_success_trend = historical_section['application_success_trend']
                    
                    # Both trends should provide actionable information
                    assert 'trend' in interview_perf_trend, "Interview trend should enable progress tracking"
                    assert 'trend' in app_success_trend, "Application trend should enable progress tracking"
                    
                    # If we have sufficient data, trends should not be 'no_data'
                    if len(interview_sessions) >= 2:
                        completed = [s for s in interview_sessions if s.get('status') == 'completed']
                        if len(completed) >= 2:
                            assert interview_perf_trend['trend'] != 'no_data', "Should have interview trend data when sufficient sessions exist"
                    
                    if len(historical_app_dicts) >= 2:
                        assert app_success_trend['trend'] != 'no_data', "Should have application trend data when sufficient applications exist"

if __name__ == '__main__':
    pytest.main([__file__])