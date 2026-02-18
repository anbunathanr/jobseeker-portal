import json
import boto3
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

@dataclass
class InterviewSession:
    """Interview session data model"""
    session_id: str
    user_id: str
    job_id: str
    interview_type: str  # technical, behavioral, mixed
    role_type: str
    questions: List[Dict]
    responses: List[Dict]
    overall_score: float
    session_timestamp: str

@dataclass
class Question:
    """Interview question data model"""
    question_id: str
    question_text: str
    question_type: str
    role_type: str
    timestamp: str

@dataclass
class Response:
    """Interview response data model"""
    question_id: str
    response_text: str
    evaluation: Dict
    timestamp: str

@dataclass
class EvaluationResult:
    """Response evaluation result data model"""
    score: float
    strengths: List[str]
    improvements: List[str]
    feedback: str
    timestamp: str

class InterviewSimulator:
    """
    Interview simulator with Amazon Bedrock integration and WebSocket support
    """
    
    def __init__(self):
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.opensearch_client = boto3.client('opensearch-serverless')
        self.dynamodb = boto3.resource('dynamodb')
        self.apigateway_client = boto3.client('apigatewaymanagementapi')
        
        # DynamoDB tables
        self.user_sessions_table = self.dynamodb.Table('user-sessions')
        self.interview_sessions_table = self.dynamodb.Table('interview-sessions')

def lambda_handler(event, context):
    """
    Lambda function for interview simulation using Amazon Bedrock and WebSocket API
    """
    try:
        # Initialize service
        simulator = InterviewSimulator()
        
        # Handle WebSocket events
        route_key = event.get('requestContext', {}).get('routeKey')
        connection_id = event.get('requestContext', {}).get('connectionId')
        domain_name = event.get('requestContext', {}).get('domainName')
        stage = event.get('requestContext', {}).get('stage')
        
        # Set up API Gateway Management API endpoint
        if domain_name and stage:
            simulator.apigateway_client = boto3.client(
                'apigatewaymanagementapi',
                endpoint_url=f'https://{domain_name}/{stage}'
            )
        
        logger.info(f"Processing WebSocket route: {route_key} for connection: {connection_id}")
        
        if route_key == '$connect':
            return handle_connect(connection_id, simulator)
        elif route_key == '$disconnect':
            return handle_disconnect(connection_id, simulator)
        elif route_key == 'startInterview':
            return handle_start_interview(event, connection_id, simulator)
        elif route_key == 'submitResponse':
            return handle_submit_response(event, connection_id, simulator)
        elif route_key == 'getQuestion':
            return handle_get_question(event, connection_id, simulator)
        elif route_key == 'endInterview':
            return handle_end_interview(event, connection_id, simulator)
        else:
            logger.error(f"Unknown route: {route_key}")
            return create_websocket_response(400, {'error': 'Unknown route'})
            
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return create_websocket_response(500, {'error': str(e)})

def handle_connect(connection_id: str, simulator: InterviewSimulator) -> Dict:
    """Handle WebSocket connection"""
    try:
        # Store connection in DynamoDB
        simulator.user_sessions_table.put_item(
            Item={
                'sessionId': connection_id,
                'connectionId': connection_id,
                'status': 'connected',
                'connectedAt': datetime.utcnow().isoformat(),
                'ttl': int(datetime.utcnow().timestamp()) + 3600  # 1 hour TTL
            }
        )
        
        logger.info(f"WebSocket connection established: {connection_id}")
        return create_websocket_response(200, {'message': 'Connected successfully'})
        
    except Exception as e:
        logger.error(f"Error handling connect: {str(e)}")
        return create_websocket_response(500, {'error': str(e)})

def handle_disconnect(connection_id: str, simulator: InterviewSimulator) -> Dict:
    """Handle WebSocket disconnection"""
    try:
        # Clean up connection from DynamoDB
        simulator.user_sessions_table.delete_item(
            Key={'sessionId': connection_id}
        )
        
        logger.info(f"WebSocket connection closed: {connection_id}")
        return create_websocket_response(200, {'message': 'Disconnected successfully'})
        
    except Exception as e:
        logger.error(f"Error handling disconnect: {str(e)}")
        return create_websocket_response(500, {'error': str(e)})

