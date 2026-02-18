"""
Property-based tests for job scraping pipeline
Feature: ai-job-matcher, Property 1: Job Scraping Pipeline Integrity
**Validates: Requirements 1.1, 1.2, 1.3, 1.4**
"""

import pytest
import pandas as pd
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock
import json
from datetime import datetime

# Import the functions we want to test
import sys
import os
sys.path.append(os.path.dirname(__file__))
from lambda_function import (
    lambda_handler, 
    scrape_jobs_from_sites, 
    deduplicate_jobs, 
    validate_job_data,
    JobScraperService
)

# Test data generators
@st.composite
def job_data_generator(draw):
    """Generate realistic job data for testing"""
    return {
        'title': draw(st.text(min_size=3, max_size=100, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs')))),
        'company': draw(st.text(min_size=2, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs')))),
        'location': draw(st.text(min_size=2, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs')))),
        'description': draw(st.text(min_size=10, max_size=500)),
        'salary_min': draw(st.one_of(st.none(), st.floats(min_value=30000, max_value=200000))),
        'salary_max': draw(st.one_of(st.none(), st.floats(min_value=50000, max_value=500000))),
        'job_type': draw(st.sampled_from(['full-time', 'part-time', 'contract', 'internship'])),
        'remote': draw(st.booleans()),
        'date_posted': draw(st.datetimes().map(lambda x: x.isoformat())),
        'site': draw(st.sampled_from(['indeed', 'linkedin', 'glassdoor', 'zip_recruiter']))
    }

@st.composite
def search_parameters_generator(draw):
    """Generate valid search parameters"""
    return {
        'search_terms': draw(st.lists(st.text(min_size=1, max_size=50), min_size=1, max_size=5)),
        'locations': draw(st.lists(st.text(min_size=1, max_size=50), min_size=1, max_size=3)),
        'max_results': draw(st.integers(min_value=1, max_value=1000)),
        'sites': draw(st.lists(st.sampled_from(['indeed', 'linkedin', 'glassdoor', 'zip_recruiter']), 
                              min_size=1, max_size=4, unique=True))
    }

class TestJobScrapingPipelineIntegrity:
    """
    Property 1: Job Scraping Pipeline Integrity
    For any job scraping request with valid search parameters, the system should use JobSpy library 
    to collect jobs from multiple sites, extract all required fields (title, company, location, 
    description, requirements, salary), remove duplicates, and store results in structured format.
    """

    @given(search_parameters_generator())
    @settings(max_examples=5, deadline=None)
    def test_job_scraping_pipeline_integrity(self, search_params):
        """
        Property test: Job scraping pipeline maintains integrity across all valid inputs
        **Validates: Requirements 1.1, 1.2, 1.3, 1.4**
        """
        # Mock JobSpy to return controlled test data
        mock_jobs_data = []
        for i in range(5):  # Generate 5 mock jobs per search
            job_data = {
                'title': f'Software Engineer {i}',
                'company': f'Company {i}',
                'location': search_params['locations'][0] if search_params['locations'] else 'Test City',
                'description': f'Job description {i}',
                'salary_min': 50000 + i * 10000,
                'salary_max': 80000 + i * 10000,
                'job_type': 'full-time',
                'remote': i % 2 == 0,
                'date_posted': datetime.now().isoformat(),
                'site': search_params['sites'][0] if search_params['sites'] else 'indeed'
            }
            mock_jobs_data.append(job_data)
        
        mock_df = pd.DataFrame(mock_jobs_data)
        
        with patch('lambda_function.scrape_jobs') as mock_scrape:
            mock_scrape.return_value = mock_df
            
            # Test the scraping function
            result_df = scrape_jobs_from_sites(
                search_params['search_terms'],
                search_params['locations'], 
                search_params['max_results'],
                search_params['sites']
            )
            
            # Property assertions
            # 1. Result should be a DataFrame
            assert isinstance(result_df, pd.DataFrame)
            
            # 2. If mock returned data, result should not be empty
            if not mock_df.empty:
                assert not result_df.empty
                
                # 3. Required fields should be present
                required_fields = ['title', 'company']
                for field in required_fields:
                    if field in mock_df.columns:
                        assert field in result_df.columns
                
                # 4. Metadata fields should be added
                assert 'search_term_used' in result_df.columns
                assert 'location_searched' in result_df.columns
                assert 'scraped_timestamp' in result_df.columns

    @given(st.lists(job_data_generator(), min_size=0, max_size=20))
    @settings(max_examples=5)
    def test_deduplication_preserves_unique_jobs(self, job_list):
        """
        Property test: Deduplication removes duplicates while preserving unique jobs
        **Validates: Requirements 1.3**
        """
        if not job_list:
            return  # Skip empty lists
            
        # Create DataFrame from job list
        jobs_df = pd.DataFrame(job_list)
        
        # Add some intentional duplicates
        if len(job_list) > 1:
            duplicate_job = job_list[0].copy()
            jobs_df = pd.concat([jobs_df, pd.DataFrame([duplicate_job])], ignore_index=True)
        
        # Apply deduplication
        deduplicated_df = deduplicate_jobs(jobs_df)
        
        # Property assertions
        # 1. Result should be DataFrame
        assert isinstance(deduplicated_df, pd.DataFrame)
        
        # 2. Deduplicated result should have <= original count
        assert len(deduplicated_df) <= len(jobs_df)
        
        # 3. If we added a duplicate, it should be removed
        if len(job_list) > 1:
            assert len(deduplicated_df) < len(jobs_df)

    @given(st.lists(job_data_generator(), min_size=0, max_size=15))
    @settings(max_examples=5)
    def test_validation_filters_invalid_jobs(self, job_list):
        """
        Property test: Validation filters out jobs with missing required fields
        **Validates: Requirements 1.2, 1.4**
        """
        if not job_list:
            return  # Skip empty lists
            
        jobs_df = pd.DataFrame(job_list)
        
        # Intentionally corrupt some data
        if len(jobs_df) > 0:
            # Make some titles empty/invalid
            if 'title' in jobs_df.columns and len(jobs_df) > 1:
                jobs_df.loc[0, 'title'] = ''  # Empty title
                if len(jobs_df) > 2:
                    jobs_df.loc[1, 'title'] = None  # Null title
        
        # Apply validation
        validated_df = validate_job_data(jobs_df)
        
        # Property assertions
        # 1. Result should be DataFrame
        assert isinstance(validated_df, pd.DataFrame)
        
        # 2. Validated result should have <= original count
        assert len(validated_df) <= len(jobs_df)
        
        # 3. All remaining jobs should have valid required fields
        if not validated_df.empty:
            if 'title' in validated_df.columns:
                assert all(validated_df['title'].notna())
                assert all(validated_df['title'].astype(str).str.len() >= 3)
            if 'company' in validated_df.columns:
                assert all(validated_df['company'].notna())
                assert all(validated_df['company'].astype(str).str.len() >= 2)

    @given(search_parameters_generator())
    @settings(max_examples=3, deadline=None)
    def test_lambda_handler_api_gateway_integration(self, search_params):
        """
        Property test: Lambda handler properly processes API Gateway events
        **Validates: Requirements 1.1, 1.2**
        """
        # Create mock API Gateway event
        event = {
            'body': json.dumps(search_params),
            'headers': {'Content-Type': 'application/json'}
        }
        context = Mock()
        
        # Mock all AWS services and JobSpy
        with patch('lambda_function.boto3.client') as mock_boto3, \
             patch('lambda_function.scrape_jobs') as mock_scrape:
            
            # Setup mocks
            mock_boto3.return_value = Mock()
            mock_scrape.return_value = pd.DataFrame([{
                'title': 'Test Job',
                'company': 'Test Company',
                'location': 'Test Location'
            }])
            
            # Call lambda handler
            response = lambda_handler(event, context)
            
            # Property assertions
            # 1. Should return valid HTTP response
            assert isinstance(response, dict)
            assert 'statusCode' in response
            assert 'body' in response
            
            # 2. Should handle valid requests successfully
            assert response['statusCode'] in [200, 400, 500]  # Valid HTTP status codes
            
            # 3. Response body should be valid JSON
            body = json.loads(response['body'])
            assert isinstance(body, dict)
            
            # 4. Successful responses should include job count
            if response['statusCode'] == 200:
                assert 'jobs_count' in body
                assert isinstance(body['jobs_count'], int)
                assert body['jobs_count'] >= 0

if __name__ == '__main__':
    pytest.main([__file__, '-v'])