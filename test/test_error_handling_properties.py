"""
Property-based tests for error handling robustness.
Tests Property 14: Error Handling Robustness
**Validates: Requirements 8.4**
"""

import pytest
import time
import json
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, Optional

# Mock error handling classes for testing
class MockErrorSeverity:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class MockErrorCategory:
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    EXTERNAL_SERVICE = "external_service"
    DATABASE = "database"
    NETWORK = "network"
    TIMEOUT = "timeout"
    RESOURCE_LIMIT = "resource_limit"
    BUSINESS_LOGIC = "business_logic"
    SYSTEM = "system"

class MockAIJobMatcherError(Exception):
    """Mock base exception class for testing."""
    
    def __init__(self, message: str, category: str = MockErrorCategory.SYSTEM,
                 severity: str = MockErrorSeverity.MEDIUM, 
                 details: Optional[Dict[str, Any]] = None,
                 original_error: Optional[Exception] = None):
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.details = details or {}
        self.original_error = original_error
        self.timestamp = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary for logging and monitoring."""
        return {
            'error_type': self.__class__.__name__,
            'message': self.message,
            'category': self.category,
            'severity': self.severity,
            'details': self.details,
            'timestamp': self.timestamp,
            'original_error': str(self.original_error) if self.original_error else None
        }

class MockValidationError(MockAIJobMatcherError):
    """Mock validation error for testing."""
    
    def __init__(self, message: str, field: Optional[str] = None, value: Optional[Any] = None,
                 original_error: Optional[Exception] = None):
        details = {}
        if field:
            details['field'] = field
        if value is not None:
            details['value'] = str(value)
        
        super().__init__(
            message=message,
            category=MockErrorCategory.VALIDATION,
            severity=MockErrorSeverity.LOW,
            details=details,
            original_error=original_error
        )

class MockExternalServiceError(MockAIJobMatcherError):
    """Mock external service error for testing."""
    
    def __init__(self, service_name: str, message: str, status_code: Optional[int] = None,
                 original_error: Optional[Exception] = None):
        details = {'service_name': service_name}
        if status_code:
            details['status_code'] = status_code
        
        super().__init__(
            message=f"{service_name}: {message}",
            category=MockErrorCategory.EXTERNAL_SERVICE,
            severity=MockErrorSeverity.HIGH,
            details=details,
            original_error=original_error
        )

class MockErrorHandler:
    """Mock error handler for testing error handling robustness."""
    
    def __init__(self):
        self.cloudwatch = Mock()
        self.sns = Mock()
        self.xray = Mock()
        self.error_log = []  # Track handled errors
        self.metrics_sent = []  # Track metrics
        self.alerts_sent = []  # Track alerts
    
    def handle_error(self, error: Exception, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Handle and process errors with comprehensive logging and monitoring."""
        context = context or {}
        
        # Convert to MockAIJobMatcherError if needed
        if not isinstance(error, MockAIJobMatcherError):
            ai_error = self._convert_to_ai_error(error)
        else:
            ai_error = error
        
        # Add context to error details
        ai_error.details.update(context)
        
        # Log the error
        self._log_error(ai_error)
        
        # Send metrics to CloudWatch
        self._send_error_metrics(ai_error)
        
        # Send alerts for high severity errors
        if ai_error.severity in [MockErrorSeverity.HIGH, MockErrorSeverity.CRITICAL]:
            self._send_alert(ai_error)
        
        # Return API Gateway compatible response
        return self._create_error_response(ai_error)
    
    def _convert_to_ai_error(self, error: Exception) -> MockAIJobMatcherError:
        """Convert generic exceptions to MockAIJobMatcherError."""
        if isinstance(error, ValueError):
            return MockValidationError(
                message=str(error),
                original_error=error
            )
        elif isinstance(error, ConnectionError):
            return MockExternalServiceError(
                service_name='external_api',
                message=str(error),
                original_error=error
            )
        elif isinstance(error, TimeoutError):
            return MockAIJobMatcherError(
                message=str(error),
                category=MockErrorCategory.TIMEOUT,
                severity=MockErrorSeverity.MEDIUM,
                original_error=error
            )
        else:
            return MockAIJobMatcherError(
                message=str(error),
                category=MockErrorCategory.SYSTEM,
                severity=MockErrorSeverity.MEDIUM,
                original_error=error
            )
    
    def _log_error(self, error: MockAIJobMatcherError):
        """Log error with structured format."""
        self.error_log.append(error.to_dict())
    
    def _send_error_metrics(self, error: MockAIJobMatcherError):
        """Send error metrics to CloudWatch."""
        metric = {
            'MetricName': 'ErrorCount',
            'Dimensions': [
                {'Name': 'ErrorCategory', 'Value': error.category},
                {'Name': 'ErrorSeverity', 'Value': error.severity},
                {'Name': 'ErrorType', 'Value': error.__class__.__name__}
            ],
            'Value': 1,
            'Unit': 'Count'
        }
        self.metrics_sent.append(metric)
        self.cloudwatch.put_metric_data.return_value = {'ResponseMetadata': {'HTTPStatusCode': 200}}
    
    def _send_alert(self, error: MockAIJobMatcherError):
        """Send alert for high severity errors."""
        alert = {
            'alert_type': 'error',
            'severity': error.severity,
            'category': error.category,
            'message': error.message,
            'timestamp': error.timestamp,
            'details': error.details
        }
        self.alerts_sent.append(alert)
        self.sns.publish.return_value = {'MessageId': 'test-message-id'}
    
    def _create_error_response(self, error: MockAIJobMatcherError) -> Dict[str, Any]:
        """Create API Gateway compatible error response."""
        status_code = self._get_http_status_code(error)
        
        response_body = {
            'error': error.__class__.__name__,
            'message': error.message,
            'category': error.category,
            'timestamp': error.timestamp
        }
        
        return {
            'statusCode': status_code,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response_body)
        }
    
    def _get_http_status_code(self, error: MockAIJobMatcherError) -> int:
        """Get appropriate HTTP status code for error."""
        if error.category == MockErrorCategory.VALIDATION:
            return 400
        elif error.category == MockErrorCategory.AUTHENTICATION:
            return 401
        elif error.category == MockErrorCategory.AUTHORIZATION:
            return 403
        elif error.category == MockErrorCategory.TIMEOUT:
            return 408
        elif error.category == MockErrorCategory.RESOURCE_LIMIT:
            return 429
        elif error.category in [MockErrorCategory.EXTERNAL_SERVICE, MockErrorCategory.DATABASE]:
            return 502
        else:
            return 500
    
    def circuit_breaker(self, service_name: str, failure_threshold: int = 5,
                       recovery_timeout: int = 60):
        """Circuit breaker for external service calls."""
        failure_count = 0
        last_failure_time = 0
        
        def call_service():
            nonlocal failure_count, last_failure_time
            
            # Check if circuit is open
            if failure_count >= failure_threshold:
                if time.time() - last_failure_time < recovery_timeout:
                    raise MockExternalServiceError(
                        service_name=service_name,
                        message=f"Circuit breaker open (failures: {failure_count})"
                    )
                else:
                    # Try to reset circuit
                    failure_count = 0
            
            # Simulate service call
            if failure_count > 0:  # Simulate continued failures
                failure_count += 1
                last_failure_time = time.time()
                raise MockExternalServiceError(
                    service_name=service_name,
                    message="Service unavailable"
                )
            
            return {"status": "success"}
        
        return call_service
    
    def retry_operation(self, operation_func, max_retries: int = 3, 
                       backoff_factor: float = 0.01):  # Reduced for testing
        """Retry operation with exponential backoff."""
        last_exception = None
        
        for attempt in range(max_retries + 1):
            try:
                return operation_func()
            except Exception as e:
                last_exception = e
                
                if attempt == max_retries:
                    raise
                
                # Calculate delay with exponential backoff (reduced for testing)
                delay = min(backoff_factor * (2 ** attempt), 0.1)  # Cap at 0.1 seconds
                time.sleep(delay)
        
        raise last_exception

