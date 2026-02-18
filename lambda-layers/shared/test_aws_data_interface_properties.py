"""
Property-based tests for AWS Data Interface consistency.

Tests Property 3: Vector Storage Consistency
**Validates: Requirements 2.4, 7.1, 7.3, 7.5**

Feature: ai-job-matcher, Property 3: Vector Storage Consistency
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock
import json
from datetime import datetime
from typing import Dict, Any, List

# Import the classes to test
from python.aws_data_interface import AWSDataInterface, SearchResult, StorageResult, DataConsistencyManager


# Hypothesis strategies for generating test data
@st.composite
def embedding_vector(draw):
    """Generate realistic embedding vectors."""
    size = draw(st.integers(min_value=128, max_value=1024))
    # Generate normalized vectors (common in embeddings)
    vector = draw(st.lists(st.floats(min_value=-1.0, max_value=1.0), min_size=size, max_size=size))
    return np.array(vector)


@st.composite
def metadata_dict(draw):
    """Generate realistic metadata dictionaries."""
    user_id = draw(st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
    filename = draw(st.text(min_size=1, max_size=100, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))))
    content_type = draw(st.sampled_from(['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']))
    
    return {
        'user_id': user_id,
        'filename': filename,
        'content_type': content_type,
        'upload_timestamp': datetime.utcnow().isoformat(),
        'file_size': draw(st.integers(min_value=1024, max_value=10485760))  # 1KB to 10MB
    }


@st.composite
def session_data(draw):
    """Generate realistic session data."""
    session_id = draw(st.text(min_size=10, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
    user_id = draw(st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
    
    return {
        'session_id': session_id,
        'user_id': user_id,
        'session_type': draw(st.sampled_from(['interview', 'job_search', 'recommendation'])),
        'status': draw(st.sampled_from(['active', 'completed', 'failed'])),
        'created_at': datetime.utcnow().isoformat(),
        'data': draw(st.dictionaries(st.text(min_size=1, max_size=20), st.text(min_size=1, max_size=100), min_size=1, max_size=5))
    }


@st.composite
def job_data(draw):
    """Generate realistic job data."""
    return {
        'title': draw(st.text(min_size=5, max_size=100)),
        'company': draw(st.text(min_size=2, max_size=50)),
        'location': draw(st.text(min_size=5, max_size=100)),
        'description': draw(st.text(min_size=50, max_size=1000)),
        'requirements': draw(st.lists(st.text(min_size=5, max_size=100), min_size=1, max_size=10)),
        'salary_min': draw(st.integers(min_value=30000, max_value=200000)),
        'salary_max': draw(st.integers(min_value=50000, max_value=500000)),
        'job_type': draw(st.sampled_from(['full-time', 'part-time', 'contract', 'internship'])),
        'remote_option': draw(st.booleans()),
        'posting_date': datetime.utcnow().isoformat(),
        'source_url': f"https://example.com/job/{draw(st.integers(min_value=1, max_value=999999))}",
        'source_site': draw(st.sampled_from(['linkedin', 'indeed', 'glassdoor', 'ziprecruiter']))
    }


class TestAWSDataInterfaceProperties:
    """Property-based tests for AWS Data Interface consistency."""
    
    def setup_method(self):
        """Set up test fixtures with mocked AWS clients."""
        with patch('boto3.client'), patch('boto3.resource'), patch('python.aws_data_interface.OpenSearch'):
            self.aws_interface = AWSDataInterface(region_name='us-east-1')
            self.consistency_manager = DataConsistencyManager(self.aws_interface)
    
    @given(
        bucket=st.text(min_size=3, max_size=63, alphabet=st.characters(whitelist_categories=('Ll', 'Nd', 'Pc'))),
        key=st.text(min_size=1, max_size=1024, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc', 'Pd'))),
        file_data=st.binary(min_size=1, max_size=1048576),  # 1 byte to 1MB
        metadata=metadata_dict()
    )
    @settings(max_examples=5, deadline=None)
    def test_s3_storage_consistency(self, bucket, key, file_data, metadata):
        """
        Property 3: Vector Storage Consistency - S3 Operations
        
        For any valid S3 storage operation, the system should maintain consistency
        between storage and retrieval operations, enabling reliable backup/recovery.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(len(bucket) >= 3 and len(key) >= 1)
        assume(not bucket.startswith('-') and not bucket.endswith('-'))
        assume('.' not in bucket)  # Avoid bucket names with dots for simplicity
        
        # Mock S3 client responses
        self.aws_interface.s3_client.put_object = Mock(return_value={'ETag': '"mock-etag"'})
        self.aws_interface.s3_client.get_object = Mock(return_value={
            'Body': Mock(read=Mock(return_value=file_data)),
            'Metadata': metadata
        })
        
        # Test storage operation
        storage_result = self.aws_interface.store_file_s3(bucket, key, file_data, metadata)
        
        # Property: Storage operation should succeed for valid inputs
        assert storage_result.success, f"Storage should succeed for valid inputs: {storage_result.error_message}"
        assert storage_result.id == key, "Storage result should return the correct key"
        
        # Test retrieval operation
        success, retrieved_data, error = self.aws_interface.retrieve_file_s3(bucket, key)
        
        # Property: Retrieval should succeed and return original data
        assert success, f"Retrieval should succeed: {error}"
        assert retrieved_data == file_data, "Retrieved data should match original data"
        
        # Verify S3 client was called correctly
        self.aws_interface.s3_client.put_object.assert_called_once()
        self.aws_interface.s3_client.get_object.assert_called_once_with(Bucket=bucket, Key=key)
    
    @given(
        index=st.text(min_size=1, max_size=255, alphabet=st.characters(whitelist_categories=('Ll', 'Nd', 'Pc'))),
        doc_id=st.text(min_size=1, max_size=512, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))),
        vectors=embedding_vector(),
        metadata=metadata_dict()
    )
    @settings(max_examples=5, deadline=None)
    def test_opensearch_vector_consistency(self, index, doc_id, vectors, metadata):
        """
        Property 3: Vector Storage Consistency - OpenSearch Operations
        
        For any embedding data operation, the system should maintain consistency
        between OpenSearch primary storage and enable efficient similarity searches.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(len(index) >= 1 and len(doc_id) >= 1)
        assume(not index.startswith('-') and not index.startswith('_'))
        
        # Mock OpenSearch client responses
        self.aws_interface.opensearch_client.index = Mock(return_value={
            '_id': doc_id,
            '_index': index,
            'result': 'created'
        })
        
        self.aws_interface.opensearch_client.search = Mock(return_value={
            'hits': {
                'hits': [
                    {
                        '_id': doc_id,
                        '_score': 0.95,
                        '_source': {
                            'embeddings': vectors.tolist(),
                            'metadata': metadata,
                            'timestamp': datetime.utcnow().isoformat()
                        }
                    }
                ]
            }
        })
        
        # Test embedding storage
        storage_result = self.aws_interface.store_embeddings_opensearch(index, doc_id, vectors, metadata)
        
        # Property: Embedding storage should succeed for valid inputs
        assert storage_result.success, f"Embedding storage should succeed: {storage_result.error_message}"
        assert storage_result.id == doc_id, "Storage result should return the correct document ID"
        
        # Test similarity search
        search_results = self.aws_interface.similarity_search_opensearch(index, vectors, top_k=5)
        
        # Property: Similarity search should return consistent results
        assert len(search_results) > 0, "Similarity search should return results"
        assert all(isinstance(result, SearchResult) for result in search_results), "All results should be SearchResult objects"
        assert all(result.score >= 0 for result in search_results), "All similarity scores should be non-negative"
        
        # Property: Search results should be ordered by relevance (descending)
        if len(search_results) > 1:
            scores = [result.score for result in search_results]
            assert scores == sorted(scores, reverse=True), "Search results should be ordered by score (descending)"
        
        # Verify OpenSearch client was called correctly
        self.aws_interface.opensearch_client.index.assert_called_once()
        self.aws_interface.opensearch_client.search.assert_called_once()
    
    @given(
        table_name=st.text(min_size=3, max_size=255, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))),
        session=session_data()
    )
    @settings(max_examples=5, deadline=None)
    def test_dynamodb_session_consistency(self, table_name, session):
        """
        Property 3: Vector Storage Consistency - DynamoDB Operations
        
        For any session data operation, the system should maintain consistency
        between storage and retrieval operations with proper session management.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(len(table_name) >= 3)
        assume(not table_name.startswith('_'))
        
        # Mock DynamoDB table
        mock_table = Mock()
        mock_table.put_item = Mock()
        mock_table.get_item = Mock(return_value={'Item': session})
        mock_table.query = Mock(return_value={'Items': [session]})
        
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test session storage
        storage_result = self.aws_interface.store_session_dynamodb(table_name, session)
        
        # Property: Session storage should succeed for valid inputs
        assert storage_result.success, f"Session storage should succeed: {storage_result.error_message}"
        
        # Test session retrieval
        success, retrieved_session, error = self.aws_interface.retrieve_session_dynamodb(
            table_name, session['session_id']
        )
        
        # Property: Session retrieval should succeed and return original data
        assert success, f"Session retrieval should succeed: {error}"
        assert retrieved_session == session, "Retrieved session should match original session"
        
        # Test session querying by user
        sessions = self.aws_interface.query_sessions_dynamodb(table_name, session['user_id'])
        
        # Property: Session query should return consistent results
        assert len(sessions) > 0, "Session query should return results"
        assert any(s['session_id'] == session['session_id'] for s in sessions), "Query should include the stored session"
        
        # Verify DynamoDB operations were called correctly
        mock_table.put_item.assert_called_once()
        mock_table.get_item.assert_called_once()
        mock_table.query.assert_called_once()
    
    @given(
        database_arn=st.just('arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'),
        secret_arn=st.just('arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'),
        job=job_data()
    )
    @settings(max_examples=5, deadline=None)
    def test_rds_job_data_consistency(self, database_arn, secret_arn, job):
        """
        Property 3: Vector Storage Consistency - RDS Operations
        
        For any structured job data operation, the system should maintain consistency
        between storage and retrieval operations with proper data integrity.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(job['salary_min'] <= job['salary_max'])
        
        # Mock RDS Data API responses
        self.aws_interface.rds_client.execute_statement = Mock()
        
        # Mock storage response
        self.aws_interface.rds_client.execute_statement.return_value = {
            'records': [[{'longValue': 12345}]]
        }
        
        # Test job storage
        storage_result = self.aws_interface.store_job_rds(database_arn, secret_arn, job)
        
        # Property: Job storage should succeed for valid inputs
        assert storage_result.success, f"Job storage should succeed: {storage_result.error_message}"
        assert storage_result.id is not None, "Storage result should return a job ID"
        
        # Mock query response
        job_with_id = {**job, 'id': 12345}
        mock_records = []
        mock_columns = []
        
        for key, value in job_with_id.items():
            mock_columns.append({'name': key})
            if isinstance(value, str):
                mock_records.append({'stringValue': value})
            elif isinstance(value, int):
                mock_records.append({'longValue': value})
            elif isinstance(value, float):
                mock_records.append({'doubleValue': value})
            elif isinstance(value, bool):
                mock_records.append({'booleanValue': value})
            elif isinstance(value, list):
                mock_records.append({'stringValue': json.dumps(value)})
            else:
                mock_records.append({'stringValue': str(value)})
        
        self.aws_interface.rds_client.execute_statement.return_value = {
            'records': [mock_records],
            'columnMetadata': mock_columns
        }
        
        # Test job querying
        jobs = self.aws_interface.query_jobs_rds(database_arn, secret_arn, {'id': 12345})
        
        # Property: Job query should return consistent results
        assert len(jobs) > 0, "Job query should return results"
        retrieved_job = jobs[0]
        assert retrieved_job['title'] == job['title'], "Retrieved job title should match original"
        assert retrieved_job['company'] == job['company'], "Retrieved job company should match original"
        
        # Verify RDS Data API was called correctly
        assert self.aws_interface.rds_client.execute_statement.call_count >= 2
    
    @given(
        user_id=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))),
        resume_key=st.text(min_size=1, max_size=1024, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))),
        opensearch_index=st.text(min_size=1, max_size=255, alphabet=st.characters(whitelist_categories=('Ll', 'Nd', 'Pc'))),
        dynamodb_table=st.text(min_size=3, max_size=255, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc')))
    )
    @settings(max_examples=5, deadline=None)
    def test_cross_service_data_consistency(self, user_id, resume_key, opensearch_index, dynamodb_table):
        """
        Property 3: Vector Storage Consistency - Cross-Service Consistency
        
        For any user data across services, the system should maintain consistency
        between S3, OpenSearch, and DynamoDB with proper cross-service validation.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(len(user_id) >= 1 and len(resume_key) >= 1)
        assume(len(opensearch_index) >= 1 and len(dynamodb_table) >= 3)
        
        # Mock S3 resume existence
        self.aws_interface.retrieve_file_s3 = Mock(return_value=(True, b'mock resume content', None))
        
        # Mock OpenSearch embeddings existence
        self.aws_interface.similarity_search_opensearch = Mock(return_value=[
            SearchResult(
                id=f"{user_id}_resume",
                score=1.0,
                source={'user_id': user_id, 'embeddings': [0.1] * 384}
            )
        ])
        
        # Mock DynamoDB sessions existence
        self.aws_interface.query_sessions_dynamodb = Mock(return_value=[
            {'session_id': f"{user_id}_session_1", 'user_id': user_id}
        ])
        
        # Test cross-service consistency check
        consistency_results = self.consistency_manager.verify_cross_service_consistency(
            user_id, resume_key, opensearch_index, dynamodb_table
        )
        
        # Property: Consistency check should validate all services
        assert isinstance(consistency_results, dict), "Consistency results should be a dictionary"
        assert 's3_resume_exists' in consistency_results, "Should check S3 resume existence"
        assert 'opensearch_embeddings_exist' in consistency_results, "Should check OpenSearch embeddings"
        assert 'dynamodb_sessions_exist' in consistency_results, "Should check DynamoDB sessions"
        assert 'data_consistent' in consistency_results, "Should provide overall consistency status"
        
        # Property: If all individual checks pass, overall consistency should be true
        if (consistency_results['s3_resume_exists'] and 
            consistency_results['opensearch_embeddings_exist']):
            assert consistency_results['data_consistent'], "Overall consistency should be true when individual checks pass"
        
        # Verify all services were checked
        self.aws_interface.retrieve_file_s3.assert_called_once()
        self.aws_interface.similarity_search_opensearch.assert_called_once()
        self.aws_interface.query_sessions_dynamodb.assert_called_once()
    
    @given(
        backup_data=st.dictionaries(
            st.text(min_size=1, max_size=50), 
            st.one_of(st.text(), st.integers(), st.floats(), st.booleans()),
            min_size=1, max_size=10
        ),
        backup_bucket=st.text(min_size=3, max_size=63, alphabet=st.characters(whitelist_categories=('Ll', 'Nd', 'Pc'))),
        backup_key=st.text(min_size=1, max_size=1024, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc')))
    )
    @settings(max_examples=5, deadline=None)
    def test_backup_data_consistency(self, backup_data, backup_bucket, backup_key):
        """
        Property 3: Vector Storage Consistency - Backup Operations
        
        For any backup operation, the system should maintain data integrity
        and enable reliable backup/recovery mechanisms.
        
        **Validates: Requirements 2.4, 7.1, 7.3, 7.5**
        """
        assume(len(backup_bucket) >= 3 and len(backup_key) >= 1)
        assume(not backup_bucket.startswith('-') and not backup_bucket.endswith('-'))
        assume('.' not in backup_bucket)
        
        # Mock S3 backup operation
        self.aws_interface.store_file_s3 = Mock(return_value=StorageResult(success=True, id=backup_key))
        
        # Test backup operation
        backup_result = self.aws_interface.backup_data_s3(backup_data, backup_bucket, backup_key)
        
        # Property: Backup operation should succeed for valid data
        assert backup_result.success, f"Backup should succeed for valid data: {backup_result.error_message}"
        assert backup_result.id == backup_key, "Backup result should return the correct key"
        
        # Property: Backup should serialize data to JSON format
        self.aws_interface.store_file_s3.assert_called_once()
        call_args = self.aws_interface.store_file_s3.call_args
        
        # Verify the backup data was JSON serialized - access kwargs correctly
        args, kwargs = call_args
        stored_data = kwargs['file_data']  # file_data parameter
        assert isinstance(stored_data, bytes), "Backup data should be stored as bytes"
        
        # Verify JSON can be parsed back
        try:
            parsed_data = json.loads(stored_data.decode('utf-8'))
            assert isinstance(parsed_data, dict), "Backup should be stored as JSON dictionary"
        except json.JSONDecodeError:
            pytest.fail("Backup data should be valid JSON")
        
        # Verify metadata includes backup timestamp
        metadata = kwargs['metadata']
        assert 'backup_timestamp' in metadata, "Backup metadata should include timestamp"
        assert 'content_type' in metadata, "Backup metadata should include content type"
        assert metadata['content_type'] == 'application/json', "Backup content type should be JSON"


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])