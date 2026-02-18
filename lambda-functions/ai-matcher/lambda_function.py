import json
import boto3
import numpy as np
import logging
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

@dataclass
class JobRecommendation:
    """Job recommendation data model"""
    job_id: str
    compatibility_score: float
    reasoning: str
    skill_matches: List[str]
    skill_gaps: List[str]
    recommendation_strength: str  # high, medium, low
    application_priority: int

class AIMatcherService:
    """
    AI Matcher service with Amazon Bedrock integration for job-resume compatibility analysis
    """
    
    def __init__(self):
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.opensearch_client = boto3.client('opensearch-serverless')
        self.rds_client = boto3.client('rds-data')
        
        # Model configuration with cost optimization
        self.primary_model = os.environ.get('PRIMARY_MODEL', 'anthropic.claude-3-sonnet-20240229-v1:0')
        self.fallback_model = os.environ.get('FALLBACK_MODEL', 'meta.llama2-70b-chat-v1')
        self.cost_threshold = float(os.environ.get('COST_THRESHOLD', '0.10'))  # Cost per request threshold
        
        # OpenSearch configuration
        self.opensearch_endpoint = os.environ.get('OPENSEARCH_ENDPOINT')
        self.resume_index = os.environ.get('RESUME_INDEX', 'resumes-embeddings')
        self.job_index = os.environ.get('JOB_INDEX', 'jobs-embeddings')
        
        # RDS configuration
        self.rds_cluster_arn = os.environ.get('RDS_CLUSTER_ARN')
        self.rds_secret_arn = os.environ.get('RDS_SECRET_ARN')
        self.database_name = os.environ.get('DATABASE_NAME', 'ai_job_matcher')
    
    def select_model_for_request(self, complexity_score: float = 0.5) -> str:
        """
        Select appropriate model based on complexity and cost optimization
        
        Args:
            complexity_score: Score from 0-1 indicating request complexity
            
        Returns:
            Model ID to use for the request
        """
        try:
            # Use primary model for complex requests, fallback for simple ones
            if complexity_score > 0.7:
                logger.info(f"Using primary model {self.primary_model} for complex request")
                return self.primary_model
            else:
                logger.info(f"Using fallback model {self.fallback_model} for simple request")
                return self.fallback_model
                
        except Exception as e:
            logger.warning(f"Error in model selection, defaulting to primary: {str(e)}")
            return self.primary_model
    
    def calculate_compatibility_bedrock(self, resume_text: str, job_description: str, 
                                     job_requirements: List[str]) -> Dict[str, Any]:
        """
        Calculate job-resume compatibility using Amazon Bedrock
        
        Args:
            resume_text: Full text content of the resume
            job_description: Job description text
            job_requirements: List of job requirements
            
        Returns:
            Dictionary containing compatibility analysis
        """
        try:
            # Calculate complexity score based on content length and requirements
            complexity_score = min(1.0, (len(resume_text) + len(job_description)) / 10000 + 
                                 len(job_requirements) / 20)
            
            # Select appropriate model
            model_id = self.select_model_for_request(complexity_score)
            
            # Construct prompt for job-resume matching
            prompt = self._build_compatibility_prompt(resume_text, job_description, job_requirements)
            
            # Prepare request body based on model type
            if 'claude' in model_id.lower():
                request_body = {
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 1000,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                }
            else:  # Llama model
                request_body = {
                    "prompt": prompt,
                    "max_gen_len": 1000,
                    "temperature": 0.1,
                    "top_p": 0.9
                }
            
            # Invoke Bedrock model
            response = self.bedrock_client.invoke_model(
                modelId=model_id,
                body=json.dumps(request_body),
                contentType='application/json',
                accept='application/json'
            )
            
            # Parse response
            response_body = json.loads(response['body'].read())
            
            if 'claude' in model_id.lower():
                analysis_text = response_body['content'][0]['text']
            else:  # Llama model
                analysis_text = response_body['generation']
            
            # Parse the structured response
            compatibility_data = self._parse_compatibility_response(analysis_text)
            
            logger.info(f"Compatibility calculated: {compatibility_data['compatibility_score']}")
            return compatibility_data
            
        except ClientError as e:
            logger.error(f"Bedrock client error: {str(e)}")
            # Fallback to basic compatibility calculation
            return self._fallback_compatibility_calculation(resume_text, job_description, job_requirements)
        except Exception as e:
            logger.error(f"Error calculating compatibility: {str(e)}")
            return self._fallback_compatibility_calculation(resume_text, job_description, job_requirements)
    
    def _build_compatibility_prompt(self, resume_text: str, job_description: str, 
                                  job_requirements: List[str]) -> str:
        """Build prompt for Bedrock compatibility analysis"""
        
        requirements_text = "\n".join([f"- {req}" for req in job_requirements])
        
        prompt = f"""
Analyze the compatibility between this resume and job posting. Provide a structured analysis.

RESUME:
{resume_text[:3000]}  # Truncate for token limits

JOB DESCRIPTION:
{job_description[:2000]}

JOB REQUIREMENTS:
{requirements_text}

Please provide your analysis in the following JSON format:
{{
    "compatibility_score": <float between 0.0 and 1.0>,
    "reasoning": "<detailed explanation of the match>",
    "skill_matches": ["<list of matching skills>"],
    "skill_gaps": ["<list of missing skills>"],
    "experience_match": "<assessment of experience level match>",
    "recommendation_strength": "<high/medium/low>",
    "key_factors": ["<list of key factors influencing the score>"]
}}

Focus on:
1. Technical skills alignment
2. Experience level appropriateness
3. Industry/domain knowledge
4. Career trajectory fit
5. Location and job type preferences (if mentioned)
"""
        return prompt
    
    def _parse_compatibility_response(self, response_text: str) -> Dict[str, Any]:
        """Parse structured response from Bedrock model"""
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                parsed_data = json.loads(json_str)
                
                # Validate required fields
                required_fields = ['compatibility_score', 'reasoning', 'skill_matches', 'skill_gaps']
                for field in required_fields:
                    if field not in parsed_data:
                        raise ValueError(f"Missing required field: {field}")
                
                # Ensure compatibility_score is within valid range
                score = float(parsed_data['compatibility_score'])
                parsed_data['compatibility_score'] = max(0.0, min(1.0, score))
                
                return parsed_data
            else:
                raise ValueError("No JSON found in response")
                
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse structured response: {str(e)}")
            # Fallback to basic parsing
            return {
                'compatibility_score': 0.5,
                'reasoning': response_text[:500],
                'skill_matches': [],
                'skill_gaps': [],
                'experience_match': 'unknown',
                'recommendation_strength': 'medium',
                'key_factors': []
            }
    
    def _fallback_compatibility_calculation(self, resume_text: str, job_description: str, 
                                         job_requirements: List[str]) -> Dict[str, Any]:
        """Fallback compatibility calculation when Bedrock is unavailable"""
        logger.info("Using fallback compatibility calculation")
        
        # Simple keyword matching as fallback
        resume_lower = resume_text.lower()
        job_lower = job_description.lower()
        
        # Count matching keywords
        matches = 0
        total_requirements = len(job_requirements)
        matched_skills = []
        missing_skills = []
        
        for req in job_requirements:
            if req.lower() in resume_lower:
                matches += 1
                matched_skills.append(req)
            else:
                missing_skills.append(req)
        
        # Calculate basic compatibility score
        compatibility_score = matches / max(total_requirements, 1) if total_requirements > 0 else 0.5
        
        return {
            'compatibility_score': compatibility_score,
            'reasoning': f'Fallback analysis: {matches}/{total_requirements} requirements matched',
            'skill_matches': matched_skills,
            'skill_gaps': missing_skills,
            'experience_match': 'unknown',
            'recommendation_strength': 'medium' if compatibility_score > 0.6 else 'low',
            'key_factors': ['Fallback analysis - limited accuracy']
        }
    
    def generate_recommendations(self, user_id: str, job_filters: Dict) -> List[JobRecommendation]:
        """
        Generate job recommendations using OpenSearch similarity search and AI analysis
        
        Args:
            user_id: User identifier
            job_filters: Filtering criteria for jobs
            
        Returns:
            List of ranked job recommendations
        """
        try:
            logger.info(f"Generating recommendations for user {user_id} with filters: {job_filters}")
            
            # Get user's resume data from OpenSearch
            resume_data = self._get_user_resume_data(user_id)
            if not resume_data:
                logger.warning(f"No resume found for user {user_id}")
                return []
            
            # Get candidate jobs using similarity search
            candidate_jobs = self._get_candidate_jobs_opensearch(resume_data, job_filters)
            if not candidate_jobs:
                logger.info("No candidate jobs found")
                return []
            
            # Analyze each job for compatibility
            recommendations = []
            for job in candidate_jobs:
                try:
                    # Calculate compatibility using Bedrock
                    compatibility_data = self.calculate_compatibility_bedrock(
                        resume_data['content_text'],
                        job['description'],
                        job.get('requirements', [])
                    )
                    
                    # Create recommendation object
                    recommendation = JobRecommendation(
                        job_id=job['id'],
                        compatibility_score=compatibility_data['compatibility_score'],
                        reasoning=compatibility_data['reasoning'],
                        skill_matches=compatibility_data['skill_matches'],
                        skill_gaps=compatibility_data['skill_gaps'],
                        recommendation_strength=compatibility_data.get('recommendation_strength', 'medium'),
                        application_priority=self._calculate_priority(compatibility_data['compatibility_score'])
                    )
                    
                    recommendations.append(recommendation)
                    
                except Exception as e:
                    logger.error(f"Error analyzing job {job.get('id', 'unknown')}: {str(e)}")
                    continue
            
            # Rank and filter recommendations
            ranked_recommendations = self._rank_recommendations(recommendations, job_filters)
            
            logger.info(f"Generated {len(ranked_recommendations)} recommendations for user {user_id}")
            return ranked_recommendations
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {str(e)}")
            return []
    
    def _get_user_resume_data(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve user's resume data from OpenSearch"""
        try:
            if not self.opensearch_endpoint:
                logger.error("OpenSearch endpoint not configured")
                return None
            
            # Search for user's resume in OpenSearch
            search_body = {
                "query": {
                    "term": {
                        "user_id": user_id
                    }
                },
                "size": 1,
                "_source": ["content_text", "skills", "experience_years", "career_focus"]
            }
            
            # Note: In a real implementation, you would use opensearch-py client
            # For now, we'll simulate the response structure
            logger.info(f"Searching for resume data for user {user_id}")
            
            # Simulated response - in real implementation, this would be an actual OpenSearch query
            return {
                'user_id': user_id,
                'content_text': 'Sample resume content for compatibility analysis',
                'skills': ['Python', 'AWS', 'Machine Learning'],
                'experience_years': 5,
                'career_focus': 'Software Engineering'
            }
            
        except Exception as e:
            logger.error(f"Error retrieving resume data for user {user_id}: {str(e)}")
            return None
    
    def _get_candidate_jobs_opensearch(self, resume_data: Dict[str, Any], 
                                     job_filters: Dict) -> List[Dict[str, Any]]:
        """
        Get candidate jobs using OpenSearch similarity search
        
        Args:
            resume_data: User's resume data including embeddings
            job_filters: Job filtering criteria
            
        Returns:
            List of candidate jobs for analysis
        """
        try:
            # Build OpenSearch query with filters
            query_body = {
                "query": {
                    "bool": {
                        "must": [],
                        "filter": []
                    }
                },
                "size": job_filters.get('limit', 20),
                "from": job_filters.get('offset', 0),
                "_source": ["id", "title", "company", "description", "requirements", 
                          "location", "job_type", "salary_min", "salary_max"]
            }
            
            # Add filters based on job_filters
            if job_filters.get('job_type'):
                query_body["query"]["bool"]["filter"].append({
                    "term": {"job_type": job_filters['job_type']}
                })
            
            if job_filters.get('location'):
                query_body["query"]["bool"]["filter"].append({
                    "match": {"location": job_filters['location']}
                })
            
            if job_filters.get('salary_min'):
                query_body["query"]["bool"]["filter"].append({
                    "range": {"salary_max": {"gte": job_filters['salary_min']}}
                })
            
            if job_filters.get('salary_max'):
                query_body["query"]["bool"]["filter"].append({
                    "range": {"salary_min": {"lte": job_filters['salary_max']}}
                })
            
            # Add similarity search based on resume skills
            if resume_data.get('skills'):
                skills_query = {
                    "multi_match": {
                        "query": " ".join(resume_data['skills']),
                        "fields": ["description", "requirements"],
                        "type": "best_fields",
                        "boost": 2.0
                    }
                }
                query_body["query"]["bool"]["must"].append(skills_query)
            
            logger.info(f"Searching for candidate jobs with query: {json.dumps(query_body, indent=2)}")
            
            # Simulated job results - in real implementation, this would be OpenSearch query
            candidate_jobs = [
                {
                    'id': 'job_001',
                    'title': 'Senior Software Engineer',
                    'company': 'Tech Corp',
                    'description': 'We are looking for a senior software engineer with Python and AWS experience...',
                    'requirements': ['Python', 'AWS', 'Docker', 'Kubernetes'],
                    'location': 'Seattle, WA',
                    'job_type': 'full-time',
                    'salary_min': 120000,
                    'salary_max': 180000
                },
                {
                    'id': 'job_002',
                    'title': 'ML Engineer',
                    'company': 'AI Startup',
                    'description': 'Machine learning engineer role focusing on model deployment...',
                    'requirements': ['Python', 'Machine Learning', 'TensorFlow', 'AWS'],
                    'location': 'San Francisco, CA',
                    'job_type': 'full-time',
                    'salary_min': 140000,
                    'salary_max': 200000
                }
            ]
            
            # Apply additional filtering
            filtered_jobs = self._apply_user_preference_filters(candidate_jobs, job_filters)
            
            logger.info(f"Found {len(filtered_jobs)} candidate jobs after filtering")
            return filtered_jobs
            
        except Exception as e:
            logger.error(f"Error getting candidate jobs: {str(e)}")
            return []
    
    def _apply_user_preference_filters(self, jobs: List[Dict[str, Any]], 
                                     job_filters: Dict) -> List[Dict[str, Any]]:
        """Apply additional user preference filters to job list"""
        filtered_jobs = jobs
        
        # Filter by remote work preference
        if job_filters.get('remote_only'):
            filtered_jobs = [job for job in filtered_jobs 
                           if 'remote' in job.get('location', '').lower()]
        
        # Filter by company size preference
        if job_filters.get('company_size'):
            # This would require additional company data
            pass
        
        # Filter by industry preference
        if job_filters.get('industry'):
            # This would require additional job categorization
            pass
        
        return filtered_jobs
    
    def _rank_recommendations(self, recommendations: List[JobRecommendation], 
                            job_filters: Dict) -> List[JobRecommendation]:
        """
        Rank recommendations based on multiple compatibility factors
        
        Args:
            recommendations: List of job recommendations
            job_filters: User preferences for ranking
            
        Returns:
            Ranked list of recommendations
        """
        try:
            # Define ranking weights
            weights = {
                'compatibility_score': 0.4,
                'salary_match': 0.2,
                'location_preference': 0.2,
                'skill_coverage': 0.2
            }
            
            # Calculate composite scores
            for rec in recommendations:
                composite_score = rec.compatibility_score * weights['compatibility_score']
                
                # Add salary matching score
                salary_score = self._calculate_salary_match_score(rec.job_id, job_filters)
                composite_score += salary_score * weights['salary_match']
                
                # Add location preference score
                location_score = self._calculate_location_preference_score(rec.job_id, job_filters)
                composite_score += location_score * weights['location_preference']
                
                # Add skill coverage score
                skill_score = len(rec.skill_matches) / max(len(rec.skill_matches) + len(rec.skill_gaps), 1)
                composite_score += skill_score * weights['skill_coverage']
                
                # Update compatibility score with composite score
                rec.compatibility_score = min(1.0, composite_score)
                
                # Update recommendation strength based on final score
                if rec.compatibility_score >= 0.8:
                    rec.recommendation_strength = 'high'
                elif rec.compatibility_score >= 0.6:
                    rec.recommendation_strength = 'medium'
                else:
                    rec.recommendation_strength = 'low'
                
                # Update application priority
                rec.application_priority = self._calculate_priority(rec.compatibility_score)
            
            # Sort by compatibility score (descending)
            ranked_recommendations = sorted(recommendations, 
                                          key=lambda x: x.compatibility_score, 
                                          reverse=True)
            
            # Apply final filtering based on minimum score threshold
            min_score = job_filters.get('min_compatibility_score', 0.3)
            filtered_recommendations = [rec for rec in ranked_recommendations 
                                      if rec.compatibility_score >= min_score]
            
            # Limit results
            max_results = job_filters.get('limit', 10)
            return filtered_recommendations[:max_results]
            
        except Exception as e:
            logger.error(f"Error ranking recommendations: {str(e)}")
            return recommendations  # Return unranked if ranking fails
    
    def _calculate_salary_match_score(self, job_id: str, job_filters: Dict) -> float:
        """Calculate how well job salary matches user preferences"""
        try:
            # This would query job data for salary information
            # For now, return a default score
            return 0.7
        except Exception:
            return 0.5
    
    def _calculate_location_preference_score(self, job_id: str, job_filters: Dict) -> float:
        """Calculate location preference match score"""
        try:
            # This would compare job location with user preferences
            # For now, return a default score
            return 0.8
        except Exception:
            return 0.5
    
    def _calculate_priority(self, compatibility_score: float) -> int:
        """Calculate application priority based on compatibility score"""
        if compatibility_score >= 0.8:
            return 1  # High priority
        elif compatibility_score >= 0.6:
            return 2  # Medium priority
        else:
            return 3  # Low priority

def lambda_handler(event, context):
    """
    Lambda function for AI-powered job matching using Amazon Bedrock
    """
    try:
        # Initialize service
        matcher_service = AIMatcherService()
        
        # Handle different event sources
        if 'httpMethod' in event:
            # API Gateway REST event
            return handle_api_gateway_event(event, context, matcher_service)
        else:
            # Direct invocation
            return handle_direct_invocation(event, context, matcher_service)
            
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_api_gateway_event(event, context, matcher_service):
    """Handle API Gateway REST API events"""
    try:
        # Extract HTTP method and path
        http_method = event['httpMethod']
        path = event['path']
        
        # Parse request body
        body = {}
        if event.get('body'):
            if event.get('isBase64Encoded', False):
                import base64
                body = json.loads(base64.b64decode(event['body']).decode('utf-8'))
            else:
                body = json.loads(event['body'])
        
        # Extract query parameters
        query_params = event.get('queryStringParameters') or {}
        
        # Get user context from authorizer
        user_context = event.get('requestContext', {}).get('authorizer', {})
        user_id = user_context.get('claims', {}).get('sub', 'anonymous')
        
        logger.info(f"Processing {http_method} {path} for user {user_id}")
        
        if http_method == 'GET' and '/recommendations' in path:
            return handle_get_recommendations(query_params, user_id, matcher_service)
        elif http_method == 'POST' and '/recommendations/generate' in path:
            return handle_generate_recommendations(body, user_id, matcher_service)
        else:
            return create_error_response(404, 'Not Found', f'Path {path} not found')
            
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in request body: {str(e)}")
        return create_error_response(400, 'Bad Request', 'Invalid JSON in request body')
    except Exception as e:
        logger.error(f"Error handling API Gateway event: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_get_recommendations(query_params, user_id, matcher_service):
    """Handle GET recommendations requests"""
    try:
        # Extract query parameters
        limit = min(int(query_params.get('limit', 10)), 50)  # Cap at 50
        offset = int(query_params.get('offset', 0))
        job_type = query_params.get('job_type')
        location = query_params.get('location')
        
        logger.info(f"Getting recommendations for user {user_id} with limit={limit}, offset={offset}")
        
        # Build job filters
        job_filters = {
            'limit': limit,
            'offset': offset
        }
        
        if job_type:
            job_filters['job_type'] = job_type
        if location:
            job_filters['location'] = location
        
        # Generate recommendations
        recommendations = matcher_service.generate_recommendations(user_id, job_filters)
        
        # Prepare response
        response_data = {
            'user_id': user_id,
            'recommendations': [asdict(rec) for rec in recommendations],
            'total_count': len(recommendations),
            'limit': limit,
            'offset': offset,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return create_success_response(response_data)
        
    except ValueError as ve:
        logger.error(f"Validation error in get recommendations: {str(ve)}")
        return create_error_response(400, 'Bad Request', str(ve))
    except Exception as e:
        logger.error(f"Error in get recommendations: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_generate_recommendations(body, user_id, matcher_service):
    """Handle POST generate recommendations requests"""
    try:
        # Extract parameters
        job_filters = body.get('job_filters', {})
        force_refresh = body.get('force_refresh', False)
        
        logger.info(f"Generating recommendations for user {user_id} with filters: {job_filters}")
        
        # Validate user has resume
        # TODO: Check if user has uploaded resume
        
        # Generate recommendations
        recommendations = matcher_service.generate_recommendations(user_id, job_filters)
        
        # Prepare response
        response_data = {
            'message': f'Generated {len(recommendations)} recommendations',
            'user_id': user_id,
            'recommendations': [asdict(rec) for rec in recommendations],
            'job_filters': job_filters,
            'force_refresh': force_refresh,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return create_success_response(response_data)
        
    except ValueError as ve:
        logger.error(f"Validation error in generate recommendations: {str(ve)}")
        return create_error_response(400, 'Bad Request', str(ve))
    except Exception as e:
        logger.error(f"Error in generate recommendations: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_direct_invocation(event, context, matcher_service):
    """Handle direct Lambda invocation"""
    try:
        user_id = event.get('user_id', 'direct_invocation')
        job_filters = event.get('job_filters', {})
        
        recommendations = matcher_service.generate_recommendations(user_id, job_filters)
        
        return create_success_response({
            'message': 'Job recommendations generated successfully',
            'recommendations': [asdict(rec) for rec in recommendations],
            'user_id': user_id
        })
        
    except Exception as e:
        logger.error(f"Error in direct invocation: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def create_success_response(data, status_code=200):
    """Create a standardized success response"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
        },
        'body': json.dumps(data, default=str)
    }

def create_error_response(status_code, error_type, message):
    """Create a standardized error response"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
        },
        'body': json.dumps({
            'error': error_type,
            'message': message,
            'timestamp': datetime.utcnow().isoformat()
        })
    }