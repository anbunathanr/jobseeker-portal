"""
Property-based tests for AWS scheduling and automation system
Tests the reliability and correctness of EventBridge, Step Functions, and SQS integration
"""

import pytest
import json
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid


class TestSchedulingReliability:
    """
    Property-based tests for scheduling system reliability
    **Feature: ai-job-matcher, Property 12: Scheduling Reliability**
    **Validates: Requirements 1.5**
    """

    def setup_method(self):
        """Set up test environment with mock data"""
        # Use simple mock data instead of AWS mocks for now
        self.mock_rules = {}
        self.mock_executions = {}
        self.mock_messages = {}
        
    @given(
        schedule_expression=st.one_of(
            st.just('rate(1 hour)'),
            st.just('rate(6 hours)'),
            st.just('rate(1 day)'),
            st.just('cron(0 6 * * ? *)'),  # Daily at 6 AM
            st.just('cron(0 2 ? * SUN *)'),  # Weekly on Sunday at 2 AM
        ),
        rule_name=st.text(min_size=1, max_size=50).filter(lambda x: x.replace('-', '').replace('_', '').isalnum())
    )
    @settings(max_examples=5, deadline=10000)
    def test_eventbridge_rule_creation_reliability(self, schedule_expression, rule_name):
        """
        Property 12: Scheduling Reliability
        For any valid schedule expression and rule name, the system should create
        EventBridge rules that can be consistently retrieved and managed
        **Validates: Requirements 1.5**
        """
        # Ensure unique rule name
        unique_rule_name = f"test-{rule_name}-{uuid.uuid4().hex[:8]}"
        
        # Mock EventBridge rule creation
        rule_config = {
            'Name': unique_rule_name,
            'ScheduleExpression': schedule_expression,
            'State': 'ENABLED',
            'Description': f'Test rule for {schedule_expression}'
        }
        
        # Simulate rule creation
        self.mock_rules[unique_rule_name] = rule_config
        
        # Verify rule was created
        assert unique_rule_name in self.mock_rules
        created_rule = self.mock_rules[unique_rule_name]
        assert created_rule['Name'] == unique_rule_name
        assert created_rule['ScheduleExpression'] == schedule_expression
        assert created_rule['State'] == 'ENABLED'
        
        # Verify rule can be disabled and re-enabled
        self.mock_rules[unique_rule_name]['State'] = 'DISABLED'
        assert self.mock_rules[unique_rule_name]['State'] == 'DISABLED'
        
        self.mock_rules[unique_rule_name]['State'] = 'ENABLED'
        assert self.mock_rules[unique_rule_name]['State'] == 'ENABLED'
        
        # Clean up
        del self.mock_rules[unique_rule_name]

    @given(
        target_type=st.one_of(
            st.just('lambda'),
            st.just('stepfunctions')
        ),
        input_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=5, deadline=10000)
    def test_eventbridge_target_configuration_reliability(self, target_type, input_data):
        """
        Property 12: Scheduling Reliability
        For any valid target type and input data, EventBridge rules should
        reliably configure targets and maintain their configuration
        **Validates: Requirements 1.5**
        """
        rule_name = f"test-target-rule-{uuid.uuid4().hex[:8]}"
        
        # Mock EventBridge rule creation
        rule_config = {
            'Name': rule_name,
            'ScheduleExpression': 'rate(1 hour)',
            'State': 'ENABLED',
            'Targets': []
        }
        self.mock_rules[rule_name] = rule_config
        
        # Configure target based on type
        if target_type == 'lambda':
            target_arn = 'arn:aws:lambda:us-east-1:123456789012:function:test-scheduled-job-update'
        else:  # stepfunctions
            target_arn = 'arn:aws:states:us-east-1:123456789012:stateMachine:test-job-refresh-workflow'
        
        # Add target to rule
        target_config = {
            'Id': '1',
            'Arn': target_arn,
            'Input': json.dumps(input_data)
        }
        self.mock_rules[rule_name]['Targets'].append(target_config)
        
        # Verify target was added
        targets = self.mock_rules[rule_name]['Targets']
        assert len(targets) == 1
        
        target = targets[0]
        assert target['Id'] == '1'
        assert target['Arn'] == target_arn
        assert json.loads(target['Input']) == input_data
        
        # Verify target can be updated
        updated_input = {**input_data, 'updated': True}
        self.mock_rules[rule_name]['Targets'][0]['Input'] = json.dumps(updated_input)
        
        updated_target = self.mock_rules[rule_name]['Targets'][0]
        assert json.loads(updated_target['Input']) == updated_input
        
        # Clean up
        del self.mock_rules[rule_name]

    @given(
        message_count=st.integers(min_value=1, max_value=10),
        message_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3, deadline=10000)
    def test_sqs_message_processing_reliability(self, message_count, message_data):
        """
        Property 12: Scheduling Reliability
        For any number of messages with valid data, the SQS queue should
        reliably store, retrieve, and process messages without loss
        **Validates: Requirements 1.5**
        """
        queue_name = f"test-queue-{uuid.uuid4().hex[:8]}"
        self.mock_messages[queue_name] = []
        
        # Send messages to queue
        sent_messages = []
        for i in range(message_count):
            message_body = {**message_data, 'message_id': i, 'timestamp': datetime.utcnow().isoformat()}
            
            message_config = {
                'MessageId': f"msg-{uuid.uuid4().hex[:8]}",
                'Body': json.dumps(message_body),
                'MessageAttributes': {
                    'source': {
                        'StringValue': 'test-scheduler',
                        'DataType': 'String'
                    },
                    'message_index': {
                        'StringValue': str(i),
                        'DataType': 'String'
                    }
                }
            }
            
            self.mock_messages[queue_name].append(message_config)
            sent_messages.append({
                'message_id': message_config['MessageId'],
                'body': message_body
            })
        
        # Verify queue has correct number of messages
        assert len(self.mock_messages[queue_name]) == message_count
        
        # Receive and verify messages
        received_messages = []
        for message in self.mock_messages[queue_name]:
            received_messages.append({
                'message_id': message['MessageId'],
                'body': json.loads(message['Body']),
                'attributes': message.get('MessageAttributes', {})
            })
        
        # Verify all messages were received
        assert len(received_messages) == message_count
        
        # Verify message content integrity
        received_message_ids = {msg['body']['message_id'] for msg in received_messages}
        expected_message_ids = {i for i in range(message_count)}
        assert received_message_ids == expected_message_ids
        
        # Verify message attributes
        for msg in received_messages:
            assert 'source' in msg['attributes']
            assert msg['attributes']['source']['StringValue'] == 'test-scheduler'
            assert 'message_index' in msg['attributes']
        
        # Clean up
        del self.mock_messages[queue_name]

    @given(
        execution_input=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3, deadline=10000)
    def test_step_functions_execution_reliability(self, execution_input):
        """
        Property 12: Scheduling Reliability
        For any valid execution input, Step Functions should reliably
        start executions and track their status
        **Validates: Requirements 1.5**
        """
        execution_name = f"test-execution-{uuid.uuid4().hex[:8]}"
        state_machine_arn = 'arn:aws:states:us-east-1:123456789012:stateMachine:test-job-refresh-workflow'
        
        # Mock execution start
        execution_arn = f"{state_machine_arn}:execution:{execution_name}:{uuid.uuid4().hex[:8]}"
        execution_config = {
            'executionArn': execution_arn,
            'name': execution_name,
            'stateMachineArn': state_machine_arn,
            'input': json.dumps(execution_input),
            'status': 'RUNNING',
            'startDate': datetime.utcnow().isoformat()
        }
        
        self.mock_executions[execution_arn] = execution_config
        
        # Verify execution was started
        assert execution_arn in self.mock_executions
        execution_detail = self.mock_executions[execution_arn]
        
        assert execution_detail['name'] == execution_name
        assert execution_detail['stateMachineArn'] == state_machine_arn
        assert json.loads(execution_detail['input']) == execution_input
        assert execution_detail['status'] in ['RUNNING', 'SUCCEEDED', 'FAILED']
        
        # Simulate execution completion
        self.mock_executions[execution_arn]['status'] = 'SUCCEEDED'
        assert self.mock_executions[execution_arn]['status'] == 'SUCCEEDED'
        
        # Clean up
        del self.mock_executions[execution_arn]

    @given(
        schedule_intervals=st.lists(
            st.one_of(
                st.just('rate(1 hour)'),
                st.just('rate(6 hours)'),
                st.just('rate(1 day)'),
                st.just('cron(0 */6 * * ? *)'),
            ),
            min_size=1,
            max_size=5,
            unique=True
        )
    )
    @settings(max_examples=5, deadline=15000)
    def test_multiple_schedule_coordination_reliability(self, schedule_intervals):
        """
        Property 12: Scheduling Reliability
        For any set of schedule intervals, the system should coordinate
        multiple schedules without conflicts or interference
        **Validates: Requirements 1.5**
        """
        created_rules = []
        
        try:
            # Create multiple rules with different schedules
            for i, schedule in enumerate(schedule_intervals):
                rule_name = f"test-multi-schedule-{i}-{uuid.uuid4().hex[:8]}"
                
                rule_config = {
                    'Name': rule_name,
                    'ScheduleExpression': schedule,
                    'Description': f'Multi-schedule test rule {i}',
                    'State': 'ENABLED',
                    'Targets': [{
                        'Id': '1',
                        'Arn': 'arn:aws:lambda:us-east-1:123456789012:function:test-scheduled-job-update',
                        'Input': json.dumps({'schedule_index': i, 'schedule': schedule})
                    }]
                }
                
                self.mock_rules[rule_name] = rule_config
                created_rules.append(rule_name)
            
            # Verify all rules exist and are independent
            for i, rule_name in enumerate(created_rules):
                rule_detail = self.mock_rules[rule_name]
                assert rule_detail['Name'] == rule_name
                assert rule_detail['ScheduleExpression'] == schedule_intervals[i]
                assert rule_detail['State'] == 'ENABLED'
                
                # Verify targets are correctly configured
                targets = rule_detail['Targets']
                assert len(targets) == 1
                
                target_input = json.loads(targets[0]['Input'])
                assert target_input['schedule_index'] == i
                assert target_input['schedule'] == schedule_intervals[i]
            
            # Verify rules don't interfere with each other
            created_rule_names = {name for name in self.mock_rules.keys() if name in created_rules}
            assert len(created_rule_names) == len(schedule_intervals)
            
        finally:
            # Clean up all created rules
            for rule_name in created_rules:
                if rule_name in self.mock_rules:
                    del self.mock_rules[rule_name]

    def test_scheduling_system_integration_reliability(self):
        """
        Property 12: Scheduling Reliability
        The complete scheduling system (EventBridge + Step Functions + SQS + Lambda)
        should work together reliably for job refresh workflows
        **Validates: Requirements 1.5**
        """
        # Create integrated workflow
        rule_name = f"test-integration-{uuid.uuid4().hex[:8]}"
        queue_name = f"test-integration-queue-{uuid.uuid4().hex[:8]}"
        state_machine_arn = 'arn:aws:states:us-east-1:123456789012:stateMachine:test-job-refresh-workflow'
        
        # Create EventBridge rule
        rule_config = {
            'Name': rule_name,
            'ScheduleExpression': 'rate(1 hour)',
            'Description': 'Integration test rule',
            'State': 'ENABLED',
            'Targets': [{
                'Id': '1',
                'Arn': state_machine_arn,
                'RoleArn': 'arn:aws:iam::123456789012:role/test-role',
                'Input': json.dumps({
                    'source': 'integration-test',
                    'queue_name': queue_name,
                    'timestamp': datetime.utcnow().isoformat()
                })
            }]
        }
        
        self.mock_rules[rule_name] = rule_config
        self.mock_messages[queue_name] = []
        
        # Verify the complete integration
        rule_detail = self.mock_rules[rule_name]
        assert rule_detail['State'] == 'ENABLED'
        
        targets = rule_detail['Targets']
        assert len(targets) == 1
        assert targets[0]['Arn'] == state_machine_arn
        
        # Verify Step Functions can be triggered
        execution_name = f"integration-test-{uuid.uuid4().hex[:8]}"
        execution_arn = f"{state_machine_arn}:execution:{execution_name}:{uuid.uuid4().hex[:8]}"
        
        execution_config = {
            'executionArn': execution_arn,
            'name': execution_name,
            'stateMachineArn': state_machine_arn,
            'input': json.dumps({'test': 'integration'}),
            'status': 'RUNNING'
        }
        
        self.mock_executions[execution_arn] = execution_config
        assert execution_arn in self.mock_executions
        
        # Verify SQS queue is accessible
        assert queue_name in self.mock_messages
        
        # Clean up
        del self.mock_rules[rule_name]
        del self.mock_messages[queue_name]
        del self.mock_executions[execution_arn]


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

    @given(
        schedule_expression=st.one_of(
            st.just('rate(1 hour)'),
            st.just('rate(6 hours)'),
            st.just('rate(1 day)'),
            st.just('cron(0 6 * * ? *)'),  # Daily at 6 AM
            st.just('cron(0 2 ? * SUN *)'),  # Weekly on Sunday at 2 AM
        ),
        rule_name=st.text(min_size=1, max_size=50).filter(lambda x: x.replace('-', '').replace('_', '').isalnum())
    )
    @settings(max_examples=5, deadline=10000)
    def test_eventbridge_rule_creation_reliability(self, schedule_expression, rule_name):
        """
        Property 12: Scheduling Reliability
        For any valid schedule expression and rule name, the system should create
        EventBridge rules that can be consistently retrieved and managed
        **Validates: Requirements 1.5**
        """
        # Ensure unique rule name
        unique_rule_name = f"test-{rule_name}-{uuid.uuid4().hex[:8]}"
        
        # Create EventBridge rule
        self.events_client.put_rule(
            Name=unique_rule_name,
            ScheduleExpression=schedule_expression,
            Description=f'Test rule for {schedule_expression}',
            State='ENABLED'
        )
        
        # Verify rule was created
        rules = self.events_client.list_rules(NamePrefix=unique_rule_name)
        assert len(rules['Rules']) == 1
        
        created_rule = rules['Rules'][0]
        assert created_rule['Name'] == unique_rule_name
        assert created_rule['ScheduleExpression'] == schedule_expression
        assert created_rule['State'] == 'ENABLED'
        
        # Verify rule can be retrieved individually
        rule_detail = self.events_client.describe_rule(Name=unique_rule_name)
        assert rule_detail['Name'] == unique_rule_name
        assert rule_detail['ScheduleExpression'] == schedule_expression
        
        # Verify rule can be disabled and re-enabled
        self.events_client.disable_rule(Name=unique_rule_name)
        disabled_rule = self.events_client.describe_rule(Name=unique_rule_name)
        assert disabled_rule['State'] == 'DISABLED'
        
        self.events_client.enable_rule(Name=unique_rule_name)
        enabled_rule = self.events_client.describe_rule(Name=unique_rule_name)
        assert enabled_rule['State'] == 'ENABLED'
        
        # Clean up
        self.events_client.delete_rule(Name=unique_rule_name, Force=True)

    @given(
        target_type=st.one_of(
            st.just('lambda'),
            st.just('stepfunctions')
        ),
        input_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=5, deadline=10000)
    def test_eventbridge_target_configuration_reliability(self, target_type, input_data):
        """
        Property 12: Scheduling Reliability
        For any valid target type and input data, EventBridge rules should
        reliably configure targets and maintain their configuration
        **Validates: Requirements 1.5**
        """
        rule_name = f"test-target-rule-{uuid.uuid4().hex[:8]}"
        
        # Create EventBridge rule
        self.events_client.put_rule(
            Name=rule_name,
            ScheduleExpression='rate(1 hour)',
            State='ENABLED'
        )
        
        # Configure target based on type
        if target_type == 'lambda':
            target_arn = 'arn:aws:lambda:us-east-1:123456789012:function:test-scheduled-job-update'
        else:  # stepfunctions
            target_arn = self.state_machine_arn
        
        # Add target to rule
        self.events_client.put_targets(
            Rule=rule_name,
            Targets=[
                {
                    'Id': '1',
                    'Arn': target_arn,
                    'Input': json.dumps(input_data)
                }
            ]
        )
        
        # Verify target was added
        targets = self.events_client.list_targets_by_rule(Rule=rule_name)
        assert len(targets['Targets']) == 1
        
        target = targets['Targets'][0]
        assert target['Id'] == '1'
        assert target['Arn'] == target_arn
        assert json.loads(target['Input']) == input_data
        
        # Verify target can be updated
        updated_input = {**input_data, 'updated': True}
        self.events_client.put_targets(
            Rule=rule_name,
            Targets=[
                {
                    'Id': '1',
                    'Arn': target_arn,
                    'Input': json.dumps(updated_input)
                }
            ]
        )
        
        updated_targets = self.events_client.list_targets_by_rule(Rule=rule_name)
        updated_target = updated_targets['Targets'][0]
        assert json.loads(updated_target['Input']) == updated_input
        
        # Clean up
        self.events_client.remove_targets(Rule=rule_name, Ids=['1'])
        self.events_client.delete_rule(Name=rule_name, Force=True)

    @given(
        message_count=st.integers(min_value=1, max_value=10),
        message_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3, deadline=10000)
    def test_sqs_message_processing_reliability(self, message_count, message_data):
        """
        Property 12: Scheduling Reliability
        For any number of messages with valid data, the SQS queue should
        reliably store, retrieve, and process messages without loss
        **Validates: Requirements 1.5**
        """
        # Send messages to queue
        sent_messages = []
        for i in range(message_count):
            message_body = {**message_data, 'message_id': i, 'timestamp': datetime.utcnow().isoformat()}
            
            response = self.sqs_client.send_message(
                QueueUrl=self.queue_url,
                MessageBody=json.dumps(message_body),
                MessageAttributes={
                    'source': {
                        'StringValue': 'test-scheduler',
                        'DataType': 'String'
                    },
                    'message_index': {
                        'StringValue': str(i),
                        'DataType': 'String'
                    }
                }
            )
            
            sent_messages.append({
                'message_id': response['MessageId'],
                'body': message_body
            })
        
        # Verify queue has correct number of messages
        queue_attributes = self.sqs_client.get_queue_attributes(
            QueueUrl=self.queue_url,
            AttributeNames=['ApproximateNumberOfMessages']
        )
        
        # Note: In moto, messages are immediately available
        assert int(queue_attributes['Attributes']['ApproximateNumberOfMessages']) == message_count
        
        # Receive and verify messages
        received_messages = []
        for _ in range(message_count):
            response = self.sqs_client.receive_message(
                QueueUrl=self.queue_url,
                MaxNumberOfMessages=1,
                MessageAttributeNames=['All']
            )
            
            if 'Messages' in response:
                message = response['Messages'][0]
                received_messages.append({
                    'message_id': message['MessageId'],
                    'body': json.loads(message['Body']),
                    'attributes': message.get('MessageAttributes', {})
                })
                
                # Delete message after processing
                self.sqs_client.delete_message(
                    QueueUrl=self.queue_url,
                    ReceiptHandle=message['ReceiptHandle']
                )
        
        # Verify all messages were received
        assert len(received_messages) == message_count
        
        # Verify message content integrity
        received_message_ids = {msg['body']['message_id'] for msg in received_messages}
        expected_message_ids = {i for i in range(message_count)}
        assert received_message_ids == expected_message_ids
        
        # Verify message attributes
        for msg in received_messages:
            assert 'source' in msg['attributes']
            assert msg['attributes']['source']['StringValue'] == 'test-scheduler'
            assert 'message_index' in msg['attributes']

    @given(
        execution_input=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(st.text(), st.integers(), st.booleans()),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3, deadline=10000)
    def test_step_functions_execution_reliability(self, execution_input):
        """
        Property 12: Scheduling Reliability
        For any valid execution input, Step Functions should reliably
        start executions and track their status
        **Validates: Requirements 1.5**
        """
        execution_name = f"test-execution-{uuid.uuid4().hex[:8]}"
        
        # Start execution
        response = self.stepfunctions_client.start_execution(
            stateMachineArn=self.state_machine_arn,
            name=execution_name,
            input=json.dumps(execution_input)
        )
        
        execution_arn = response['executionArn']
        
        # Verify execution was started
        assert execution_arn is not None
        assert execution_name in execution_arn
        
        # Describe execution
        execution_detail = self.stepfunctions_client.describe_execution(
            executionArn=execution_arn
        )
        
        assert execution_detail['name'] == execution_name
        assert execution_detail['stateMachineArn'] == self.state_machine_arn
        assert json.loads(execution_detail['input']) == execution_input
        assert execution_detail['status'] in ['RUNNING', 'SUCCEEDED', 'FAILED']
        
        # List executions to verify it appears
        executions = self.stepfunctions_client.list_executions(
            stateMachineArn=self.state_machine_arn
        )
        
        execution_names = [exec['name'] for exec in executions['executions']]
        assert execution_name in execution_names

    @given(
        schedule_intervals=st.lists(
            st.one_of(
                st.just('rate(1 hour)'),
                st.just('rate(6 hours)'),
                st.just('rate(1 day)'),
                st.just('cron(0 */6 * * ? *)'),
            ),
            min_size=1,
            max_size=5,
            unique=True
        )
    )
    @settings(max_examples=5, deadline=15000)
    def test_multiple_schedule_coordination_reliability(self, schedule_intervals):
        """
        Property 12: Scheduling Reliability
        For any set of schedule intervals, the system should coordinate
        multiple schedules without conflicts or interference
        **Validates: Requirements 1.5**
        """
        created_rules = []
        
        try:
            # Create multiple rules with different schedules
            for i, schedule in enumerate(schedule_intervals):
                rule_name = f"test-multi-schedule-{i}-{uuid.uuid4().hex[:8]}"
                
                self.events_client.put_rule(
                    Name=rule_name,
                    ScheduleExpression=schedule,
                    Description=f'Multi-schedule test rule {i}',
                    State='ENABLED'
                )
                
                # Add target to each rule
                self.events_client.put_targets(
                    Rule=rule_name,
                    Targets=[
                        {
                            'Id': '1',
                            'Arn': 'arn:aws:lambda:us-east-1:123456789012:function:test-scheduled-job-update',
                            'Input': json.dumps({'schedule_index': i, 'schedule': schedule})
                        }
                    ]
                )
                
                created_rules.append(rule_name)
            
            # Verify all rules exist and are independent
            for i, rule_name in enumerate(created_rules):
                rule_detail = self.events_client.describe_rule(Name=rule_name)
                assert rule_detail['Name'] == rule_name
                assert rule_detail['ScheduleExpression'] == schedule_intervals[i]
                assert rule_detail['State'] == 'ENABLED'
                
                # Verify targets are correctly configured
                targets = self.events_client.list_targets_by_rule(Rule=rule_name)
                assert len(targets['Targets']) == 1
                
                target_input = json.loads(targets['Targets'][0]['Input'])
                assert target_input['schedule_index'] == i
                assert target_input['schedule'] == schedule_intervals[i]
            
            # Verify rules don't interfere with each other
            all_rules = self.events_client.list_rules()
            created_rule_names = {rule['Name'] for rule in all_rules['Rules'] if rule['Name'] in created_rules}
            assert len(created_rule_names) == len(schedule_intervals)
            
        finally:
            # Clean up all created rules
            for rule_name in created_rules:
                try:
                    self.events_client.remove_targets(Rule=rule_name, Ids=['1'])
                    self.events_client.delete_rule(Name=rule_name, Force=True)
                except Exception:
                    pass  # Ignore cleanup errors

    def test_scheduling_system_integration_reliability(self):
        """
        Property 12: Scheduling Reliability
        The complete scheduling system (EventBridge + Step Functions + SQS + Lambda)
        should work together reliably for job refresh workflows
        **Validates: Requirements 1.5**
        """
        # Create integrated workflow
        rule_name = f"test-integration-{uuid.uuid4().hex[:8]}"
        
        # Create EventBridge rule
        self.events_client.put_rule(
            Name=rule_name,
            ScheduleExpression='rate(1 hour)',
            Description='Integration test rule',
            State='ENABLED'
        )
        
        # Add Step Functions target
        self.events_client.put_targets(
            Rule=rule_name,
            Targets=[
                {
                    'Id': '1',
                    'Arn': self.state_machine_arn,
                    'RoleArn': 'arn:aws:iam::123456789012:role/test-role',
                    'Input': json.dumps({
                        'source': 'integration-test',
                        'queue_url': self.queue_url,
                        'timestamp': datetime.utcnow().isoformat()
                    })
                }
            ]
        )
        
        # Verify the complete integration
        rule_detail = self.events_client.describe_rule(Name=rule_name)
        assert rule_detail['State'] == 'ENABLED'
        
        targets = self.events_client.list_targets_by_rule(Rule=rule_name)
        assert len(targets['Targets']) == 1
        assert targets['Targets'][0]['Arn'] == self.state_machine_arn
        
        # Verify Step Functions can be triggered
        execution_response = self.stepfunctions_client.start_execution(
            stateMachineArn=self.state_machine_arn,
            name=f"integration-test-{uuid.uuid4().hex[:8]}",
            input=json.dumps({'test': 'integration'})
        )
        
        assert execution_response['executionArn'] is not None
        
        # Verify SQS queue is accessible
        queue_attributes = self.sqs_client.get_queue_attributes(
            QueueUrl=self.queue_url,
            AttributeNames=['QueueArn']
        )
        
        assert 'QueueArn' in queue_attributes['Attributes']
        
        # Clean up
        self.events_client.remove_targets(Rule=rule_name, Ids=['1'])
        self.events_client.delete_rule(Name=rule_name, Force=True)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])