def handle_start_interview(event: Dict, connection_id: str, simulator: InterviewSimulator) -> Dict:
    """Start interview session"""
    try:
        # Parse message body
        body = json.loads(event.get('body', '{}'))
        
        # Extract parameters
        user_id = body.get('user_id')
        job_id = body.get('job_id')
        interview_type = body.get('interview_type', 'mixed')  # technical, behavioral, mixed
        role_type = body.get('role_type', 'software_engineer')
        
        # Validate required parameters
        if not user_id:
            return send_websocket_message(
                connection_id, 
                simulator.apigateway_client,
                {'error': 'user_id is required'}
            )
        
        # Generate session ID
        session_id = f"{user_id}_{int(datetime.utcnow().timestamp())}"
        
        # Create interview session
        interview_session = InterviewSession(
            session_id=session_id,
            user_id=user_id,
            job_id=job_id or 'general',
            interview_type=interview_type,
            role_type=role_type,
            questions=[],
            responses=[],
            overall_score=0.0,
            session_timestamp=datetime.utcnow().isoformat()
        )
        
        # Store session in DynamoDB
        simulator.interview_sessions_table.put_item(
            Item={
                'sessionId': session_id,
                'userId': user_id,
                'jobId': job_id or 'general',
                'interviewType': interview_type,
                'roleType': role_type,
                'status': 'active',
                'questions': [],
                'responses': [],
                'overallScore': 0.0,
                'sessionTimestamp': interview_session.session_timestamp,
                'connectionId': connection_id,
                'ttl': int(datetime.utcnow().timestamp()) + 7200  # 2 hours TTL
            }
        )
        
        # Update connection with session info
        simulator.user_sessions_table.update_item(
            Key={'sessionId': connection_id},
            UpdateExpression='SET interviewSessionId = :session_id, userId = :user_id',
            ExpressionAttributeValues={
                ':session_id': session_id,
                ':user_id': user_id
            }
        )
        
        # Generate first question
        first_question = generate_interview_question(
            interview_type, role_type, [], simulator.bedrock_client, user_id, simulator.opensearch_client
        )
        
        # Send response
        response_data = {
            'action': 'interviewStarted',
            'session_id': session_id,
            'interview_type': interview_type,
            'role_type': role_type,
            'first_question': first_question,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return send_websocket_message(connection_id, simulator.apigateway_client, response_data)
        
    except Exception as e:
        logger.error(f"Error starting interview: {str(e)}")
        return send_websocket_message(
            connection_id, 
            simulator.apigateway_client,
            {'error': f'Failed to start interview: {str(e)}'}
        )

def handle_submit_response(event: Dict, connection_id: str, simulator: InterviewSimulator) -> Dict:
    """Handle interview response submission"""
    try:
        # Parse message body
        body = json.loads(event.get('body', '{}'))
        
        # Extract parameters
        session_id = body.get('session_id')
        question_id = body.get('question_id')
        response_text = body.get('response')
        
        # Validate parameters
        if not all([session_id, question_id, response_text]):
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'session_id, question_id, and response are required'}
            )
        
        # Get session from DynamoDB
        session_response = simulator.interview_sessions_table.get_item(
            Key={'sessionId': session_id}
        )
        
        if 'Item' not in session_response:
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'Interview session not found'}
            )
        
        session_data = session_response['Item']
        
        # Evaluate response using Bedrock
        evaluation = evaluate_interview_response(
            question_id, response_text, session_data, simulator.bedrock_client
        )
        
        # Generate adaptive feedback
        enhanced_evaluation = generate_adaptive_feedback(evaluation, session_data)
        
        # Store response and update session
        response_record = {
            'question_id': question_id,
            'response': response_text,
            'evaluation': enhanced_evaluation,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Update session with response and question
        current_questions = session_data.get('questions', [])
        current_responses = session_data.get('responses', [])
        
        # Add current question to questions list if not already there
        question_exists = any(q.get('question_id') == question_id for q in current_questions)
        if not question_exists:
            # Find the question from previous interactions or create placeholder
            question_record = {
                'question_id': question_id,
                'question_text': 'Question text not found',
                'question_type': session_data['interviewType'],
                'role_type': session_data['roleType'],
                'timestamp': datetime.utcnow().isoformat()
            }
            current_questions.append(question_record)
        
        current_responses.append(response_record)
        
        # Calculate updated overall score
        all_scores = [r.get('evaluation', {}).get('score', 0) for r in current_responses]
        updated_score = sum(all_scores) / len(all_scores) if all_scores else 0
        
        # Update session in DynamoDB
        simulator.interview_sessions_table.update_item(
            Key={'sessionId': session_id},
            UpdateExpression='SET questions = :questions, responses = :responses, overallScore = :score, lastUpdated = :updated',
            ExpressionAttributeValues={
                ':questions': current_questions,
                ':responses': current_responses,
                ':score': updated_score,
                ':updated': datetime.utcnow().isoformat()
            }
        )
        
        # Calculate real-time performance metrics
        real_time_metrics = calculate_real_time_score(
            current_responses, session_data['interviewType'], session_data['roleType']
        )
        
        # Generate next question
        next_question = generate_interview_question(
            session_data['interviewType'],
            session_data['roleType'],
            current_questions,
            simulator.bedrock_client,
            session_data['userId'],
            simulator.opensearch_client
        )
        
        # Send response with evaluation, metrics, and next question
        response_data = {
            'action': 'responseEvaluated',
            'session_id': session_id,
            'evaluation': enhanced_evaluation,
            'real_time_metrics': real_time_metrics,
            'next_question': next_question,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return send_websocket_message(connection_id, simulator.apigateway_client, response_data)
        
    except Exception as e:
        logger.error(f"Error submitting response: {str(e)}")
        return send_websocket_message(
            connection_id,
            simulator.apigateway_client,
            {'error': f'Failed to submit response: {str(e)}'}
        )

def handle_get_question(event: Dict, connection_id: str, simulator: InterviewSimulator) -> Dict:
    """Get next interview question"""
    try:
        # Parse message body
        body = json.loads(event.get('body', '{}'))
        session_id = body.get('session_id')
        
        if not session_id:
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'session_id is required'}
            )
        
        # Get session from DynamoDB
        session_response = simulator.interview_sessions_table.get_item(
            Key={'sessionId': session_id}
        )
        
        if 'Item' not in session_response:
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'Interview session not found'}
            )
        
        session_data = session_response['Item']
        
        # Generate question
        question = generate_interview_question(
            session_data['interviewType'],
            session_data['roleType'],
            session_data.get('questions', []),
            simulator.bedrock_client,
            session_data['userId'],
            simulator.opensearch_client
        )
        
        # Send question
        response_data = {
            'action': 'questionGenerated',
            'session_id': session_id,
            'question': question,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return send_websocket_message(connection_id, simulator.apigateway_client, response_data)
        
    except Exception as e:
        logger.error(f"Error getting question: {str(e)}")
        return send_websocket_message(
            connection_id,
            simulator.apigateway_client,
            {'error': f'Failed to get question: {str(e)}'}
        )

def handle_end_interview(event: Dict, connection_id: str, simulator: InterviewSimulator) -> Dict:
    """End interview session and generate final report"""
    try:
        # Parse message body
        body = json.loads(event.get('body', '{}'))
        session_id = body.get('session_id')
        
        if not session_id:
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'session_id is required'}
            )
        
        # Get session from DynamoDB
        session_response = simulator.interview_sessions_table.get_item(
            Key={'sessionId': session_id}
        )
        
        if 'Item' not in session_response:
            return send_websocket_message(
                connection_id,
                simulator.apigateway_client,
                {'error': 'Interview session not found'}
            )
        
        session_data = session_response['Item']
        
        # Generate final feedback report
        final_report = generate_final_feedback(session_data, simulator.bedrock_client)
        
        # Update session status
        simulator.interview_sessions_table.update_item(
            Key={'sessionId': session_id},
            UpdateExpression='SET #status = :status, finalReport = :report, endedAt = :ended_at',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':status': 'completed',
                ':report': final_report,
                ':ended_at': datetime.utcnow().isoformat()
            }
        )
        
        # Send final report
        response_data = {
            'action': 'interviewEnded',
            'session_id': session_id,
            'final_report': final_report,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return send_websocket_message(connection_id, simulator.apigateway_client, response_data)
        
    except Exception as e:
        logger.error(f"Error ending interview: {str(e)}")
        return send_websocket_message(
            connection_id,
            simulator.apigateway_client,
            {'error': f'Failed to end interview: {str(e)}'}
        )

def generate_interview_question(interview_type: str, role_type: str, 
                              previous_questions: List[Dict], bedrock_client, 
                              user_id: str = None, opensearch_client = None) -> Dict:
    """Generate interview question using Bedrock with RAG-powered resume analysis"""
    try:
        question_id = f"q_{int(datetime.utcnow().timestamp())}"
        
        # Create context for question generation
        role_context = get_role_context(role_type)
        question_history = [q.get('question_text', '') for q in previous_questions]
        
        # Retrieve resume context using RAG if user_id provided
        resume_context = ""
        if user_id and opensearch_client:
            resume_context = retrieve_resume_context(user_id, opensearch_client)
        
        # Build prompt for Bedrock with resume context
        prompt = build_question_generation_prompt(
            interview_type, role_type, role_context, question_history, resume_context
        )
        
        # Call Bedrock to generate question
        try:
            response = bedrock_client.invoke_model(
                modelId='anthropic.claude-3-sonnet-20240229-v1:0',
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 500,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                })
            )
            
            response_body = json.loads(response['body'].read())
            question_text = response_body['content'][0]['text'].strip()
            
        except Exception as bedrock_error:
            logger.warning(f"Bedrock call failed, using fallback: {str(bedrock_error)}")
            question_text = get_fallback_question(interview_type, role_type, len(previous_questions))
        
        return {
            'question_id': question_id,
            'question_text': question_text,
            'question_type': interview_type,
            'role_type': role_type,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating question: {str(e)}")
        return {
            'question_id': 'error',
            'question_text': 'Tell me about yourself and your experience.',
            'question_type': 'general',
            'role_type': role_type,
            'timestamp': datetime.utcnow().isoformat()
        }

def evaluate_interview_response(question_id: str, response_text: str, 
                              session_data: Dict, bedrock_client) -> Dict:
    """Evaluate interview response using Bedrock"""
    try:
        # Get question details
        questions = session_data.get('questions', [])
        current_question = None
        for q in questions:
            if q.get('question_id') == question_id:
                current_question = q
                break
        
        if not current_question:
            current_question = {'question_text': 'Unknown question', 'question_type': 'general'}
        
        # Build evaluation prompt
        prompt = build_evaluation_prompt(
            current_question, response_text, session_data['roleType'], session_data['interviewType']
        )
        
        try:
            # Call Bedrock for evaluation
            response = bedrock_client.invoke_model(
                modelId='anthropic.claude-3-sonnet-20240229-v1:0',
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 800,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                })
            )
            
            response_body = json.loads(response['body'].read())
            evaluation_text = response_body['content'][0]['text'].strip()
            
            # Parse structured evaluation from response
            evaluation = parse_evaluation_response(evaluation_text)
            
        except Exception as bedrock_error:
            logger.warning(f"Bedrock evaluation failed, using fallback: {str(bedrock_error)}")
            evaluation = get_fallback_evaluation(response_text)
        
        evaluation['timestamp'] = datetime.utcnow().isoformat()
        return evaluation
        
    except Exception as e:
        logger.error(f"Error evaluating response: {str(e)}")
        return {
            'score': 5.0,
            'strengths': [],
            'improvements': ['Response evaluation failed'],
            'feedback': 'Unable to evaluate response due to technical error.',
            'timestamp': datetime.utcnow().isoformat()
        }

