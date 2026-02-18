"""
Unit tests for AWS Data Interface operations.

Tests specific examples, edge cases, and error conditions for AWS service operations.
**Validates: Requirements 2.4, 7.1, 7.3, 7.5**
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
import json
from datetime import datetime
from botocore.exceptions import ClientError, BotoCoreError
import boto3

# Import the classes to test
from python.aws_data_interface import AWSDataInterface, SearchResult, StorageResult, DataConsistencyManager


class TestAWSDataInterfaceUnit:
    """Unit tests for AWS Data Interface operations."""
    
    def setup_method(self):
        """Set up test fixtures with mocked AWS clients."""
        with patch('boto3.client'), patch('boto3.resource'), patch('python.aws_data_interface.OpenSearch'):
            self.aws_interface = AWSDataInterface(region_name='us-east-1')
            self.consistency_manager = DataConsistencyManager(self.aws_interface)
    
    # S3 Operations Unit Tests
    def test_s3_store_file_success(self):
        """Test successful S3 file storage."""
        # Mock S3 client
        self.aws_interface.s3_client.put_object = Mock(return_value={'ETag': '"test-etag"'})
        
        # Test data
        bucket = 'test-bucket'
        key = 'test-file.pdf'
        file_data = b'test file content'
        metadata = {'content_type': 'application/pdf'}
        
        # Execute
        result = self.aws_interface.store_file_s3(bucket, key, file_data, metadata)
        
        # Verify
        assert result.success is True
        assert result.id == key
        self.aws_interface.s3_client.put_object.assert_called_once_with(
            Bucket=bucket,
            Key=key,
            Body=file_data,
            Metadata=metadata
        )
    
    def test_s3_store_file_client_error(self):
        """Test S3 file storage with client error."""
        # Mock S3 client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'NoSuchBucket', 'Message': 'Bucket does not exist'}},
            operation_name='PutObject'
        )
        self.aws_interface.s3_client.put_object = Mock(side_effect=error)
        
        # Test data
        bucket = 'nonexistent-bucket'
        key = 'test-file.pdf'
        file_data = b'test content'
        
        # Execute
        result = self.aws_interface.store_file_s3(bucket, key, file_data)
        
        # Verify
        assert result.success is False
        assert 'NoSuchBucket' in result.error_message
    
    def test_s3_retrieve_file_success(self):
        """Test successful S3 file retrieval."""
        # Mock S3 client
        expected_data = b'retrieved file content'
        mock_body = Mock()
        mock_body.read.return_value = expected_data
        self.aws_interface.s3_client.get_object = Mock(return_value={'Body': mock_body})
        
        # Test data
        bucket = 'test-bucket'
        key = 'test-file.pdf'
        
        # Execute
        success, data, error = self.aws_interface.retrieve_file_s3(bucket, key)
        
        # Verify
        assert success is True
        assert data == expected_data
        assert error is None
        self.aws_interface.s3_client.get_object.assert_called_once_with(Bucket=bucket, Key=key)
    
    def test_s3_retrieve_file_not_found(self):
        """Test S3 file retrieval when file doesn't exist."""
        # Mock S3 client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'NoSuchKey', 'Message': 'Key does not exist'}},
            operation_name='GetObject'
        )
        self.aws_interface.s3_client.get_object = Mock(side_effect=error)
        
        # Test data
        bucket = 'test-bucket'
        key = 'nonexistent-file.pdf'
        
        # Execute
        success, data, error_msg = self.aws_interface.retrieve_file_s3(bucket, key)
        
        # Verify
        assert success is False
        assert data is None
        assert 'NoSuchKey' in error_msg
    
    def test_s3_generate_presigned_url_success(self):
        """Test successful pre-signed URL generation."""
        # Mock S3 client
        expected_url = 'https://test-bucket.s3.amazonaws.com/test-file.pdf?presigned=true'
        self.aws_interface.s3_client.generate_presigned_url = Mock(return_value=expected_url)
        
        # Test data
        bucket = 'test-bucket'
        key = 'test-file.pdf'
        expiration = 3600
        
        # Execute
        url = self.aws_interface.generate_presigned_url_s3(bucket, key, expiration)
        
        # Verify
        assert url == expected_url
        self.aws_interface.s3_client.generate_presigned_url.assert_called_once_with(
            'get_object',
            Params={'Bucket': bucket, 'Key': key},
            ExpiresIn=expiration
        )
    
    def test_s3_generate_presigned_url_error(self):
        """Test pre-signed URL generation with error."""
        # Mock S3 client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'AccessDenied', 'Message': 'Access denied'}},
            operation_name='GeneratePresignedUrl'
        )
        self.aws_interface.s3_client.generate_presigned_url = Mock(side_effect=error)
        
        # Test data
        bucket = 'test-bucket'
        key = 'test-file.pdf'
        
        # Execute
        url = self.aws_interface.generate_presigned_url_s3(bucket, key)
        
        # Verify
        assert url is None
    
    # OpenSearch Operations Unit Tests
    def test_opensearch_store_embeddings_success(self):
        """Test successful OpenSearch embeddings storage."""
        # Mock OpenSearch client
        self.aws_interface.opensearch_client.index = Mock(return_value={
            '_id': 'test-doc-id',
            '_index': 'test-index',
            'result': 'created'
        })
        
        # Test data
        index = 'test-index'
        doc_id = 'test-doc-id'
        vectors = np.array([0.1, 0.2, 0.3, 0.4])
        metadata = {'user_id': 'test-user', 'filename': 'test.pdf'}
        
        # Execute
        result = self.aws_interface.store_embeddings_opensearch(index, doc_id, vectors, metadata)
        
        # Verify
        assert result.success is True
        assert result.id == doc_id
        self.aws_interface.opensearch_client.index.assert_called_once()
        
        # Verify the document structure
        call_args = self.aws_interface.opensearch_client.index.call_args
        assert call_args[1]['index'] == index
        assert call_args[1]['id'] == doc_id
        assert 'embeddings' in call_args[1]['body']
        assert 'metadata' in call_args[1]['body']
        assert 'timestamp' in call_args[1]['body']
    
    def test_opensearch_store_embeddings_error(self):
        """Test OpenSearch embeddings storage with error."""
        # Mock OpenSearch client to raise error
        self.aws_interface.opensearch_client.index = Mock(side_effect=Exception('Connection failed'))
        
        # Test data
        index = 'test-index'
        doc_id = 'test-doc-id'
        vectors = np.array([0.1, 0.2, 0.3])
        metadata = {'user_id': 'test-user'}
        
        # Execute
        result = self.aws_interface.store_embeddings_opensearch(index, doc_id, vectors, metadata)
        
        # Verify
        assert result.success is False
        assert 'Connection failed' in result.error_message
    
    def test_opensearch_similarity_search_success(self):
        """Test successful OpenSearch similarity search."""
        # Mock OpenSearch client
        self.aws_interface.opensearch_client.search = Mock(return_value={
            'hits': {
                'hits': [
                    {
                        '_id': 'doc1',
                        '_score': 0.95,
                        '_source': {
                            'embeddings': [0.1, 0.2, 0.3],
                            'metadata': {'user_id': 'user1'}
                        }
                    },
                    {
                        '_id': 'doc2',
                        '_score': 0.85,
                        '_source': {
                            'embeddings': [0.2, 0.3, 0.4],
                            'metadata': {'user_id': 'user2'}
                        }
                    }
                ]
            }
        })
        
        # Test data
        index = 'test-index'
        query_vector = np.array([0.1, 0.2, 0.3])
        top_k = 5
        
        # Execute
        results = self.aws_interface.similarity_search_opensearch(index, query_vector, top_k)
        
        # Verify
        assert len(results) == 2
        assert all(isinstance(result, SearchResult) for result in results)
        assert results[0].id == 'doc1'
        assert results[0].score == 0.95
        assert results[1].id == 'doc2'
        assert results[1].score == 0.85
        
        # Verify search was called correctly
        self.aws_interface.opensearch_client.search.assert_called_once()
        call_args = self.aws_interface.opensearch_client.search.call_args
        assert call_args[1]['index'] == index
        assert call_args[1]['body']['size'] == top_k
    
    def test_opensearch_similarity_search_with_filters(self):
        """Test OpenSearch similarity search with filters."""
        # Mock OpenSearch client
        self.aws_interface.opensearch_client.search = Mock(return_value={
            'hits': {'hits': []}
        })
        
        # Test data
        index = 'test-index'
        query_vector = np.array([0.1, 0.2, 0.3])
        filters = {'user_id': 'specific-user'}
        
        # Execute
        results = self.aws_interface.similarity_search_opensearch(index, query_vector, filters=filters)
        
        # Verify
        assert len(results) == 0
        
        # Verify filters were applied
        call_args = self.aws_interface.opensearch_client.search.call_args
        query_body = call_args[1]['body']
        assert 'filter' in query_body['query']['script_score']['query']['bool']
    
    def test_opensearch_similarity_search_error(self):
        """Test OpenSearch similarity search with error."""
        # Mock OpenSearch client to raise error
        self.aws_interface.opensearch_client.search = Mock(side_effect=Exception('Search failed'))
        
        # Test data
        index = 'test-index'
        query_vector = np.array([0.1, 0.2, 0.3])
        
        # Execute
        results = self.aws_interface.similarity_search_opensearch(index, query_vector)
        
        # Verify
        assert len(results) == 0
    
    def test_opensearch_create_index_success(self):
        """Test successful OpenSearch index creation."""
        # Mock OpenSearch client
        self.aws_interface.opensearch_client.indices.exists = Mock(return_value=False)
        self.aws_interface.opensearch_client.indices.create = Mock()
        
        # Test data
        index = 'test-index'
        mapping = {
            'mappings': {
                'properties': {
                    'embeddings': {'type': 'dense_vector', 'dims': 384}
                }
            }
        }
        
        # Execute
        success = self.aws_interface.create_index_opensearch(index, mapping)
        
        # Verify
        assert success is True
        self.aws_interface.opensearch_client.indices.exists.assert_called_once_with(index=index)
        self.aws_interface.opensearch_client.indices.create.assert_called_once_with(
            index=index, body=mapping
        )
    
    def test_opensearch_create_index_already_exists(self):
        """Test OpenSearch index creation when index already exists."""
        # Mock OpenSearch client
        self.aws_interface.opensearch_client.indices.exists = Mock(return_value=True)
        self.aws_interface.opensearch_client.indices.create = Mock()
        
        # Test data
        index = 'existing-index'
        mapping = {'mappings': {}}
        
        # Execute
        success = self.aws_interface.create_index_opensearch(index, mapping)
        
        # Verify
        assert success is True
        self.aws_interface.opensearch_client.indices.exists.assert_called_once_with(index=index)
        self.aws_interface.opensearch_client.indices.create.assert_not_called()
    
    # DynamoDB Operations Unit Tests
    def test_dynamodb_store_session_success(self):
        """Test successful DynamoDB session storage."""
        # Mock DynamoDB table
        mock_table = Mock()
        mock_table.put_item = Mock()
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'test-sessions'
        session_data = {
            'session_id': 'test-session-123',
            'user_id': 'test-user',
            'data': {'key': 'value'}
        }
        
        # Execute
        result = self.aws_interface.store_session_dynamodb(table_name, session_data)
        
        # Verify
        assert result.success is True
        assert result.id == 'test-session-123'
        self.aws_interface.dynamodb.Table.assert_called_once_with(table_name)
        mock_table.put_item.assert_called_once()
        
        # Verify timestamp was added
        call_args = mock_table.put_item.call_args
        stored_data = call_args[1]['Item']
        assert 'timestamp' in stored_data
    
    def test_dynamodb_store_session_error(self):
        """Test DynamoDB session storage with error."""
        # Mock DynamoDB table to raise error
        mock_table = Mock()
        error = ClientError(
            error_response={'Error': {'Code': 'ResourceNotFoundException', 'Message': 'Table not found'}},
            operation_name='PutItem'
        )
        mock_table.put_item = Mock(side_effect=error)
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'nonexistent-table'
        session_data = {'session_id': 'test-session'}
        
        # Execute
        result = self.aws_interface.store_session_dynamodb(table_name, session_data)
        
        # Verify
        assert result.success is False
        assert 'ResourceNotFoundException' in result.error_message
    
    def test_dynamodb_retrieve_session_success(self):
        """Test successful DynamoDB session retrieval."""
        # Mock DynamoDB table
        mock_table = Mock()
        expected_session = {
            'session_id': 'test-session-123',
            'user_id': 'test-user',
            'data': {'key': 'value'}
        }
        mock_table.get_item = Mock(return_value={'Item': expected_session})
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'test-sessions'
        session_id = 'test-session-123'
        
        # Execute
        success, session_data, error = self.aws_interface.retrieve_session_dynamodb(table_name, session_id)
        
        # Verify
        assert success is True
        assert session_data == expected_session
        assert error is None
        mock_table.get_item.assert_called_once_with(Key={'session_id': session_id})
    
    def test_dynamodb_retrieve_session_not_found(self):
        """Test DynamoDB session retrieval when session doesn't exist."""
        # Mock DynamoDB table
        mock_table = Mock()
        mock_table.get_item = Mock(return_value={})  # No 'Item' key
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'test-sessions'
        session_id = 'nonexistent-session'
        
        # Execute
        success, session_data, error = self.aws_interface.retrieve_session_dynamodb(table_name, session_id)
        
        # Verify
        assert success is False
        assert session_data is None
        assert error == "Session not found"
    
    def test_dynamodb_query_sessions_success(self):
        """Test successful DynamoDB sessions query."""
        # Mock DynamoDB table
        mock_table = Mock()
        expected_sessions = [
            {'session_id': 'session1', 'user_id': 'test-user'},
            {'session_id': 'session2', 'user_id': 'test-user'}
        ]
        mock_table.query = Mock(return_value={'Items': expected_sessions})
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'test-sessions'
        user_id = 'test-user'
        limit = 10
        
        # Execute
        sessions = self.aws_interface.query_sessions_dynamodb(table_name, user_id, limit)
        
        # Verify
        assert len(sessions) == 2
        assert sessions == expected_sessions
        mock_table.query.assert_called_once()
        
        # Verify query parameters
        call_args = mock_table.query.call_args
        assert call_args[1]['IndexName'] == 'user-id-index'
        assert call_args[1]['Limit'] == limit
    
    def test_dynamodb_query_sessions_error(self):
        """Test DynamoDB sessions query with error."""
        # Mock DynamoDB table to raise error
        mock_table = Mock()
        error = ClientError(
            error_response={'Error': {'Code': 'ValidationException', 'Message': 'Invalid query'}},
            operation_name='Query'
        )
        mock_table.query = Mock(side_effect=error)
        self.aws_interface.dynamodb.Table = Mock(return_value=mock_table)
        
        # Test data
        table_name = 'test-sessions'
        user_id = 'test-user'
        
        # Execute
        sessions = self.aws_interface.query_sessions_dynamodb(table_name, user_id)
        
        # Verify
        assert len(sessions) == 0
    
    # RDS Data API Operations Unit Tests
    def test_rds_query_jobs_success(self):
        """Test successful RDS jobs query."""
        # Mock RDS client
        self.aws_interface.rds_client.execute_statement = Mock(return_value={
            'records': [
                [
                    {'stringValue': 'Software Engineer'},
                    {'stringValue': 'Tech Corp'},
                    {'stringValue': 'San Francisco'},
                    {'longValue': 100000}
                ],
                [
                    {'stringValue': 'Data Scientist'},
                    {'stringValue': 'Data Inc'},
                    {'stringValue': 'New York'},
                    {'longValue': 120000}
                ]
            ],
            'columnMetadata': [
                {'name': 'title'},
                {'name': 'company'},
                {'name': 'location'},
                {'name': 'salary_min'}
            ]
        })
        
        # Test data
        database_arn = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        secret_arn = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        filters = {'location': 'San Francisco'}
        limit = 50
        
        # Execute
        jobs = self.aws_interface.query_jobs_rds(database_arn, secret_arn, filters, limit)
        
        # Verify
        assert len(jobs) == 2
        assert jobs[0]['title'] == 'Software Engineer'
        assert jobs[0]['company'] == 'Tech Corp'
        assert jobs[0]['salary_min'] == 100000
        assert jobs[1]['title'] == 'Data Scientist'
        
        # Verify RDS call
        self.aws_interface.rds_client.execute_statement.assert_called_once()
        call_args = self.aws_interface.rds_client.execute_statement.call_args
        assert call_args[1]['resourceArn'] == database_arn
        assert call_args[1]['secretArn'] == secret_arn
        assert 'WHERE location = :location' in call_args[1]['sql']
        assert f'LIMIT {limit}' in call_args[1]['sql']
    
    def test_rds_query_jobs_no_filters(self):
        """Test RDS jobs query without filters."""
        # Mock RDS client
        self.aws_interface.rds_client.execute_statement = Mock(return_value={
            'records': [],
            'columnMetadata': []
        })
        
        # Test data
        database_arn = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        secret_arn = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        
        # Execute
        jobs = self.aws_interface.query_jobs_rds(database_arn, secret_arn)
        
        # Verify
        assert len(jobs) == 0
        
        # Verify SQL doesn't contain WHERE clause
        call_args = self.aws_interface.rds_client.execute_statement.call_args
        assert 'WHERE' not in call_args[1]['sql']
    
    def test_rds_query_jobs_error(self):
        """Test RDS jobs query with error."""
        # Mock RDS client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'BadRequestException', 'Message': 'Invalid SQL'}},
            operation_name='ExecuteStatement'
        )
        self.aws_interface.rds_client.execute_statement = Mock(side_effect=error)
        
        # Test data
        database_arn = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        secret_arn = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        
        # Execute
        jobs = self.aws_interface.query_jobs_rds(database_arn, secret_arn)
        
        # Verify
        assert len(jobs) == 0
    
    def test_rds_store_job_success(self):
        """Test successful RDS job storage."""
        # Mock RDS client
        self.aws_interface.rds_client.execute_statement = Mock(return_value={
            'records': [[{'longValue': 12345}]]
        })
        
        # Test data
        database_arn = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        secret_arn = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        job_data = {
            'title': 'Software Engineer',
            'company': 'Tech Corp',
            'location': 'San Francisco',
            'salary_min': 100000,
            'remote_option': True
        }
        
        # Execute
        result = self.aws_interface.store_job_rds(database_arn, secret_arn, job_data)
        
        # Verify
        assert result.success is True
        assert result.id == '12345'
        
        # Verify RDS call
        self.aws_interface.rds_client.execute_statement.assert_called_once()
        call_args = self.aws_interface.rds_client.execute_statement.call_args
        assert 'INSERT INTO jobs' in call_args[1]['sql']
        assert 'RETURNING id' in call_args[1]['sql']
        assert len(call_args[1]['parameters']) == len(job_data)
    
    def test_rds_store_job_error(self):
        """Test RDS job storage with error."""
        # Mock RDS client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'StatementTimeoutException', 'Message': 'Statement timeout'}},
            operation_name='ExecuteStatement'
        )
        self.aws_interface.rds_client.execute_statement = Mock(side_effect=error)
        
        # Test data
        database_arn = 'arn:aws:rds:us-east-1:123456789012:cluster:test-cluster'
        secret_arn = 'arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret'
        job_data = {'title': 'Test Job'}
        
        # Execute
        result = self.aws_interface.store_job_rds(database_arn, secret_arn, job_data)
        
        # Verify
        assert result.success is False
        assert 'StatementTimeoutException' in result.error_message
    
    # Backup Operations Unit Tests
    def test_backup_data_s3_success(self):
        """Test successful S3 data backup."""
        # Mock S3 store_file_s3 method
        self.aws_interface.store_file_s3 = Mock(return_value=StorageResult(success=True, id='backup-key'))
        
        # Test data
        source_data = {'key1': 'value1', 'key2': 123, 'key3': True}
        backup_bucket = 'backup-bucket'
        backup_key = 'backup/data_20240101.json'
        
        # Execute
        result = self.aws_interface.backup_data_s3(source_data, backup_bucket, backup_key)
        
        # Verify
        assert result.success is True
        assert result.id == 'backup-key'
        
        # Verify store_file_s3 was called correctly
        self.aws_interface.store_file_s3.assert_called_once()
        
        # Check the call was made with expected arguments
        call_args = self.aws_interface.store_file_s3.call_args
        args, kwargs = call_args
        
        # The method is called with keyword arguments
        assert kwargs['bucket'] == backup_bucket
        assert kwargs['key'] == backup_key
        
        # Verify data was JSON serialized
        stored_data = kwargs['file_data']
        parsed_data = json.loads(stored_data.decode('utf-8'))
        assert parsed_data == source_data
        
        # Verify metadata
        metadata = kwargs['metadata']
        assert 'backup_timestamp' in metadata
        assert metadata['content_type'] == 'application/json'
    
    def test_backup_data_s3_with_dataclass(self):
        """Test S3 data backup with dataclass object."""
        from dataclasses import dataclass
        
        @dataclass
        class TestData:
            name: str
            value: int
        
        # Mock S3 store_file_s3 method
        self.aws_interface.store_file_s3 = Mock(return_value=StorageResult(success=True, id='backup-key'))
        
        # Test data
        source_data = TestData(name='test', value=42)
        backup_bucket = 'backup-bucket'
        backup_key = 'backup/dataclass.json'
        
        # Execute
        result = self.aws_interface.backup_data_s3(source_data, backup_bucket, backup_key)
        
        # Verify
        assert result.success is True
        
        # Verify data was serialized correctly
        call_args = self.aws_interface.store_file_s3.call_args
        args, kwargs = call_args
        stored_data = kwargs['file_data']  # file_data
        parsed_data = json.loads(stored_data.decode('utf-8'))
        assert parsed_data['name'] == 'test'
        assert parsed_data['value'] == 42
    
    def test_backup_data_s3_error(self):
        """Test S3 data backup with error."""
        # Mock S3 store_file_s3 method to return error
        self.aws_interface.store_file_s3 = Mock(return_value=StorageResult(
            success=False, 
            error_message='S3 storage failed'
        ))
        
        # Test data
        source_data = {'test': 'data'}
        backup_bucket = 'backup-bucket'
        backup_key = 'backup/failed.json'
        
        # Execute
        result = self.aws_interface.backup_data_s3(source_data, backup_bucket, backup_key)
        
        # Verify
        assert result.success is False
        assert 'S3 storage failed' in result.error_message
    
    # Health Check Operations Unit Tests
    def test_health_check_all_services_healthy(self):
        """Test health check when all services are healthy."""
        # Mock all service clients
        self.aws_interface.s3_client.list_buckets = Mock(return_value={'Buckets': []})
        self.aws_interface.opensearch_client.ping = Mock(return_value=True)
        self.aws_interface.dynamodb.meta.client.list_tables = Mock(return_value={'TableNames': []})
        self.aws_interface.rds_client.describe_db_clusters = Mock(return_value={'DBClusters': []})
        
        # Execute
        health_status = self.aws_interface.health_check()
        
        # Verify
        assert health_status['s3'] is True
        assert health_status['opensearch'] is True
        assert health_status['dynamodb'] is True
        assert health_status['rds'] is True
    
    def test_health_check_some_services_unhealthy(self):
        """Test health check when some services are unhealthy."""
        # Mock service clients with mixed results
        self.aws_interface.s3_client.list_buckets = Mock(return_value={'Buckets': []})
        self.aws_interface.opensearch_client.ping = Mock(side_effect=Exception('Connection failed'))
        self.aws_interface.dynamodb.meta.client.list_tables = Mock(return_value={'TableNames': []})
        self.aws_interface.rds_client.describe_db_clusters = Mock(side_effect=ClientError(
            error_response={'Error': {'Code': 'AccessDenied', 'Message': 'Access denied'}},
            operation_name='DescribeDBClusters'
        ))
        
        # Execute
        health_status = self.aws_interface.health_check()
        
        # Verify
        assert health_status['s3'] is True
        assert health_status['opensearch'] is False
        assert health_status['dynamodb'] is True
        assert health_status['rds'] is False
    
    # Data Consistency Manager Unit Tests
    def test_verify_cross_service_consistency_all_consistent(self):
        """Test cross-service consistency check when all data is consistent."""
        # Mock AWS interface methods
        self.aws_interface.retrieve_file_s3 = Mock(return_value=(True, b'resume content', None))
        self.aws_interface.similarity_search_opensearch = Mock(return_value=[
            SearchResult(id='user_resume', score=1.0, source={'user_id': 'test-user'})
        ])
        self.aws_interface.query_sessions_dynamodb = Mock(return_value=[
            {'session_id': 'session1', 'user_id': 'test-user'}
        ])
        
        # Test data
        user_id = 'test-user'
        resume_s3_key = 'resumes/test-user/resume.pdf'
        opensearch_index = 'resume-embeddings'
        dynamodb_table = 'user-sessions'
        
        # Execute
        results = self.consistency_manager.verify_cross_service_consistency(
            user_id, resume_s3_key, opensearch_index, dynamodb_table
        )
        
        # Verify
        assert results['s3_resume_exists'] is True
        assert results['opensearch_embeddings_exist'] is True
        assert results['dynamodb_sessions_exist'] is True
        assert results['data_consistent'] is True
    
    def test_verify_cross_service_consistency_inconsistent(self):
        """Test cross-service consistency check when data is inconsistent."""
        # Mock AWS interface methods with inconsistent results
        self.aws_interface.retrieve_file_s3 = Mock(return_value=(False, None, 'File not found'))
        self.aws_interface.similarity_search_opensearch = Mock(return_value=[])
        self.aws_interface.query_sessions_dynamodb = Mock(return_value=[])
        
        # Test data
        user_id = 'test-user'
        resume_s3_key = 'resumes/test-user/nonexistent.pdf'
        opensearch_index = 'resume-embeddings'
        dynamodb_table = 'user-sessions'
        
        # Execute
        results = self.consistency_manager.verify_cross_service_consistency(
            user_id, resume_s3_key, opensearch_index, dynamodb_table
        )
        
        # Verify
        assert results['s3_resume_exists'] is False
        assert results['opensearch_embeddings_exist'] is False
        assert results['dynamodb_sessions_exist'] is False
        assert results['data_consistent'] is False
    
    def test_setup_automated_s3_backups_success(self):
        """Test successful S3 automated backup setup."""
        # Mock S3 client methods
        self.aws_interface.s3_client.put_bucket_lifecycle_configuration = Mock()
        self.aws_interface.s3_client.put_bucket_versioning = Mock()
        
        # Test data
        source_bucket = 'source-bucket'
        backup_bucket = 'backup-bucket'
        backup_prefix = 'automated-backups/'
        
        # Execute
        success = self.consistency_manager.setup_automated_s3_backups(
            source_bucket, backup_bucket, backup_prefix
        )
        
        # Verify
        assert success is True
        self.aws_interface.s3_client.put_bucket_lifecycle_configuration.assert_called_once()
        self.aws_interface.s3_client.put_bucket_versioning.assert_called_once()
        
        # Verify lifecycle configuration
        lifecycle_call = self.aws_interface.s3_client.put_bucket_lifecycle_configuration.call_args
        assert lifecycle_call[1]['Bucket'] == backup_bucket
        lifecycle_config = lifecycle_call[1]['LifecycleConfiguration']
        assert len(lifecycle_config['Rules']) == 1
        assert lifecycle_config['Rules'][0]['Filter']['Prefix'] == backup_prefix
    
    def test_setup_automated_s3_backups_error(self):
        """Test S3 automated backup setup with error."""
        # Mock S3 client to raise error
        error = ClientError(
            error_response={'Error': {'Code': 'NoSuchBucket', 'Message': 'Bucket does not exist'}},
            operation_name='PutBucketLifecycleConfiguration'
        )
        self.aws_interface.s3_client.put_bucket_lifecycle_configuration = Mock(side_effect=error)
        
        # Test data
        source_bucket = 'source-bucket'
        backup_bucket = 'nonexistent-bucket'
        
        # Execute
        success = self.consistency_manager.setup_automated_s3_backups(source_bucket, backup_bucket)
        
        # Verify
        assert success is False


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])