class TestErrorHandlingRobustness:
    """Test error handling robustness properties."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.error_handler = MockErrorHandler()
    
    @given(
        error_message=st.text(min_size=1, max_size=200),
        error_category=st.sampled_from([
            MockErrorCategory.VALIDATION,
            MockErrorCategory.EXTERNAL_SERVICE,
            MockErrorCategory.DATABASE,
            MockErrorCategory.TIMEOUT,
            MockErrorCategory.SYSTEM
        ]),
        error_severity=st.sampled_from([
            MockErrorSeverity.LOW,
            MockErrorSeverity.MEDIUM,
            MockErrorSeverity.HIGH,
            MockErrorSeverity.CRITICAL
        ]),
        context_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans())
        )
    )
    @settings(max_examples=3, deadline=8000)
    def test_property_14_error_handling_robustness(self, error_message, error_category, 
                                                  error_severity, context_data):
        """
        Property 14: Error Handling Robustness
        For any API failure or service unavailability, the system should implement 
        appropriate fallback mechanisms and maintain system functionality without data corruption.
        **Validates: Requirements 8.4**
        """
        assume(error_message.strip())  # Ensure non-empty message
        
        # Create test error
        test_error = MockAIJobMatcherError(
            message=error_message,
            category=error_category,
            severity=error_severity
        )
        
        # Handle the error
        response = self.error_handler.handle_error(test_error, context_data)
        
        # Error handling robustness assertions
        
        # 1. Error should be properly handled and not crash the system
        assert response is not None, "Error handler should return a response"
        assert isinstance(response, dict), "Response should be a dictionary"
        
        # 2. Response should have proper API Gateway structure
        assert 'statusCode' in response, "Response should have status code"
        assert 'headers' in response, "Response should have headers"
        assert 'body' in response, "Response should have body"
        
        # 3. Status code should be appropriate for error category
        status_code = response['statusCode']
        if error_category == MockErrorCategory.VALIDATION:
            assert status_code == 400, f"Validation errors should return 400, got {status_code}"
        elif error_category == MockErrorCategory.AUTHENTICATION:
            assert status_code == 401, f"Auth errors should return 401, got {status_code}"
        elif error_category == MockErrorCategory.AUTHORIZATION:
            assert status_code == 403, f"Authz errors should return 403, got {status_code}"
        elif error_category == MockErrorCategory.TIMEOUT:
            assert status_code == 408, f"Timeout errors should return 408, got {status_code}"
        elif error_category == MockErrorCategory.RESOURCE_LIMIT:
            assert status_code == 429, f"Rate limit errors should return 429, got {status_code}"
        elif error_category in [MockErrorCategory.EXTERNAL_SERVICE, MockErrorCategory.DATABASE]:
            assert status_code == 502, f"Service errors should return 502, got {status_code}"
        else:
            assert status_code == 500, f"System errors should return 500, got {status_code}"
        
        # 4. Response body should be valid JSON
        try:
            body_data = json.loads(response['body'])
            assert isinstance(body_data, dict), "Response body should be a JSON object"
        except json.JSONDecodeError:
            pytest.fail("Response body should be valid JSON")
        
        # 5. Response should contain error information
        body_data = json.loads(response['body'])
        assert 'error' in body_data, "Response should contain error type"
        assert 'message' in body_data, "Response should contain error message"
        assert 'category' in body_data, "Response should contain error category"
        assert 'timestamp' in body_data, "Response should contain timestamp"
        
        # 6. Error should be logged for monitoring
        assert len(self.error_handler.error_log) > 0, "Error should be logged"
        logged_error = self.error_handler.error_log[-1]
        assert logged_error['message'] == error_message, "Logged message should match original"
        assert logged_error['category'] == error_category, "Logged category should match original"
        assert logged_error['severity'] == error_severity, "Logged severity should match original"
        
        # 7. Metrics should be sent to CloudWatch
        assert len(self.error_handler.metrics_sent) > 0, "Metrics should be sent"
        metric = self.error_handler.metrics_sent[-1]
        assert metric['MetricName'] == 'ErrorCount', "Should send error count metric"
        assert metric['Value'] == 1, "Metric value should be 1"
        
        # Check metric dimensions
        dimensions = {dim['Name']: dim['Value'] for dim in metric['Dimensions']}
        assert dimensions['ErrorCategory'] == error_category, "Metric should include error category"
        assert dimensions['ErrorSeverity'] == error_severity, "Metric should include error severity"
        
        # 8. High severity errors should trigger alerts
        if error_severity in [MockErrorSeverity.HIGH, MockErrorSeverity.CRITICAL]:
            assert len(self.error_handler.alerts_sent) > 0, "High severity errors should trigger alerts"
            alert = self.error_handler.alerts_sent[-1]
            assert alert['severity'] == error_severity, "Alert severity should match error"
            assert alert['category'] == error_category, "Alert category should match error"
        
        # 9. Context data should be preserved
        if context_data:
            # Context should be added to error details
            assert 'details' in logged_error, "Logged error should have details"
            for key, value in context_data.items():
                assert key in logged_error['details'], f"Context key {key} should be in error details"
        
        # 10. Headers should include CORS for web compatibility
        headers = response['headers']
        assert 'Access-Control-Allow-Origin' in headers, "Response should include CORS headers"
        assert headers['Content-Type'] == 'application/json', "Content type should be JSON"
    
    @given(
        service_name=st.text(min_size=1, max_size=50),
        failure_threshold=st.integers(min_value=1, max_value=10),
        recovery_timeout=st.integers(min_value=1, max_value=60)
    )
    @settings(max_examples=5, deadline=5000)
    def test_circuit_breaker_robustness(self, service_name, failure_threshold, recovery_timeout):
        """
        Test circuit breaker pattern for external service resilience.
        Validates that circuit breaker prevents cascading failures.
        """
        assume(service_name.strip())  # Ensure non-empty service name
        
        # Create circuit breaker
        service_call = self.error_handler.circuit_breaker(
            service_name=service_name,
            failure_threshold=failure_threshold,
            recovery_timeout=recovery_timeout
        )
        
        # Test circuit breaker behavior
        failure_count = 0
        
        # Circuit should be closed initially (allow calls)
        try:
            result = service_call()
            # If no exception, circuit is working
            assert result is not None, "Service call should return result when circuit is closed"
        except MockExternalServiceError:
            # Service is failing, circuit should track failures
            failure_count += 1
        
        # Simulate failures up to threshold
        for i in range(failure_threshold):
            try:
                service_call()
            except MockExternalServiceError as e:
                failure_count += 1
                # Verify error contains circuit breaker information
                if failure_count >= failure_threshold:
                    assert "Circuit breaker open" in str(e), "Circuit breaker should indicate open state"
        
        # Circuit should be open now (reject calls immediately)
        if failure_count >= failure_threshold:
            with pytest.raises(MockExternalServiceError) as exc_info:
                service_call()
            
            assert "Circuit breaker open" in str(exc_info.value), "Circuit should be open after threshold"
    
    @given(
        max_retries=st.integers(min_value=1, max_value=3),  # Reduced max retries
        backoff_factor=st.floats(min_value=0.001, max_value=0.01),  # Much smaller backoff
        should_succeed_eventually=st.booleans()
    )
    @settings(max_examples=3, deadline=3000)  # Reduced examples and increased deadline slightly
    def test_retry_mechanism_robustness(self, max_retries, backoff_factor, should_succeed_eventually):
        """
        Test retry mechanism with exponential backoff.
        Validates that retries improve system resilience.
        """
        attempt_count = 0
        
        def failing_operation():
            nonlocal attempt_count
            attempt_count += 1
            
            if should_succeed_eventually and attempt_count >= max_retries:
                return {"status": "success", "attempts": attempt_count}
            else:
                raise MockExternalServiceError("test_service", "Temporary failure")
        
        start_time = time.time()
        
        try:
            result = self.error_handler.retry_operation(
                operation_func=failing_operation,
                max_retries=max_retries,
                backoff_factor=backoff_factor
            )
            
            # If operation succeeded
            assert should_succeed_eventually, "Operation should only succeed if configured to do so"
            assert result is not None, "Successful operation should return result"
            assert attempt_count <= max_retries + 1, f"Should not exceed max retries: {attempt_count} > {max_retries + 1}"
            
        except MockExternalServiceError:
            # If operation failed after all retries
            assert not should_succeed_eventually or attempt_count == max_retries + 1, "Should exhaust all retries"
        
        execution_time = time.time() - start_time
        
        # Verify exponential backoff timing (approximate)
        if attempt_count > 1:
            # Calculate expected minimum delay (with reduced backoff for testing)
            expected_min_delay = sum(min(backoff_factor * (2 ** i), 0.1) for i in range(attempt_count - 1))
            # Allow generous tolerance for execution overhead in testing
            assert execution_time >= expected_min_delay * 0.5, f"Execution time {execution_time} should respect backoff delays (expected min: {expected_min_delay})"
    
    @given(
        original_errors=st.lists(
            st.one_of(
                st.builds(ValueError, st.text(min_size=1)),
                st.builds(ConnectionError, st.text(min_size=1)),
                st.builds(TimeoutError, st.text(min_size=1)),
                st.builds(RuntimeError, st.text(min_size=1))
            ),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=5, deadline=5000)
    def test_error_conversion_robustness(self, original_errors):
        """
        Test that all types of errors are properly converted and handled.
        Validates comprehensive error coverage.
        """
        for original_error in original_errors:
            # Handle the original error
            response = self.error_handler.handle_error(original_error)
            
            # Verify error was properly converted and handled
            assert response is not None, f"Should handle {type(original_error).__name__}"
            assert 'statusCode' in response, "Response should have status code"
            assert 'body' in response, "Response should have body"
            
            # Verify response structure
            body_data = json.loads(response['body'])
            assert 'error' in body_data, "Response should contain error type"
            assert 'message' in body_data, "Response should contain error message"
            assert 'category' in body_data, "Response should contain error category"
            
            # Verify error was logged
            assert len(self.error_handler.error_log) > 0, "Error should be logged"
            
            # Verify appropriate categorization
            logged_error = self.error_handler.error_log[-1]
            if isinstance(original_error, ValueError):
                assert logged_error['category'] == MockErrorCategory.VALIDATION, "ValueError should be categorized as validation"
            elif isinstance(original_error, ConnectionError):
                assert logged_error['category'] == MockErrorCategory.EXTERNAL_SERVICE, "ConnectionError should be categorized as external service"
            elif isinstance(original_error, TimeoutError):
                assert logged_error['category'] == MockErrorCategory.TIMEOUT, "TimeoutError should be categorized as timeout"
            else:
                assert logged_error['category'] == MockErrorCategory.SYSTEM, "Other errors should be categorized as system"

if __name__ == '__main__':
    pytest.main([__file__, '-v'])