def generate_final_feedback(session_data: Dict, bedrock_client) -> Dict:
    """Generate final interview feedback report using Bedrock"""
    try:
        responses = session_data.get('responses', [])
        
        if not responses:
            return {
                'overall_score': 0.0,
                'summary': 'No responses recorded',
                'strengths': [],
                'improvements': [],
                'recommendations': []
            }
        
        # Calculate average score
        scores = [r.get('evaluation', {}).get('score', 0) for r in responses]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        # Build comprehensive feedback prompt
        prompt = build_final_feedback_prompt(session_data, responses, avg_score)
        
        try:
            # Call Bedrock for comprehensive feedback
            response = bedrock_client.invoke_model(
                modelId='anthropic.claude-3-sonnet-20240229-v1:0',
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 1000,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                })
            )
            
            response_body = json.loads(response['body'].read())
            feedback_text = response_body['content'][0]['text'].strip()
            
            # Parse structured feedback
            final_feedback = parse_final_feedback_response(feedback_text, avg_score, len(responses))
            
        except Exception as bedrock_error:
            logger.warning(f"Bedrock final feedback failed, using fallback: {str(bedrock_error)}")
            final_feedback = get_fallback_final_feedback(avg_score, len(responses))
        
        final_feedback['timestamp'] = datetime.utcnow().isoformat()
        return final_feedback
        
    except Exception as e:
        logger.error(f"Error generating final feedback: {str(e)}")
        return {
            'overall_score': 0.0,
            'summary': 'Error generating feedback',
            'strengths': [],
            'improvements': [],
            'recommendations': [],
            'error': str(e)
        }

