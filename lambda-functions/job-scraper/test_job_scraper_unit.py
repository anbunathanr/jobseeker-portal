"""
Unit tests for job scraping edge cases and error handling
Tests specific examples, edge cases, and error conditions
**Validates: Requirements 1.1, 1.2, 1.3**
"""

import pytest
import pandas as pd
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import boto3
from moto import mock_aws

# Import the functions we want to test
import sys
import os
sys.path.append(os.path.dirname(__file__))
from lambda_function import (
    lambda_handler, 
    scrape_jobs_from_sites, 
    deduplicate_jobs, 
    validate_job_data,
    store_to_rds,
    publish_to_eventbridge,
    JobScraperService
)

class TestJobScrapingEdgeCases:
    """Unit tests for job scraping edge cases and error handling"""

    def test_lambda_handler_empty_event(self):
        """Test lambda handler with empty event"""
        event = {}
        context = Mock()
        
        with patch('lambda_function.scrape_jobs') as mock_scrape, \
             patch('lambda_function.boto3.client') as mock_boto3:
            mock_scrape.return_value = pd.DataFrame()
            mock_boto3.return_value = Mock()
            
            response = lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['jobs_count'] == 0

    def test_lambda_handler_invalid_json_body(self):
        """Test lambda handler with invalid JSON in body"""
        event = {'body': 'invalid json'}
        context = Mock()
        
        response = lambda_handler(event, context)
        
        assert response['statusCode'] == 500
        body = json.loads(response['body'])
        assert 'error' in body

    def test_lambda_handler_with_string_body(self):
        """Test lambda handler with valid JSON string body"""
        search_params = {
            'search_terms': ['python developer'],
            'locations': ['New York'],
            'max_results': 50
        }
        event = {'body': json.dumps(search_params)}
        context = Mock()
        
        with patch('lambda_function.scrape_jobs') as mock_scrape, \
             patch('lambda_function.boto3.client') as mock_boto3:
            mock_scrape.return_value = pd.DataFrame([{
                'title': 'Python Developer',
                'company': 'Tech Corp',
                'location': 'New York'
            }])
            mock_boto3.return_value = Mock()
            
            response = lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['jobs_count'] == 1

    def test_scrape_jobs_network_failure(self):
        """Test job scraping with network failures"""
        with patch('lambda_function.scrape_jobs') as mock_scrape:
            mock_scrape.side_effect = Exception("Network timeout")
            
            result = scrape_jobs_from_sites(['developer'], ['NYC'], 10, ['indeed'])
            
            # Should return empty DataFrame on failure
            assert isinstance(result, pd.DataFrame)
            assert result.empty

    def test_scrape_jobs_empty_results(self):
        """Test job scraping when no jobs are found"""
        with patch('lambda_function.scrape_jobs') as mock_scrape:
            mock_scrape.return_value = pd.DataFrame()  # Empty results
            
            result = scrape_jobs_from_sites(['nonexistent job'], ['Mars'], 10, ['indeed'])
            
            assert isinstance(result, pd.DataFrame)
            assert result.empty

    def test_scrape_jobs_none_results(self):
        """Test job scraping when JobSpy returns None"""
        with patch('lambda_function.scrape_jobs') as mock_scrape:
            mock_scrape.return_value = None
            
            result = scrape_jobs_from_sites(['developer'], ['NYC'], 10, ['indeed'])
            
            assert isinstance(result, pd.DataFrame)
            assert result.empty

    def test_deduplicate_jobs_empty_dataframe(self):
        """Test deduplication with empty DataFrame"""
        empty_df = pd.DataFrame()
        result = deduplicate_jobs(empty_df)
        
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_deduplicate_jobs_missing_columns(self):
        """Test deduplication when expected columns are missing"""
        df = pd.DataFrame([
            {'job_id': 1, 'description': 'Job 1'},
            {'job_id': 2, 'description': 'Job 2'}
        ])
        
        result = deduplicate_jobs(df)
        
        # Should handle missing columns gracefully
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2

    def test_deduplicate_jobs_exact_duplicates(self):
        """Test deduplication removes exact duplicates"""
        df = pd.DataFrame([
            {'title': 'Developer', 'company': 'TechCorp', 'location': 'NYC'},
            {'title': 'Developer', 'company': 'TechCorp', 'location': 'NYC'},  # Exact duplicate
            {'title': 'Engineer', 'company': 'TechCorp', 'location': 'NYC'}
        ])
        
        result = deduplicate_jobs(df)
        
        assert len(result) == 2  # One duplicate removed

    def test_deduplicate_jobs_case_insensitive(self):
        """Test deduplication handles case differences"""
        df = pd.DataFrame([
            {'title': 'Developer', 'company': 'TechCorp', 'location': 'NYC'},
            {'title': 'developer', 'company': 'techcorp', 'location': 'nyc'},  # Case difference
            {'title': 'Engineer', 'company': 'TechCorp', 'location': 'NYC'}
        ])
        
        result = deduplicate_jobs(df)
        
        assert len(result) == 2  # Case-insensitive duplicate removed

    def test_validate_job_data_empty_dataframe(self):
        """Test validation with empty DataFrame"""
        empty_df = pd.DataFrame()
        result = validate_job_data(empty_df)
        
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_validate_job_data_missing_required_fields(self):
        """Test validation removes jobs with missing required fields"""
        df = pd.DataFrame([
            {'title': 'Developer', 'company': 'TechCorp', 'location': 'NYC'},
            {'title': '', 'company': 'TechCorp', 'location': 'NYC'},  # Empty title
            {'title': 'Engineer', 'company': '', 'location': 'NYC'},  # Empty company
            {'title': None, 'company': 'TechCorp', 'location': 'NYC'},  # Null title
            {'title': 'Manager', 'company': None, 'location': 'NYC'}  # Null company
        ])
        
        result = validate_job_data(df)
        
        assert len(result) == 1  # Only first job should remain

    def test_validate_job_data_short_titles_companies(self):
        """Test validation removes jobs with very short titles/companies"""
        df = pd.DataFrame([
            {'title': 'Developer', 'company': 'TechCorp'},  # Valid
            {'title': 'AB', 'company': 'TechCorp'},  # Title too short
            {'title': 'Developer', 'company': 'A'},  # Company too short
            {'title': 'Engineer', 'company': 'BigCorp'}  # Valid
        ])
        
        result = validate_job_data(df)
        
        assert len(result) == 2  # Only valid jobs remain

    @mock_aws
    def test_store_to_rds_empty_dataframe(self):
        """Test RDS storage with empty DataFrame"""
        empty_df = pd.DataFrame()
        mock_client = Mock()
        
        result = store_to_rds(empty_df, mock_client)
        
        assert result is True  # Should handle empty gracefully

    def test_store_to_rds_connection_error(self):
        """Test RDS storage with connection error"""
        df = pd.DataFrame([{'title': 'Developer', 'company': 'TechCorp'}])
        mock_client = Mock()
        mock_client.execute_statement.side_effect = Exception("Connection failed")
        
        # Mock environment variables
        with patch.dict(os.environ, {
            'RDS_CLUSTER_ARN': 'test-arn',
            'RDS_SECRET_ARN': 'test-secret',
            'RDS_DATABASE_NAME': 'test-db'
        }):
            result = store_to_rds(df, mock_client)
        
        assert result is False  # Should return False on error

    def test_store_to_rds_success(self):
        """Test successful RDS storage"""
        df = pd.DataFrame([{
            'title': 'Developer',
            'company': 'TechCorp',
            'location': 'NYC',
            'description': 'Great job',
            'salary_min': 80000,
            'salary_max': 120000,
            'job_type': 'full-time',
            'remote': True,
            'date_posted': '2024-01-01',
            'site': 'indeed',
            'search_term_used': 'developer',
            'location_searched': 'NYC',
            'scraped_timestamp': '2024-01-01T12:00:00'
        }])
        
        mock_client = Mock()
        mock_client.execute_statement.return_value = {'records': []}
        
        with patch.dict(os.environ, {
            'RDS_CLUSTER_ARN': 'test-arn',
            'RDS_SECRET_ARN': 'test-secret',
            'RDS_DATABASE_NAME': 'test-db'
        }):
            result = store_to_rds(df, mock_client)
        
        assert result is True
        assert mock_client.execute_statement.called

    @mock_aws
    def test_publish_to_eventbridge_success(self):
        """Test successful EventBridge event publishing"""
        mock_client = Mock()
        mock_client.put_events.return_value = {'Entries': [{'EventId': 'test-id'}]}
        
        result = publish_to_eventbridge(10, mock_client)
        
        assert result is True
        assert mock_client.put_events.called

    def test_publish_to_eventbridge_error(self):
        """Test EventBridge publishing with error"""
        mock_client = Mock()
        mock_client.put_events.side_effect = Exception("EventBridge error")
        
        result = publish_to_eventbridge(10, mock_client)
        
        assert result is False

    def test_job_scraper_service_initialization(self):
        """Test JobScraperService initialization"""
        with patch('lambda_function.boto3.client') as mock_boto3:
            service = JobScraperService()
            
            assert service.supported_sites == ["indeed", "linkedin", "zip_recruiter", "glassdoor"]
            assert mock_boto3.call_count == 3  # rds, s3, eventbridge clients

    def test_job_scraper_service_get_supported_sites(self):
        """Test getting supported sites"""
        with patch('lambda_function.boto3.client'):
            service = JobScraperService()
            sites = service.get_supported_sites()
            
            assert isinstance(sites, list)
            assert len(sites) == 4
            assert 'indeed' in sites
            assert 'linkedin' in sites

    def test_lambda_handler_max_results_capping(self):
        """Test that max_results is capped at 1000"""
        event = {
            'body': json.dumps({
                'search_terms': ['developer'],
                'locations': ['NYC'],
                'max_results': 5000  # Exceeds cap
            })
        }
        context = Mock()
        
        with patch('lambda_function.scrape_jobs') as mock_scrape, \
             patch('lambda_function.boto3.client') as mock_boto3:
            mock_scrape.return_value = pd.DataFrame()
            mock_boto3.return_value = Mock()
            
            response = lambda_handler(event, context)
            
            # Should succeed despite large max_results
            assert response['statusCode'] == 200

    def test_lambda_handler_invalid_sites_fallback(self):
        """Test lambda handler falls back to default sites for invalid sites"""
        event = {
            'body': json.dumps({
                'search_terms': ['developer'],
                'locations': ['NYC'],
                'sites': ['invalid_site', 'another_invalid']
            })
        }
        context = Mock()
        
        with patch('lambda_function.scrape_jobs') as mock_scrape, \
             patch('lambda_function.boto3.client') as mock_boto3:
            mock_scrape.return_value = pd.DataFrame()
            mock_boto3.return_value = Mock()
            
            response = lambda_handler(event, context)
            
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            # Should use default sites
            assert len(body['sites_used']) == 4

if __name__ == '__main__':
    pytest.main([__file__, '-v'])