def send_websocket_message(connection_id: str, apigateway_client, data: Dict) -> Dict:
    """Send message to WebSocket client"""
    try:
        apigateway_client.post_to_connection(
            ConnectionId=connection_id,
            Data=json.dumps(data)
        )
        
        logger.info(f"Sent WebSocket message to {connection_id}")
        return create_websocket_response(200, {'message': 'Message sent successfully'})
        
    except apigateway_client.exceptions.GoneException:
        logger.warning(f"Connection {connection_id} is no longer available")
        return create_websocket_response(410, {'error': 'Connection gone'})
    except Exception as e:
        logger.error(f"Error sending WebSocket message: {str(e)}")
        return create_websocket_response(500, {'error': str(e)})

def create_websocket_response(status_code: int, data: Dict) -> Dict:
    """Create WebSocket response"""
    return {
        'statusCode': status_code,
        'body': json.dumps(data) if data else ''
    }

def get_role_context(role_type: str) -> str:
    """Get context information for specific role types"""
    role_contexts = {
        'software_engineer': {
            'focus': 'software development, algorithms, system design, coding practices',
            'skills': 'programming languages, data structures, software architecture, debugging',
            'responsibilities': 'writing clean code, solving technical problems, collaborating with teams'
        },
        'data_scientist': {
            'focus': 'data analysis, machine learning, statistical modeling, data visualization',
            'skills': 'Python/R, SQL, statistics, ML algorithms, data preprocessing',
            'responsibilities': 'analyzing data, building predictive models, presenting insights'
        },
        'product_manager': {
            'focus': 'product strategy, user experience, market analysis, stakeholder management',
            'skills': 'product roadmapping, user research, analytics, communication',
            'responsibilities': 'defining product vision, prioritizing features, coordinating teams'
        },
        'devops_engineer': {
            'focus': 'infrastructure, automation, deployment, monitoring, scalability',
            'skills': 'cloud platforms, CI/CD, containerization, scripting, monitoring tools',
            'responsibilities': 'maintaining infrastructure, automating processes, ensuring reliability'
        },
        'ui_ux_designer': {
            'focus': 'user interface design, user experience, prototyping, design systems',
            'skills': 'design tools, user research, wireframing, visual design, usability testing',
            'responsibilities': 'creating user-friendly interfaces, conducting user research, design iteration'
        },
        'marketing_sales': {
            'focus': 'market research, customer acquisition, sales strategy, brand management',
            'skills': 'market analysis, communication, CRM tools, campaign management, negotiation',
            'responsibilities': 'generating leads, building relationships, driving revenue growth'
        }
    }
    
    return role_contexts.get(role_type, role_contexts['software_engineer'])

def build_question_generation_prompt(interview_type: str, role_type: str, 
                                   role_context: Dict, question_history: List[str], 
                                   resume_context: str = "") -> str:
    """Build prompt for Bedrock question generation with resume context"""
    
    resume_section = ""
    if resume_context:
        resume_section = f"""
Candidate Resume Context:
{resume_context}

Use this resume information to personalize the question and make it relevant to the candidate's background and experience."""

    base_prompt = f"""You are an expert interviewer conducting a {interview_type} interview for a {role_type.replace('_', ' ')} position.

Role Context:
- Focus areas: {role_context['focus']}
- Key skills: {role_context['skills']}
- Responsibilities: {role_context['responsibilities']}

Interview Type: {interview_type}
- Technical: Focus on technical skills, problem-solving, and domain expertise
- Behavioral: Focus on past experiences, soft skills, and situational responses
- Mixed: Combine technical and behavioral elements

Previous questions asked: {len(question_history)}
{chr(10).join([f"- {q}" for q in question_history[-3:]]) if question_history else "None"}
{resume_section}

Generate ONE interview question that:
1. Is appropriate for the {interview_type} interview type
2. Is relevant to the {role_type.replace('_', ' ')} role
3. Is different from previous questions
4. Is clear and specific
5. Allows for meaningful evaluation
6. {f"Is personalized based on the candidate's resume" if resume_context else "Is suitable for a general candidate"}

Return only the question text, no additional formatting or explanation."""

    return base_prompt

def build_evaluation_prompt(question: Dict, response: str, role_type: str, interview_type: str) -> str:
    """Build prompt for Bedrock response evaluation"""
    
    prompt = f"""You are an expert interviewer evaluating a candidate's response for a {role_type.replace('_', ' ')} position.

Question: {question.get('question_text', 'Unknown question')}
Question Type: {question.get('question_type', interview_type)}
Candidate Response: {response}

Evaluate this response and provide structured feedback in the following JSON format:
{{
    "score": <number between 1-10>,
    "strengths": ["strength1", "strength2", ...],
    "improvements": ["improvement1", "improvement2", ...],
    "feedback": "Detailed feedback paragraph"
}}

Evaluation Criteria:
- Relevance and completeness of the answer
- Technical accuracy (for technical questions)
- Communication clarity
- Specific examples and details provided
- Problem-solving approach demonstrated

Provide constructive, actionable feedback that helps the candidate improve."""

    return prompt

def build_final_feedback_prompt(session_data: Dict, responses: List[Dict], avg_score: float) -> str:
    """Build prompt for comprehensive final feedback"""
    
    role_type = session_data.get('roleType', 'software_engineer')
    interview_type = session_data.get('interviewType', 'mixed')
    
    # Summarize responses for context
    response_summary = []
    for i, resp in enumerate(responses[-5:], 1):  # Last 5 responses
        eval_data = resp.get('evaluation', {})
        response_summary.append(f"Q{i}: Score {eval_data.get('score', 0)}/10")
    
    prompt = f"""You are an expert interviewer providing comprehensive final feedback for a {role_type.replace('_', ' ')} candidate.

Interview Summary:
- Interview Type: {interview_type}
- Total Questions: {len(responses)}
- Average Score: {avg_score:.1f}/10
- Recent Performance: {', '.join(response_summary)}

Provide comprehensive final feedback in the following JSON format:
{{
    "overall_score": {avg_score},
    "summary": "Brief overall assessment",
    "strengths": ["key strength 1", "key strength 2", "key strength 3"],
    "improvements": ["improvement area 1", "improvement area 2", "improvement area 3"],
    "recommendations": ["specific recommendation 1", "specific recommendation 2", "specific recommendation 3"],
    "total_questions": {len(responses)},
    "session_duration": "Estimated duration"
}}

Focus on:
1. Overall performance assessment
2. Key strengths demonstrated
3. Areas needing improvement
4. Specific, actionable recommendations for growth
5. Role-specific advice for {role_type.replace('_', ' ')} positions

Be constructive, specific, and encouraging while providing honest assessment."""

    return prompt

def parse_evaluation_response(evaluation_text: str) -> Dict:
    """Parse structured evaluation from Bedrock response"""
    try:
        # Try to extract JSON from the response
        import re
        json_match = re.search(r'\{.*\}', evaluation_text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        
        # Fallback parsing if JSON extraction fails
        return {
            'score': 7.0,
            'strengths': ['Response provided'],
            'improvements': ['Could be more detailed'],
            'feedback': evaluation_text[:200] + '...' if len(evaluation_text) > 200 else evaluation_text
        }
    except:
        return get_fallback_evaluation(evaluation_text)

def parse_final_feedback_response(feedback_text: str, avg_score: float, total_questions: int) -> Dict:
    """Parse structured final feedback from Bedrock response"""
    try:
        # Try to extract JSON from the response
        import re
        json_match = re.search(r'\{.*\}', feedback_text, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            parsed['overall_score'] = avg_score  # Ensure consistency
            parsed['total_questions'] = total_questions
            return parsed
        
        # Fallback parsing
        return get_fallback_final_feedback(avg_score, total_questions)
    except:
        return get_fallback_final_feedback(avg_score, total_questions)

def get_fallback_question(interview_type: str, role_type: str, question_count: int) -> str:
    """Get fallback question when Bedrock is unavailable"""
    
    fallback_questions = {
        'technical': {
            'software_engineer': [
                "Explain the difference between a stack and a queue data structure.",
                "How would you optimize a slow database query?",
                "Describe the concept of Big O notation and its importance.",
                "Walk me through how you would design a caching system.",
                "Explain the differences between SQL and NoSQL databases."
            ],
            'data_scientist': [
                "Explain the bias-variance tradeoff in machine learning.",
                "How would you handle missing data in a dataset?",
                "Describe the difference between supervised and unsupervised learning.",
                "How do you evaluate the performance of a machine learning model?",
                "Explain overfitting and how to prevent it."
            ],
            'devops_engineer': [
                "Explain the concept of Infrastructure as Code.",
                "How would you implement a CI/CD pipeline?",
                "Describe the differences between containers and virtual machines.",
                "How do you monitor application performance in production?",
                "Explain blue-green deployment strategy."
            ]
        },
        'behavioral': [
            "Tell me about a time when you had to work with a difficult team member.",
            "Describe a challenging project you worked on and how you overcame obstacles.",
            "How do you handle tight deadlines and pressure?",
            "Tell me about a time when you had to learn something new quickly.",
            "Describe a situation where you had to make a difficult decision."
        ],
        'mixed': [
            "Walk me through how you would design a URL shortening service like bit.ly.",
            "Describe a time when you had to learn a new technology quickly for a project.",
            "How would you approach debugging a production issue?",
            "Tell me about a technical challenge you faced and how you solved it.",
            "How do you stay updated with new technologies in your field?"
        ]
    }
    
    if interview_type == 'technical' and role_type in fallback_questions['technical']:
        questions = fallback_questions['technical'][role_type]
    else:
        questions = fallback_questions.get(interview_type, fallback_questions['mixed'])
    
    return questions[question_count % len(questions)]

def get_fallback_evaluation(response_text: str) -> Dict:
    """Get fallback evaluation when Bedrock is unavailable"""
    
    # Simple heuristic evaluation
    response_length = len(response_text.split())
    
    if response_length < 10:
        score = 4.0
        feedback = "Response is quite brief. Consider providing more detailed explanations and examples."
        improvements = ["Provide more detailed responses", "Include specific examples"]
    elif response_length < 50:
        score = 6.0
        feedback = "Good response with adequate detail. Could benefit from more specific examples."
        improvements = ["Add more specific examples", "Elaborate on key points"]
    else:
        score = 7.5
        feedback = "Comprehensive response with good detail and examples."
        improvements = ["Continue providing detailed responses"]
    
    return {
        'score': score,
        'strengths': ['Clear communication', 'Adequate response length'],
        'improvements': improvements,
        'feedback': feedback
    }

def get_fallback_final_feedback(avg_score: float, total_questions: int) -> Dict:
    """Get fallback final feedback when Bedrock is unavailable"""
    
    if avg_score >= 8.0:
        summary = "Excellent performance throughout the interview"
        strengths = ["Strong technical knowledge", "Clear communication", "Good problem-solving approach"]
        improvements = ["Continue building on current strengths", "Stay updated with latest trends"]
    elif avg_score >= 6.0:
        summary = "Good performance with room for improvement"
        strengths = ["Solid foundation", "Willingness to engage", "Basic understanding demonstrated"]
        improvements = ["Practice more complex scenarios", "Provide more detailed examples", "Improve technical depth"]
    else:
        summary = "Performance indicates need for additional preparation"
        strengths = ["Participated actively", "Showed effort"]
        improvements = ["Study fundamental concepts", "Practice interview questions", "Seek additional training"]
    
    return {
        'overall_score': avg_score,
        'summary': summary,
        'strengths': strengths,
        'improvements': improvements,
        'recommendations': ["Practice regularly", "Seek feedback", "Continue learning"],
        'total_questions': total_questions,
        'session_duration': f"Approximately {total_questions * 5} minutes"
    }

def retrieve_resume_context(user_id: str, opensearch_client) -> str:
    """Retrieve resume context from OpenSearch for RAG-powered question generation"""
    try:
        # Search for user's resume in OpenSearch
        search_body = {
            "query": {
                "term": {
                    "user_id": user_id
                }
            },
            "size": 1,
            "_source": ["content_text", "skills", "experience_years", "education_level", "career_focus"]
        }
        
        # Note: This is a placeholder for OpenSearch integration
        # In a real implementation, you would use the OpenSearch client
        # response = opensearch_client.search(index="resumes-embeddings", body=search_body)
        
        # For now, return empty context since OpenSearch integration would require
        # proper configuration and the actual service to be running
        logger.info(f"Attempting to retrieve resume context for user: {user_id}")
        return ""
        
    except Exception as e:
        logger.warning(f"Failed to retrieve resume context for user {user_id}: {str(e)}")
        return ""

@dataclass
class FeedbackReport:
    """Feedback report data model"""
    session_id: str
    overall_score: float
    summary: str
    strengths: List[str]
    improvements: List[str]
    recommendations: List[str]
    total_questions: int
    session_duration: str
    timestamp: str

def calculate_real_time_score(responses: List[Dict], interview_type: str, role_type: str) -> Dict:
    """Calculate real-time performance metrics and scoring"""
    try:
        if not responses:
            return {
                'current_score': 0.0,
                'trend': 'neutral',
                'performance_level': 'beginning',
                'question_count': 0
            }
        
        # Extract scores from evaluations
        scores = []
        for response in responses:
            eval_data = response.get('evaluation', {})
            score = eval_data.get('score', 0)
            scores.append(score)
        
        current_avg = sum(scores) / len(scores)
        
        # Calculate trend (last 3 vs previous scores)
        trend = 'neutral'
        if len(scores) >= 3:
            recent_avg = sum(scores[-3:]) / 3
            earlier_avg = sum(scores[:-3]) / len(scores[:-3]) if len(scores) > 3 else current_avg
            
            if recent_avg > earlier_avg + 0.5:
                trend = 'improving'
            elif recent_avg < earlier_avg - 0.5:
                trend = 'declining'
        
        # Determine performance level
        if current_avg >= 8.0:
            performance_level = 'excellent'
        elif current_avg >= 6.5:
            performance_level = 'good'
        elif current_avg >= 5.0:
            performance_level = 'average'
        else:
            performance_level = 'needs_improvement'
        
        return {
            'current_score': round(current_avg, 1),
            'trend': trend,
            'performance_level': performance_level,
            'question_count': len(responses),
            'score_history': scores[-5:]  # Last 5 scores
        }
        
    except Exception as e:
        logger.error(f"Error calculating real-time score: {str(e)}")
        return {
            'current_score': 0.0,
            'trend': 'neutral',
            'performance_level': 'unknown',
            'question_count': len(responses) if responses else 0
        }

def generate_adaptive_feedback(evaluation: Dict, session_context: Dict) -> Dict:
    """Generate adaptive feedback based on performance patterns"""
    try:
        score = evaluation.get('score', 0)
        role_type = session_context.get('roleType', 'software_engineer')
        interview_type = session_context.get('interviewType', 'mixed')
        
        # Role-specific feedback adjustments
        role_feedback_focus = {
            'software_engineer': {
                'technical_weight': 0.7,
                'communication_weight': 0.3,
                'key_areas': ['problem-solving', 'code quality', 'system design']
            },
            'data_scientist': {
                'technical_weight': 0.6,
                'communication_weight': 0.4,
                'key_areas': ['statistical thinking', 'data interpretation', 'model validation']
            },
            'product_manager': {
                'technical_weight': 0.3,
                'communication_weight': 0.7,
                'key_areas': ['strategic thinking', 'stakeholder management', 'prioritization']
            },
            'devops_engineer': {
                'technical_weight': 0.8,
                'communication_weight': 0.2,
                'key_areas': ['automation', 'scalability', 'monitoring']
            },
            'ui_ux_designer': {
                'technical_weight': 0.4,
                'communication_weight': 0.6,
                'key_areas': ['user empathy', 'design thinking', 'usability']
            },
            'marketing_sales': {
                'technical_weight': 0.2,
                'communication_weight': 0.8,
                'key_areas': ['persuasion', 'market understanding', 'relationship building']
            }
        }
        
        role_config = role_feedback_focus.get(role_type, role_feedback_focus['software_engineer'])
        
        # Generate adaptive suggestions based on score and role
        adaptive_suggestions = []
        
        if score < 5.0:
            adaptive_suggestions.extend([
                f"Focus on {role_config['key_areas'][0]} fundamentals",
                "Practice explaining your thought process step by step",
                "Prepare specific examples from your experience"
            ])
        elif score < 7.0:
            adaptive_suggestions.extend([
                f"Strengthen your {role_config['key_areas'][1]} skills",
                "Provide more detailed explanations",
                "Connect your answers to business impact"
            ])
        else:
            adaptive_suggestions.extend([
                f"Excellent grasp of {role_config['key_areas'][2]}",
                "Continue demonstrating leadership qualities",
                "Share insights about industry trends"
            ])
        
        # Add interview type specific feedback
        if interview_type == 'technical':
            adaptive_suggestions.append("Focus on technical depth and accuracy")
        elif interview_type == 'behavioral':
            adaptive_suggestions.append("Use the STAR method for structured responses")
        else:
            adaptive_suggestions.append("Balance technical knowledge with soft skills")
        
        enhanced_evaluation = evaluation.copy()
        enhanced_evaluation['adaptive_suggestions'] = adaptive_suggestions
        enhanced_evaluation['role_focus'] = role_config['key_areas']
        enhanced_evaluation['feedback_type'] = 'adaptive'
        
        return enhanced_evaluation
        
    except Exception as e:
        logger.error(f"Error generating adaptive feedback: {str(e)}")
        return evaluation