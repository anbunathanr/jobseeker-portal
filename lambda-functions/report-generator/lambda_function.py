import json
import boto3
import logging
import os
from typing import Dict, Any, List
from datetime import datetime
from dataclasses import dataclass, asdict

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

@dataclass
class ReportData:
    """Report data model"""
    report_id: str
    user_id: str
    report_type: str
    data: Dict
    generated_at: str
    export_format: str

class ReportGeneratorService:
    """
    Report generator service with S3 export capabilities
    """
    
    def __init__(self):
        self.dynamodb = boto3.resource('dynamodb')
        self.rds_client = boto3.client('rds-data')
        self.s3_client = boto3.client('s3')
        self.bedrock_client = boto3.client('bedrock-runtime')
        
        # Environment variables
        self.reports_bucket = os.environ.get('REPORTS_BUCKET', 'ai-job-matcher-reports')
        self.user_sessions_table = self.dynamodb.Table(os.environ.get('USER_SESSIONS_TABLE', 'user-sessions'))
        self.interview_sessions_table = self.dynamodb.Table(os.environ.get('INTERVIEW_SESSIONS_TABLE', 'interview-sessions'))

def lambda_handler(event, context):
    """
    Lambda function for generating reports and exports
    """
    try:
        # Initialize service
        report_service = ReportGeneratorService()
        
        # Handle different event sources
        if 'httpMethod' in event:
            # API Gateway REST event
            return handle_api_gateway_event(event, context, report_service)
        else:
            # Direct invocation
            return handle_direct_invocation(event, context, report_service)
            
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_api_gateway_event(event, context, report_service):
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
        
        if http_method == 'POST' and '/reports/generate' in path:
            return handle_generate_report(body, user_id, report_service)
        elif http_method == 'POST' and '/reports/export' in path:
            return handle_export_report(body, user_id, report_service)
        else:
            return create_error_response(404, 'Not Found', f'Path {path} not found')
            
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in request body: {str(e)}")
        return create_error_response(400, 'Bad Request', 'Invalid JSON in request body')
    except Exception as e:
        logger.error(f"Error handling API Gateway event: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_generate_report(body, user_id, report_service):
    """Handle report generation requests"""
    try:
        # Extract parameters
        report_type = body.get('report_type', 'job_match')
        include_details = body.get('include_details', True)
        date_range = body.get('date_range', {})
        
        logger.info(f"Generating {report_type} report for user {user_id}")
        
        # Validate report type
        valid_types = ['job_match', 'interview_performance', 'comprehensive']
        if report_type not in valid_types:
            return create_error_response(400, 'Bad Request', f'Invalid report_type. Must be one of: {valid_types}')
        
        # Generate report based on type
        if report_type == 'job_match':
            report_data = generate_job_match_report(user_id, report_service, include_details, date_range)
        elif report_type == 'interview_performance':
            report_data = generate_interview_report(user_id, report_service, include_details, date_range)
        elif report_type == 'comprehensive':
            report_data = generate_comprehensive_report(user_id, report_service, include_details, date_range)
        
        # Create report record
        report_id = f"{user_id}_{report_type}_{int(datetime.utcnow().timestamp())}"
        
        report_record = ReportData(
            report_id=report_id,
            user_id=user_id,
            report_type=report_type,
            data=report_data,
            generated_at=datetime.utcnow().isoformat(),
            export_format='json'
        )
        
        # Prepare response
        response_data = {
            'message': f'{report_type} report generated successfully',
            'report_id': report_id,
            'report_type': report_type,
            'user_id': user_id,
            'data': report_data,
            'generated_at': report_record.generated_at
        }
        
        return create_success_response(response_data)
        
    except ValueError as ve:
        logger.error(f"Validation error in generate report: {str(ve)}")
        return create_error_response(400, 'Bad Request', str(ve))
    except Exception as e:
        logger.error(f"Error in generate report: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_export_report(body, user_id, report_service):
    """Handle report export requests"""
    try:
        # Extract parameters
        report_type = body.get('report_type', 'job_match')
        export_format = body.get('export_format', 'json')
        include_details = body.get('include_details', True)
        
        logger.info(f"Exporting {report_type} report for user {user_id} in {export_format} format")
        
        # Validate export format
        valid_formats = ['json', 'pdf']
        if export_format not in valid_formats:
            return create_error_response(400, 'Bad Request', f'Invalid export_format. Must be one of: {valid_formats}')
        
        # Generate report data
        if report_type == 'job_match':
            report_data = generate_job_match_report(user_id, report_service, include_details, {})
        elif report_type == 'interview_performance':
            report_data = generate_interview_report(user_id, report_service, include_details, {})
        elif report_type == 'comprehensive':
            report_data = generate_comprehensive_report(user_id, report_service, include_details, {})
        else:
            return create_error_response(400, 'Bad Request', f'Invalid report_type: {report_type}')
        
        # Export report to S3
        export_url = export_report_to_s3(
            report_data, export_format, user_id, report_type, report_service.s3_client, report_service.reports_bucket
        )
        
        # Prepare response
        response_data = {
            'message': f'Report exported successfully in {export_format} format',
            'export_url': export_url,
            'report_type': report_type,
            'export_format': export_format,
            'user_id': user_id,
            'expires_in': 3600,  # 1 hour
            'generated_at': datetime.utcnow().isoformat()
        }
        
        return create_success_response(response_data)
        
    except ValueError as ve:
        logger.error(f"Validation error in export report: {str(ve)}")
        return create_error_response(400, 'Bad Request', str(ve))
    except Exception as e:
        logger.error(f"Error in export report: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_direct_invocation(event, context, report_service):
    """Handle direct Lambda invocation"""
    try:
        user_id = event.get('user_id', 'direct_invocation')
        report_type = event.get('report_type', 'job_match')
        export_format = event.get('export_format', 'json')
        
        # Generate report
        if report_type == 'job_match':
            report_data = generate_job_match_report(user_id, report_service, True, {})
        elif report_type == 'interview_performance':
            report_data = generate_interview_report(user_id, report_service, True, {})
        else:
            report_data = generate_comprehensive_report(user_id, report_service, True, {})
        
        return create_success_response({
            'message': 'Report generated successfully',
            'report_type': report_type,
            'data': report_data,
            'user_id': user_id
        })
        
    except Exception as e:
        logger.error(f"Error in direct invocation: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def generate_job_match_report(user_id: str, report_service, include_details: bool, date_range: Dict) -> Dict:
    """Generate job match report with compatibility scores and recommendations"""
    try:
        # Query RDS for job matches and recommendations
        job_matches = query_job_matches_from_rds(user_id, report_service.rds_client, date_range)
        user_profile = get_user_profile_from_rds(user_id, report_service.rds_client)
        
        # Calculate summary statistics
        total_jobs = len(job_matches)
        high_matches = [j for j in job_matches if j.get('compatibility_score', 0) >= 8.0]
        medium_matches = [j for j in job_matches if 6.0 <= j.get('compatibility_score', 0) < 8.0]
        low_matches = [j for j in job_matches if j.get('compatibility_score', 0) < 6.0]
        
        avg_score = sum(j.get('compatibility_score', 0) for j in job_matches) / max(total_jobs, 1)
        
        # Sort by compatibility score for top matches
        top_matches = sorted(job_matches, key=lambda x: x.get('compatibility_score', 0), reverse=True)[:10]
        
        # Generate actionable recommendations using Bedrock
        recommendations = generate_actionable_recommendations_bedrock(
            user_profile, job_matches, report_service.bedrock_client
        )
        
        report_data = {
            'user_id': user_id,
            'report_type': 'job_match',
            'summary': {
                'total_jobs_analyzed': total_jobs,
                'high_compatibility_matches': len(high_matches),
                'medium_compatibility_matches': len(medium_matches),
                'low_compatibility_matches': len(low_matches),
                'average_compatibility_score': round(avg_score, 2)
            },
            'top_matches': [
                {
                    'job_id': match.get('job_id'),
                    'title': match.get('title'),
                    'company': match.get('company'),
                    'location': match.get('location'),
                    'compatibility_score': match.get('compatibility_score'),
                    'reasoning': match.get('reasoning'),
                    'skill_matches': match.get('skill_matches', []),
                    'skill_gaps': match.get('skill_gaps', []),
                    'application_priority': idx + 1,
                    'salary_range': match.get('salary_range'),
                    'remote_option': match.get('remote_option', False)
                }
                for idx, match in enumerate(top_matches)
            ],
            'recommendations': recommendations,
            'generated_at': datetime.utcnow().isoformat()
        }
        
        if include_details:
            report_data['detailed_analysis'] = {
                'skill_distribution': user_profile.get('skill_distribution', {}),
                'experience_level': user_profile.get('experience_level'),
                'preferred_locations': user_profile.get('preferred_locations', []),
                'salary_expectations': user_profile.get('salary_expectations'),
                'career_focus': user_profile.get('career_focus'),
                'application_history': get_application_history(user_id, report_service.rds_client),
                'market_trends': analyze_market_trends(job_matches)
            }
        
        return report_data
        
    except Exception as e:
        logger.error(f"Error generating job match report: {str(e)}")
        raise

def generate_interview_report(user_id: str, report_service, include_details: bool, date_range: Dict) -> Dict:
    """Generate interview performance report with scores and feedback"""
    try:
        # Query DynamoDB for interview sessions with date filtering
        sessions = query_interview_sessions_from_dynamodb(user_id, report_service.interview_sessions_table, date_range)
        
        # Calculate comprehensive statistics
        total_sessions = len(sessions)
        completed_sessions = [s for s in sessions if s.get('status') == 'completed']
        
        if completed_sessions:
            scores = [float(s.get('overallScore', 0)) for s in completed_sessions]
            avg_score = sum(scores) / len(scores)
            max_score = max(scores)
            min_score = min(scores)
            
            # Calculate improvement trend
            if len(scores) >= 2:
                recent_scores = scores[-3:]  # Last 3 sessions
                earlier_scores = scores[:-3] if len(scores) > 3 else scores[:1]
                recent_avg = sum(recent_scores) / len(recent_scores)
                earlier_avg = sum(earlier_scores) / len(earlier_scores)
                
                if recent_avg > earlier_avg + 0.5:
                    trend = "Strong Improvement"
                elif recent_avg > earlier_avg:
                    trend = "Improving"
                elif recent_avg < earlier_avg - 0.5:
                    trend = "Declining"
                else:
                    trend = "Stable"
            else:
                trend = "Insufficient Data"
        else:
            avg_score = max_score = min_score = 0.0
            trend = "No Completed Sessions"
        
        # Analyze performance by interview type and role
        performance_by_type = analyze_performance_by_type(completed_sessions)
        performance_by_role = analyze_performance_by_role(completed_sessions)
        
        # Extract strengths and improvement areas from feedback
        strengths, improvement_areas = extract_feedback_insights(completed_sessions)
        
        # Generate personalized recommendations using Bedrock
        recommendations = generate_interview_recommendations_bedrock(
            completed_sessions, report_service.bedrock_client
        )
        
        report_data = {
            'user_id': user_id,
            'report_type': 'interview_performance',
            'summary': {
                'total_sessions': total_sessions,
                'completed_sessions': len(completed_sessions),
                'average_score': round(avg_score, 1),
                'highest_score': round(max_score, 1),
                'lowest_score': round(min_score, 1),
                'improvement_trend': trend,
                'sessions_this_month': count_recent_sessions(sessions, 30),
                'sessions_this_week': count_recent_sessions(sessions, 7)
            },
            'performance_by_type': performance_by_type,
            'performance_by_role': performance_by_role,
            'strengths': strengths,
            'improvement_areas': improvement_areas,
            'recommendations': recommendations,
            'generated_at': datetime.utcnow().isoformat()
        }
        
        if include_details and sessions:
            report_data['session_details'] = [
                {
                    'session_id': session.get('sessionId'),
                    'interview_type': session.get('interviewType'),
                    'role_type': session.get('roleType'),
                    'score': session.get('overallScore', 0),
                    'date': session.get('sessionTimestamp'),
                    'status': session.get('status'),
                    'duration_minutes': session.get('durationMinutes'),
                    'questions_answered': len(session.get('responses', [])),
                    'key_feedback': session.get('feedback', {}).get('summary', '')
                }
                for session in sessions[:20]  # Limit to last 20 sessions
            ]
            
            # Add detailed analytics
            report_data['detailed_analytics'] = {
                'score_progression': [
                    {
                        'session_date': s.get('sessionTimestamp'),
                        'score': s.get('overallScore', 0),
                        'interview_type': s.get('interviewType')
                    }
                    for s in completed_sessions[-10:]  # Last 10 completed sessions
                ],
                'question_performance': analyze_question_performance(completed_sessions),
                'time_management': analyze_time_management(completed_sessions)
            }
        
        return report_data
        
    except Exception as e:
        logger.error(f"Error generating interview report: {str(e)}")
        raise

def generate_comprehensive_report(user_id: str, report_service, include_details: bool, date_range: Dict) -> Dict:
    """Generate comprehensive report combining job matches and interview performance"""
    try:
        # Generate both reports
        job_report = generate_job_match_report(user_id, report_service, include_details, date_range)
        interview_report = generate_interview_report(user_id, report_service, include_details, date_range)
        
        # Get historical data for trend analysis
        historical_data = get_historical_performance_data(user_id, report_service)
        
        # Generate enhanced insights using Bedrock
        overall_insights = generate_comprehensive_insights_bedrock(
            job_report, interview_report, historical_data, report_service.bedrock_client
        )
        
        # Combine into comprehensive report
        report_data = {
            'user_id': user_id,
            'report_type': 'comprehensive',
            'job_matching': job_report,
            'interview_performance': interview_report,
            'historical_trends': historical_data,
            'overall_insights': overall_insights,
            'generated_at': datetime.utcnow().isoformat()
        }
        
        # Add career progression analysis if details requested
        if include_details:
            report_data['career_progression'] = analyze_career_progression(
                user_id, report_service, job_report, interview_report
            )
            report_data['market_comparison'] = compare_with_market_standards(
                job_report, interview_report
            )
        
        return report_data
        
    except Exception as e:
        logger.error(f"Error generating comprehensive report: {str(e)}")
        raise

def export_report_to_s3(report_data: Dict, export_format: str, user_id: str, 
                       report_type: str, s3_client, bucket_name: str) -> str:
    """Export report to S3 and return pre-signed URL"""
    try:
        # Generate S3 key with better organization
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        s3_key = f"reports/{user_id}/{report_type}/{timestamp}.{export_format}"
        
        # Prepare content based on format
        if export_format == 'json':
            content = json.dumps(report_data, indent=2, default=str)
            content_type = 'application/json'
        elif export_format == 'pdf':
            # Generate PDF content using reportlab or similar
            content = generate_pdf_report(report_data, report_type)
            content_type = 'application/pdf'
        else:
            raise ValueError(f"Unsupported export format: {export_format}")
        
        # Upload to S3 with comprehensive metadata
        s3_client.put_object(
            Bucket=bucket_name,
            Key=s3_key,
            Body=content if isinstance(content, bytes) else content.encode('utf-8'),
            ContentType=content_type,
            Metadata={
                'user_id': user_id,
                'report_type': report_type,
                'export_format': export_format,
                'generated_at': datetime.utcnow().isoformat(),
                'report_version': '1.0',
                'data_points': str(len(report_data.get('top_matches', [])) if report_type == 'job_match' 
                                 else len(report_data.get('session_details', [])))
            },
            # Add tags for better organization
            Tagging=f"user_id={user_id}&report_type={report_type}&export_format={export_format}"
        )
        
        # Store export record in DynamoDB for historical tracking
        store_export_record(user_id, report_type, export_format, s3_key, report_data)
        
        # Generate pre-signed URL with longer expiration for reports
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket_name, 'Key': s3_key},
            ExpiresIn=7200  # 2 hours for report downloads
        )
        
        # Send CloudWatch metrics
        send_export_metrics(user_id, report_type, export_format)
        
        logger.info(f"Report exported to S3: {s3_key}")
        return presigned_url
        
    except Exception as e:
        logger.error(f"Error exporting report to S3: {str(e)}")
        raise

def generate_pdf_report(report_data: Dict, report_type: str) -> bytes:
    """Generate PDF report content"""
    try:
        # For now, create a simple text-based PDF representation
        # In production, you would use reportlab or similar library
        
        from io import BytesIO
        
        # Create a simple text representation that could be converted to PDF
        content = f"""
AI Job Matcher Report
====================

Report Type: {report_type.replace('_', ' ').title()}
Generated: {report_data.get('generated_at', datetime.utcnow().isoformat())}
User ID: {report_data.get('user_id', 'Unknown')}

"""
        
        if report_type == 'job_match':
            content += generate_job_match_pdf_content(report_data)
        elif report_type == 'interview_performance':
            content += generate_interview_pdf_content(report_data)
        elif report_type == 'comprehensive':
            content += generate_comprehensive_pdf_content(report_data)
        
        # For now, return as bytes (in production, use proper PDF library)
        return content.encode('utf-8')
        
    except Exception as e:
        logger.error(f"Error generating PDF report: {str(e)}")
        # Return simple text as fallback
        return f"Report Generation Error: {str(e)}".encode('utf-8')

def generate_job_match_pdf_content(report_data: Dict) -> str:
    """Generate PDF content for job match report"""
    content = """
SUMMARY
=======
"""
    summary = report_data.get('summary', {})
    content += f"""
Total Jobs Analyzed: {summary.get('total_jobs_analyzed', 0)}
High Compatibility Matches: {summary.get('high_compatibility_matches', 0)}
Medium Compatibility Matches: {summary.get('medium_compatibility_matches', 0)}
Low Compatibility Matches: {summary.get('low_compatibility_matches', 0)}
Average Compatibility Score: {summary.get('average_compatibility_score', 0)}

TOP JOB MATCHES
===============
"""
    
    for i, match in enumerate(report_data.get('top_matches', [])[:5], 1):
        content += f"""
{i}. {match.get('title', 'Unknown')} at {match.get('company', 'Unknown')}
   Location: {match.get('location', 'Not specified')}
   Compatibility Score: {match.get('compatibility_score', 0)}/10
   Salary Range: {match.get('salary_range', 'Not specified')}
   Reasoning: {match.get('reasoning', 'No reasoning provided')}
   
   Skill Matches: {', '.join(match.get('skill_matches', []))}
   Skill Gaps: {', '.join(match.get('skill_gaps', []))}

"""
    
    content += """
RECOMMENDATIONS
===============
"""
    for i, rec in enumerate(report_data.get('recommendations', []), 1):
        content += f"{i}. {rec}\n"
    
    return content

def generate_interview_pdf_content(report_data: Dict) -> str:
    """Generate PDF content for interview performance report"""
    content = """
PERFORMANCE SUMMARY
===================
"""
    summary = report_data.get('summary', {})
    content += f"""
Total Sessions: {summary.get('total_sessions', 0)}
Completed Sessions: {summary.get('completed_sessions', 0)}
Average Score: {summary.get('average_score', 0)}/10
Highest Score: {summary.get('highest_score', 0)}/10
Lowest Score: {summary.get('lowest_score', 0)}/10
Improvement Trend: {summary.get('improvement_trend', 'Unknown')}

PERFORMANCE BY TYPE
===================
"""
    
    for interview_type, stats in report_data.get('performance_by_type', {}).items():
        content += f"""
{interview_type.title()}:
  Sessions: {stats.get('sessions', 0)}
  Average Score: {stats.get('avg_score', 0)}/10
  Best Score: {stats.get('best_score', 0)}/10

"""
    
    content += """
STRENGTHS
=========
"""
    for i, strength in enumerate(report_data.get('strengths', []), 1):
        content += f"{i}. {strength}\n"
    
    content += """

IMPROVEMENT AREAS
=================
"""
    for i, area in enumerate(report_data.get('improvement_areas', []), 1):
        content += f"{i}. {area}\n"
    
    content += """

RECOMMENDATIONS
===============
"""
    for i, rec in enumerate(report_data.get('recommendations', []), 1):
        content += f"{i}. {rec}\n"
    
    return content

def generate_comprehensive_pdf_content(report_data: Dict) -> str:
    """Generate PDF content for comprehensive report"""
    content = """
COMPREHENSIVE CAREER ANALYSIS
=============================

"""
    
    # Add job matching section
    if 'job_matching' in report_data:
        content += "JOB MATCHING ANALYSIS\n"
        content += "=====================\n"
        content += generate_job_match_pdf_content(report_data['job_matching'])
        content += "\n\n"
    
    # Add interview performance section
    if 'interview_performance' in report_data:
        content += "INTERVIEW PERFORMANCE ANALYSIS\n"
        content += "==============================\n"
        content += generate_interview_pdf_content(report_data['interview_performance'])
        content += "\n\n"
    
    # Add overall insights
    if 'overall_insights' in report_data:
        insights = report_data['overall_insights']
        content += f"""
OVERALL CAREER INSIGHTS
=======================

Career Readiness Score: {insights.get('career_readiness_score', 0)}/10
Market Positioning: {insights.get('market_positioning', 'Unknown')}

Top Skill Gaps:
"""
        for i, gap in enumerate(insights.get('top_skill_gaps', []), 1):
            content += f"{i}. {gap}\n"
        
        content += "\nRecommended Next Steps:\n"
        for i, step in enumerate(insights.get('recommended_next_steps', []), 1):
            content += f"{i}. {step}\n"
    
    return content

def store_export_record(user_id: str, report_type: str, export_format: str, s3_key: str, report_data: Dict):
    """Store export record in DynamoDB for historical tracking"""
    try:
        # Initialize DynamoDB resource
        dynamodb = boto3.resource('dynamodb')
        table_name = os.environ.get('EXPORT_HISTORY_TABLE', 'report-export-history')
        table = dynamodb.Table(table_name)
        
        # Create export record
        export_record = {
            'user_id': user_id,
            'export_id': f"{user_id}_{int(datetime.utcnow().timestamp())}",
            'report_type': report_type,
            'export_format': export_format,
            's3_key': s3_key,
            'exported_at': datetime.utcnow().isoformat(),
            'data_summary': {
                'total_data_points': len(report_data.get('top_matches', [])) if report_type == 'job_match' 
                                   else len(report_data.get('session_details', [])),
                'report_size_kb': len(json.dumps(report_data, default=str)) // 1024,
                'includes_details': 'detailed_analysis' in report_data or 'session_details' in report_data
            },
            'ttl': int((datetime.utcnow().timestamp() + (365 * 24 * 60 * 60)))  # 1 year TTL
        }
        
        # Store in DynamoDB
        table.put_item(Item=export_record)
        
        logger.info(f"Export record stored for user {user_id}: {export_record['export_id']}")
        
    except Exception as e:
        logger.error(f"Error storing export record: {str(e)}")
        # Don't fail the export if we can't store the record

def send_export_metrics(user_id: str, report_type: str, export_format: str):
    """Send CloudWatch metrics for usage tracking"""
    try:
        cloudwatch = boto3.client('cloudwatch')
        
        # Send metrics
        metrics = [
            {
                'MetricName': 'ReportExports',
                'Dimensions': [
                    {'Name': 'ReportType', 'Value': report_type},
                    {'Name': 'ExportFormat', 'Value': export_format}
                ],
                'Value': 1,
                'Unit': 'Count'
            },
            {
                'MetricName': 'UniqueUsers',
                'Dimensions': [
                    {'Name': 'Action', 'Value': 'export_report'}
                ],
                'Value': 1,
                'Unit': 'Count'
            }
        ]
        
        cloudwatch.put_metric_data(
            Namespace='AIJobMatcher/Reports',
            MetricData=metrics
        )
        
        logger.info(f"CloudWatch metrics sent for export: {report_type}/{export_format}")
        
    except Exception as e:
        logger.error(f"Error sending CloudWatch metrics: {str(e)}")
        # Don't fail the export if we can't send metrics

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

def query_job_matches_from_rds(user_id: str, rds_client, date_range: Dict) -> List[Dict]:
    """Query job matches from RDS database"""
    try:
        # Build date filter
        date_filter = ""
        params = {'user_id': user_id}
        
        if date_range.get('start_date'):
            date_filter += " AND jm.created_at >= :start_date"
            params['start_date'] = date_range['start_date']
        
        if date_range.get('end_date'):
            date_filter += " AND jm.created_at <= :end_date"
            params['end_date'] = date_range['end_date']
        
        # SQL query to get job matches with compatibility scores
        sql = f"""
        SELECT 
            j.id as job_id,
            j.title,
            j.company,
            j.location,
            j.salary_min,
            j.salary_max,
            j.remote_option,
            jm.compatibility_score,
            jm.reasoning,
            jm.skill_matches,
            jm.skill_gaps,
            jm.created_at
        FROM job_matches jm
        JOIN jobs j ON jm.job_id = j.id
        WHERE jm.user_id = :user_id
        {date_filter}
        ORDER BY jm.compatibility_score DESC, jm.created_at DESC
        LIMIT 100
        """
        
        response = rds_client.execute_statement(
            resourceArn=os.environ.get('RDS_CLUSTER_ARN'),
            secretArn=os.environ.get('RDS_SECRET_ARN'),
            database=os.environ.get('RDS_DATABASE', 'ai_job_matcher'),
            sql=sql,
            parameters=[
                {'name': key, 'value': {'stringValue': str(value)}}
                for key, value in params.items()
            ]
        )
        
        # Parse results
        job_matches = []
        for record in response.get('records', []):
            match = {
                'job_id': record[0].get('stringValue'),
                'title': record[1].get('stringValue'),
                'company': record[2].get('stringValue'),
                'location': record[3].get('stringValue'),
                'salary_min': record[4].get('longValue'),
                'salary_max': record[5].get('longValue'),
                'remote_option': record[6].get('booleanValue', False),
                'compatibility_score': record[7].get('doubleValue', 0.0),
                'reasoning': record[8].get('stringValue', ''),
                'skill_matches': json.loads(record[9].get('stringValue', '[]')),
                'skill_gaps': json.loads(record[10].get('stringValue', '[]')),
                'created_at': record[11].get('stringValue')
            }
            
            # Format salary range
            if match['salary_min'] and match['salary_max']:
                match['salary_range'] = f"${match['salary_min']:,} - ${match['salary_max']:,}"
            elif match['salary_min']:
                match['salary_range'] = f"${match['salary_min']:,}+"
            else:
                match['salary_range'] = "Not specified"
            
            job_matches.append(match)
        
        return job_matches
        
    except Exception as e:
        logger.error(f"Error querying job matches from RDS: {str(e)}")
        # Return empty list if query fails
        return []

def get_user_profile_from_rds(user_id: str, rds_client) -> Dict:
    """Get user profile data from RDS"""
    try:
        sql = """
        SELECT 
            skills,
            experience_level,
            preferred_locations,
            salary_expectations,
            career_focus,
            education_level
        FROM user_profiles
        WHERE user_id = :user_id
        """
        
        response = rds_client.execute_statement(
            resourceArn=os.environ.get('RDS_CLUSTER_ARN'),
            secretArn=os.environ.get('RDS_SECRET_ARN'),
            database=os.environ.get('RDS_DATABASE', 'ai_job_matcher'),
            sql=sql,
            parameters=[
                {'name': 'user_id', 'value': {'stringValue': user_id}}
            ]
        )
        
        if response.get('records'):
            record = response['records'][0]
            return {
                'skill_distribution': json.loads(record[0].get('stringValue', '{}')),
                'experience_level': record[1].get('stringValue', 'Not specified'),
                'preferred_locations': json.loads(record[2].get('stringValue', '[]')),
                'salary_expectations': record[3].get('stringValue', 'Not specified'),
                'career_focus': record[4].get('stringValue', 'Not specified'),
                'education_level': record[5].get('stringValue', 'Not specified')
            }
        else:
            # Return default profile if not found
            return {
                'skill_distribution': {},
                'experience_level': 'Not specified',
                'preferred_locations': [],
                'salary_expectations': 'Not specified',
                'career_focus': 'Not specified',
                'education_level': 'Not specified'
            }
            
    except Exception as e:
        logger.error(f"Error getting user profile from RDS: {str(e)}")
        return {}

def generate_actionable_recommendations_bedrock(user_profile: Dict, job_matches: List[Dict], bedrock_client) -> List[str]:
    """Generate actionable recommendations using Bedrock"""
    try:
        # Prepare context for Bedrock
        context = {
            'user_profile': user_profile,
            'top_matches': job_matches[:5],  # Top 5 matches
            'skill_gaps': []
        }
        
        # Collect common skill gaps
        for match in job_matches[:10]:
            context['skill_gaps'].extend(match.get('skill_gaps', []))
        
        # Remove duplicates and get most common gaps
        skill_gaps = list(set(context['skill_gaps']))
        
        prompt = f"""
        Based on the following user profile and job matches, provide 5 specific, actionable recommendations for career development:

        User Profile:
        - Experience Level: {user_profile.get('experience_level')}
        - Career Focus: {user_profile.get('career_focus')}
        - Current Skills: {list(user_profile.get('skill_distribution', {}).keys())}

        Common Skill Gaps from Job Matches: {skill_gaps[:10]}

        Top Job Match Examples:
        {json.dumps([{
            'title': match.get('title'),
            'company': match.get('company'),
            'compatibility_score': match.get('compatibility_score'),
            'skill_gaps': match.get('skill_gaps', [])
        } for match in job_matches[:3]], indent=2)}

        Provide recommendations in the following format:
        1. [Specific action item]
        2. [Specific action item]
        3. [Specific action item]
        4. [Specific action item]
        5. [Specific action item]

        Focus on skills development, certifications, networking, and application strategies.
        """
        
        # Call Bedrock Claude model
        response = bedrock_client.invoke_model(
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 1000,
                'messages': [
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ]
            })
        )
        
        # Parse response
        response_body = json.loads(response['body'].read())
        recommendations_text = response_body['content'][0]['text']
        
        # Extract recommendations (assuming numbered list format)
        recommendations = []
        for line in recommendations_text.split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-')):
                # Remove numbering and clean up
                recommendation = line.split('.', 1)[-1].strip()
                if recommendation:
                    recommendations.append(recommendation)
        
        return recommendations[:5]  # Return top 5 recommendations
        
    except Exception as e:
        logger.error(f"Error generating recommendations with Bedrock: {str(e)}")
        # Return fallback recommendations
        return [
            "Review and update your resume to highlight relevant skills",
            "Apply to your top 3 job matches within the next week",
            "Identify and address the most common skill gaps in your target roles",
            "Network with professionals in your target companies",
            "Practice interview skills for your preferred role type"
        ]

def get_application_history(user_id: str, rds_client) -> Dict:
    """Get user's job application history"""
    try:
        sql = """
        SELECT 
            COUNT(*) as total_applications,
            COUNT(CASE WHEN status = 'interview' THEN 1 END) as interviews_received,
            COUNT(CASE WHEN status = 'offer' THEN 1 END) as offers_received,
            MAX(applied_at) as last_application_date
        FROM job_applications
        WHERE user_id = :user_id
        """
        
        response = rds_client.execute_statement(
            resourceArn=os.environ.get('RDS_CLUSTER_ARN'),
            secretArn=os.environ.get('RDS_SECRET_ARN'),
            database=os.environ.get('RDS_DATABASE', 'ai_job_matcher'),
            sql=sql,
            parameters=[
                {'name': 'user_id', 'value': {'stringValue': user_id}}
            ]
        )
        
        if response.get('records'):
            record = response['records'][0]
            return {
                'total_applications': record[0].get('longValue', 0),
                'interviews_received': record[1].get('longValue', 0),
                'offers_received': record[2].get('longValue', 0),
                'last_application_date': record[3].get('stringValue'),
                'success_rate': round((record[1].get('longValue', 0) / max(record[0].get('longValue', 1), 1)) * 100, 1)
            }
        else:
            return {
                'total_applications': 0,
                'interviews_received': 0,
                'offers_received': 0,
                'last_application_date': None,
                'success_rate': 0.0
            }
            
    except Exception as e:
        logger.error(f"Error getting application history: {str(e)}")
        return {}

def analyze_market_trends(job_matches: List[Dict]) -> Dict:
    """Analyze market trends from job matches"""
    try:
        if not job_matches:
            return {}
        
        # Analyze salary trends
        salaries = [match.get('salary_min', 0) for match in job_matches if match.get('salary_min')]
        avg_salary = sum(salaries) / len(salaries) if salaries else 0
        
        # Analyze location trends
        locations = [match.get('location') for match in job_matches if match.get('location')]
        location_counts = {}
        for loc in locations:
            location_counts[loc] = location_counts.get(loc, 0) + 1
        
        # Analyze remote work trends
        remote_jobs = sum(1 for match in job_matches if match.get('remote_option'))
        remote_percentage = (remote_jobs / len(job_matches)) * 100 if job_matches else 0
        
        # Analyze skill trends
        all_skills = []
        for match in job_matches:
            all_skills.extend(match.get('skill_matches', []))
        
        skill_counts = {}
        for skill in all_skills:
            skill_counts[skill] = skill_counts.get(skill, 0) + 1
        
        top_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return {
            'average_salary': f"${avg_salary:,.0f}" if avg_salary > 0 else "Not available",
            'top_locations': sorted(location_counts.items(), key=lambda x: x[1], reverse=True)[:5],
            'remote_work_percentage': round(remote_percentage, 1),
            'in_demand_skills': [skill for skill, count in top_skills],
            'total_opportunities': len(job_matches)
        }
        
    except Exception as e:
        logger.error(f"Error analyzing market trends: {str(e)}")
        return {}

def query_interview_sessions_from_dynamodb(user_id: str, interview_table, date_range: Dict) -> List[Dict]:
    """Query interview sessions from DynamoDB with date filtering"""
    try:
        # Build query parameters
        key_condition = 'userId = :user_id'
        expression_values = {':user_id': user_id}
        
        # Add date filtering if specified
        filter_expression = None
        if date_range.get('start_date') or date_range.get('end_date'):
            filter_parts = []
            
            if date_range.get('start_date'):
                filter_parts.append('sessionTimestamp >= :start_date')
                expression_values[':start_date'] = date_range['start_date']
            
            if date_range.get('end_date'):
                filter_parts.append('sessionTimestamp <= :end_date')
                expression_values[':end_date'] = date_range['end_date']
            
            filter_expression = ' AND '.join(filter_parts)
        
        # Query DynamoDB
        query_params = {
            'IndexName': 'userId-index',  # Assuming GSI exists
            'KeyConditionExpression': key_condition,
            'ExpressionAttributeValues': expression_values,
            'ScanIndexForward': False  # Sort by timestamp descending
        }
        
        if filter_expression:
            query_params['FilterExpression'] = filter_expression
        
        response = interview_table.query(**query_params)
        return response.get('Items', [])
        
    except Exception as e:
        logger.error(f"Error querying interview sessions from DynamoDB: {str(e)}")
        return []

def analyze_performance_by_type(sessions: List[Dict]) -> Dict:
    """Analyze performance by interview type"""
    type_stats = {}
    
    for session in sessions:
        interview_type = session.get('interviewType', 'unknown')
        score = float(session.get('overallScore', 0))
        
        if interview_type not in type_stats:
            type_stats[interview_type] = {'scores': [], 'sessions': 0}
        
        type_stats[interview_type]['scores'].append(score)
        type_stats[interview_type]['sessions'] += 1
    
    # Calculate averages
    result = {}
    for interview_type, stats in type_stats.items():
        if stats['scores']:
            avg_score = sum(stats['scores']) / len(stats['scores'])
            result[interview_type] = {
                'sessions': stats['sessions'],
                'avg_score': round(avg_score, 1),
                'best_score': round(max(stats['scores']), 1),
                'latest_score': round(stats['scores'][-1], 1) if stats['scores'] else 0
            }
    
    return result

def analyze_performance_by_role(sessions: List[Dict]) -> Dict:
    """Analyze performance by role type"""
    role_stats = {}
    
    for session in sessions:
        role_type = session.get('roleType', 'unknown')
        score = float(session.get('overallScore', 0))
        
        if role_type not in role_stats:
            role_stats[role_type] = {'scores': [], 'sessions': 0}
        
        role_stats[role_type]['scores'].append(score)
        role_stats[role_type]['sessions'] += 1
    
    # Calculate averages
    result = {}
    for role_type, stats in role_stats.items():
        if stats['scores']:
            avg_score = sum(stats['scores']) / len(stats['scores'])
            result[role_type] = {
                'sessions': stats['sessions'],
                'avg_score': round(avg_score, 1),
                'best_score': round(max(stats['scores']), 1)
            }
    
    return result

def extract_feedback_insights(sessions: List[Dict]) -> tuple:
    """Extract strengths and improvement areas from session feedback"""
    strengths = []
    improvement_areas = []
    
    for session in sessions:
        feedback = session.get('feedback', {})
        
        # Extract strengths
        session_strengths = feedback.get('strengths', [])
        if isinstance(session_strengths, list):
            strengths.extend(session_strengths)
        
        # Extract improvement areas
        session_improvements = feedback.get('improvementAreas', [])
        if isinstance(session_improvements, list):
            improvement_areas.extend(session_improvements)
    
    # Count occurrences and get most common
    strength_counts = {}
    for strength in strengths:
        strength_counts[strength] = strength_counts.get(strength, 0) + 1
    
    improvement_counts = {}
    for improvement in improvement_areas:
        improvement_counts[improvement] = improvement_counts.get(improvement, 0) + 1
    
    # Return top items
    top_strengths = sorted(strength_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    top_improvements = sorted(improvement_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    
    return (
        [strength for strength, count in top_strengths],
        [improvement for improvement, count in top_improvements]
    )

def generate_interview_recommendations_bedrock(sessions: List[Dict], bedrock_client) -> List[str]:
    """Generate personalized interview recommendations using Bedrock"""
    try:
        if not sessions:
            return [
                "Complete your first mock interview to receive personalized recommendations",
                "Practice answering common interview questions for your target role",
                "Prepare examples using the STAR method for behavioral questions"
            ]
        
        # Analyze recent performance
        recent_sessions = sessions[-5:]  # Last 5 sessions
        avg_score = sum(float(s.get('overallScore', 0)) for s in recent_sessions) / len(recent_sessions)
        
        # Collect feedback patterns
        common_issues = []
        for session in recent_sessions:
            feedback = session.get('feedback', {})
            improvements = feedback.get('improvementAreas', [])
            if isinstance(improvements, list):
                common_issues.extend(improvements)
        
        # Get most common issues
        issue_counts = {}
        for issue in common_issues:
            issue_counts[issue] = issue_counts.get(issue, 0) + 1
        
        top_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        
        prompt = f"""
        Based on the following interview performance data, provide 5 specific, actionable recommendations for improvement:

        Recent Performance:
        - Average Score: {avg_score:.1f}/10
        - Number of Recent Sessions: {len(recent_sessions)}
        - Most Common Improvement Areas: {[issue for issue, count in top_issues]}

        Recent Session Details:
        {json.dumps([{
            'interview_type': s.get('interviewType'),
            'role_type': s.get('roleType'),
            'score': s.get('overallScore'),
            'key_feedback': s.get('feedback', {}).get('summary', '')
        } for s in recent_sessions[-3:]], indent=2)}

        Provide recommendations in this format:
        1. [Specific action item]
        2. [Specific action item]
        3. [Specific action item]
        4. [Specific action item]
        5. [Specific action item]

        Focus on practical steps to improve interview performance, addressing the most common issues.
        """
        
        # Call Bedrock Claude model
        response = bedrock_client.invoke_model(
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 800,
                'messages': [
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ]
            })
        )
        
        # Parse response
        response_body = json.loads(response['body'].read())
        recommendations_text = response_body['content'][0]['text']
        
        # Extract recommendations
        recommendations = []
        for line in recommendations_text.split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-')):
                recommendation = line.split('.', 1)[-1].strip()
                if recommendation:
                    recommendations.append(recommendation)
        
        return recommendations[:5]
        
    except Exception as e:
        logger.error(f"Error generating interview recommendations with Bedrock: {str(e)}")
        # Return fallback recommendations
        return [
            "Practice explaining your thought process clearly during technical problems",
            "Prepare specific examples using the STAR method for behavioral questions",
            "Review common interview questions for your target role",
            "Work on time management during coding challenges",
            "Practice mock interviews regularly to build confidence"
        ]

def count_recent_sessions(sessions: List[Dict], days: int) -> int:
    """Count sessions within the last N days"""
    try:
        from datetime import datetime, timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        count = 0
        for session in sessions:
            session_date_str = session.get('sessionTimestamp')
            if session_date_str:
                try:
                    session_date = datetime.fromisoformat(session_date_str.replace('Z', '+00:00'))
                    if session_date >= cutoff_date:
                        count += 1
                except ValueError:
                    continue
        
        return count
        
    except Exception as e:
        logger.error(f"Error counting recent sessions: {str(e)}")
        return 0

def analyze_question_performance(sessions: List[Dict]) -> Dict:
    """Analyze performance on different types of questions"""
    try:
        question_stats = {}
        
        for session in sessions:
            responses = session.get('responses', [])
            for response in responses:
                question_type = response.get('questionType', 'unknown')
                score = float(response.get('score', 0))
                
                if question_type not in question_stats:
                    question_stats[question_type] = {'scores': [], 'count': 0}
                
                question_stats[question_type]['scores'].append(score)
                question_stats[question_type]['count'] += 1
        
        # Calculate averages
        result = {}
        for q_type, stats in question_stats.items():
            if stats['scores']:
                avg_score = sum(stats['scores']) / len(stats['scores'])
                result[q_type] = {
                    'average_score': round(avg_score, 1),
                    'total_questions': stats['count'],
                    'best_score': round(max(stats['scores']), 1)
                }
        
        return result
        
    except Exception as e:
        logger.error(f"Error analyzing question performance: {str(e)}")
        return {}

def analyze_time_management(sessions: List[Dict]) -> Dict:
    """Analyze time management across sessions"""
    try:
        durations = []
        question_counts = []
        
        for session in sessions:
            duration = session.get('durationMinutes')
            if duration:
                durations.append(duration)
                
            responses = session.get('responses', [])
            question_counts.append(len(responses))
        
        if durations and question_counts:
            avg_duration = sum(durations) / len(durations)
            avg_questions = sum(question_counts) / len(question_counts)
            avg_time_per_question = avg_duration / max(avg_questions, 1)
            
            return {
                'average_session_duration': round(avg_duration, 1),
                'average_questions_per_session': round(avg_questions, 1),
                'average_time_per_question': round(avg_time_per_question, 1),
                'total_sessions_analyzed': len(durations)
            }
        else:
            return {
                'average_session_duration': 0,
                'average_questions_per_session': 0,
                'average_time_per_question': 0,
                'total_sessions_analyzed': 0
            }
            
    except Exception as e:
        logger.error(f"Error analyzing time management: {str(e)}")
        return {}

def get_historical_performance_data(user_id: str, report_service) -> Dict:
    """Get historical performance data for trend analysis"""
    try:
        # Get historical interview performance (last 6 months)
        from datetime import datetime, timedelta
        six_months_ago = (datetime.utcnow() - timedelta(days=180)).isoformat()
        
        historical_sessions = query_interview_sessions_from_dynamodb(
            user_id, 
            report_service.interview_sessions_table, 
            {'start_date': six_months_ago}
        )
        
        # Get historical job application data
        historical_applications = get_historical_applications(user_id, report_service.rds_client)
        
        # Analyze trends
        performance_trend = analyze_performance_trend(historical_sessions)
        application_trend = analyze_application_trend(historical_applications)
        
        return {
            'interview_performance_trend': performance_trend,
            'application_success_trend': application_trend,
            'total_historical_sessions': len(historical_sessions),
            'total_historical_applications': len(historical_applications),
            'data_period_months': 6
        }
        
    except Exception as e:
        logger.error(f"Error getting historical performance data: {str(e)}")
        return {}

def get_historical_applications(user_id: str, rds_client) -> List[Dict]:
    """Get historical job application data"""
    try:
        sql = """
        SELECT 
            job_id,
            applied_at,
            status,
            interview_date,
            offer_date,
            salary_offered
        FROM job_applications
        WHERE user_id = :user_id
        AND applied_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        ORDER BY applied_at DESC
        """
        
        response = rds_client.execute_statement(
            resourceArn=os.environ.get('RDS_CLUSTER_ARN'),
            secretArn=os.environ.get('RDS_SECRET_ARN'),
            database=os.environ.get('RDS_DATABASE', 'ai_job_matcher'),
            sql=sql,
            parameters=[
                {'name': 'user_id', 'value': {'stringValue': user_id}}
            ]
        )
        
        applications = []
        for record in response.get('records', []):
            applications.append({
                'job_id': record[0].get('stringValue'),
                'applied_at': record[1].get('stringValue'),
                'status': record[2].get('stringValue'),
                'interview_date': record[3].get('stringValue'),
                'offer_date': record[4].get('stringValue'),
                'salary_offered': record[5].get('longValue')
            })
        
        return applications
        
    except Exception as e:
        logger.error(f"Error getting historical applications: {str(e)}")
        return []

def analyze_performance_trend(sessions: List[Dict]) -> Dict:
    """Analyze interview performance trend over time"""
    try:
        if not sessions:
            return {'trend': 'no_data', 'improvement_rate': 0}
        
        # Sort sessions by date
        sorted_sessions = sorted(sessions, key=lambda x: x.get('sessionTimestamp', ''))
        completed_sessions = [s for s in sorted_sessions if s.get('status') == 'completed']
        
        if len(completed_sessions) < 2:
            return {'trend': 'insufficient_data', 'improvement_rate': 0}
        
        # Calculate trend using linear regression on scores
        scores = [float(s.get('overallScore', 0)) for s in completed_sessions]
        n = len(scores)
        
        # Simple linear trend calculation
        x_values = list(range(n))
        x_mean = sum(x_values) / n
        y_mean = sum(scores) / n
        
        numerator = sum((x_values[i] - x_mean) * (scores[i] - y_mean) for i in range(n))
        denominator = sum((x_values[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            slope = 0
        else:
            slope = numerator / denominator
        
        # Determine trend
        if slope > 0.1:
            trend = 'improving'
        elif slope < -0.1:
            trend = 'declining'
        else:
            trend = 'stable'
        
        return {
            'trend': trend,
            'improvement_rate': round(slope, 2),
            'sessions_analyzed': len(completed_sessions),
            'score_range': {
                'min': min(scores),
                'max': max(scores),
                'latest': scores[-1] if scores else 0
            }
        }
        
    except Exception as e:
        logger.error(f"Error analyzing performance trend: {str(e)}")
        return {'trend': 'error', 'improvement_rate': 0}

def analyze_application_trend(applications: List[Dict]) -> Dict:
    """Analyze job application success trend"""
    try:
        if not applications:
            return {'success_rate': 0, 'trend': 'no_data'}
        
        # Calculate success metrics
        total_apps = len(applications)
        interviews = len([a for a in applications if a.get('interview_date')])
        offers = len([a for a in applications if a.get('offer_date')])
        
        interview_rate = (interviews / total_apps) * 100 if total_apps > 0 else 0
        offer_rate = (offers / total_apps) * 100 if total_apps > 0 else 0
        
        # Analyze trend over time (compare first half vs second half)
        if len(applications) >= 4:
            mid_point = len(applications) // 2
            recent_apps = applications[:mid_point]  # More recent (sorted desc)
            older_apps = applications[mid_point:]
            
            recent_interview_rate = (len([a for a in recent_apps if a.get('interview_date')]) / len(recent_apps)) * 100
            older_interview_rate = (len([a for a in older_apps if a.get('interview_date')]) / len(older_apps)) * 100
            
            if recent_interview_rate > older_interview_rate + 5:
                trend = 'improving'
            elif recent_interview_rate < older_interview_rate - 5:
                trend = 'declining'
            else:
                trend = 'stable'
        else:
            trend = 'insufficient_data'
        
        return {
            'interview_rate': round(interview_rate, 1),
            'offer_rate': round(offer_rate, 1),
            'trend': trend,
            'total_applications': total_apps,
            'successful_interviews': interviews,
            'job_offers': offers
        }
        
    except Exception as e:
        logger.error(f"Error analyzing application trend: {str(e)}")
        return {'success_rate': 0, 'trend': 'error'}

def generate_comprehensive_insights_bedrock(job_report: Dict, interview_report: Dict, 
                                          historical_data: Dict, bedrock_client) -> Dict:
    """Generate comprehensive career insights using Bedrock"""
    try:
        # Prepare context for Bedrock analysis
        context = {
            'job_matching_summary': job_report.get('summary', {}),
            'interview_performance_summary': interview_report.get('summary', {}),
            'historical_trends': historical_data,
            'top_job_matches': job_report.get('top_matches', [])[:3],
            'recent_interview_performance': interview_report.get('performance_by_type', {})
        }
        
        prompt = f"""
        Based on the comprehensive career data below, provide a detailed career analysis with specific insights and recommendations:

        Job Matching Performance:
        - Total jobs analyzed: {context['job_matching_summary'].get('total_jobs_analyzed', 0)}
        - High compatibility matches: {context['job_matching_summary'].get('high_compatibility_matches', 0)}
        - Average compatibility score: {context['job_matching_summary'].get('average_compatibility_score', 0)}

        Interview Performance:
        - Total sessions: {context['interview_performance_summary'].get('total_sessions', 0)}
        - Average score: {context['interview_performance_summary'].get('average_score', 0)}
        - Improvement trend: {context['interview_performance_summary'].get('improvement_trend', 'Unknown')}

        Historical Trends:
        - Interview trend: {historical_data.get('interview_performance_trend', {}).get('trend', 'no_data')}
        - Application success trend: {historical_data.get('application_success_trend', {}).get('trend', 'no_data')}

        Top Job Matches:
        {json.dumps(context['top_job_matches'], indent=2)}

        Provide a JSON response with the following structure:
        {{
            "career_readiness_score": <score_out_of_10>,
            "market_positioning": "<brief_assessment>",
            "top_skill_gaps": ["skill1", "skill2", "skill3"],
            "recommended_next_steps": ["step1", "step2", "step3", "step4", "step5"],
            "career_trajectory": "<assessment_of_career_direction>",
            "competitive_advantages": ["advantage1", "advantage2", "advantage3"],
            "priority_focus_areas": ["area1", "area2", "area3"]
        }}
        """
        
        # Call Bedrock Claude model
        response = bedrock_client.invoke_model(
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 1500,
                'messages': [
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ]
            })
        )
        
        # Parse response
        response_body = json.loads(response['body'].read())
        insights_text = response_body['content'][0]['text']
        
        # Extract JSON from response
        try:
            # Find JSON in the response
            start_idx = insights_text.find('{')
            end_idx = insights_text.rfind('}') + 1
            if start_idx != -1 and end_idx != -1:
                insights_json = json.loads(insights_text[start_idx:end_idx])
                return insights_json
        except json.JSONDecodeError:
            pass
        
        # Fallback if JSON parsing fails
        return generate_fallback_insights(job_report, interview_report, historical_data)
        
    except Exception as e:
        logger.error(f"Error generating comprehensive insights with Bedrock: {str(e)}")
        return generate_fallback_insights(job_report, interview_report, historical_data)

def generate_fallback_insights(job_report: Dict, interview_report: Dict, historical_data: Dict) -> Dict:
    """Generate fallback insights when Bedrock is unavailable"""
    try:
        # Calculate career readiness score based on available data
        job_score = min(job_report.get('summary', {}).get('average_compatibility_score', 0), 10)
        interview_score = interview_report.get('summary', {}).get('average_score', 0)
        
        career_readiness = (job_score + interview_score) / 2
        
        # Determine market positioning
        if career_readiness >= 8:
            positioning = "Strong candidate ready for senior-level positions"
        elif career_readiness >= 6:
            positioning = "Competitive candidate for mid-level positions"
        elif career_readiness >= 4:
            positioning = "Developing candidate with growth potential"
        else:
            positioning = "Early-career candidate requiring skill development"
        
        # Extract skill gaps from job matches
        skill_gaps = []
        for match in job_report.get('top_matches', [])[:5]:
            skill_gaps.extend(match.get('skill_gaps', []))
        
        # Get most common skill gaps
        gap_counts = {}
        for gap in skill_gaps:
            gap_counts[gap] = gap_counts.get(gap, 0) + 1
        
        top_gaps = sorted(gap_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        
        return {
            'career_readiness_score': round(career_readiness, 1),
            'market_positioning': positioning,
            'top_skill_gaps': [gap for gap, count in top_gaps],
            'recommended_next_steps': [
                'Apply to your top 3 job matches',
                'Address the most common skill gaps in your target roles',
                'Continue practicing interview skills regularly',
                'Update your resume to highlight recent improvements',
                'Network with professionals in your target companies'
            ],
            'career_trajectory': 'Positive growth with focused skill development',
            'competitive_advantages': interview_report.get('strengths', [])[:3],
            'priority_focus_areas': interview_report.get('improvement_areas', [])[:3]
        }
        
    except Exception as e:
        logger.error(f"Error generating fallback insights: {str(e)}")
        return {
            'career_readiness_score': 5.0,
            'market_positioning': 'Assessment unavailable',
            'top_skill_gaps': [],
            'recommended_next_steps': ['Complete more assessments to receive personalized recommendations'],
            'career_trajectory': 'Data insufficient for analysis',
            'competitive_advantages': [],
            'priority_focus_areas': []
        }

def analyze_career_progression(user_id: str, report_service, job_report: Dict, interview_report: Dict) -> Dict:
    """Analyze career progression and growth trajectory"""
    try:
        # This would typically involve more complex analysis
        # For now, provide a basic progression assessment
        
        avg_compatibility = job_report.get('summary', {}).get('average_compatibility_score', 0)
        avg_interview_score = interview_report.get('summary', {}).get('average_score', 0)
        
        progression_score = (avg_compatibility + avg_interview_score) / 2
        
        if progression_score >= 8:
            level = 'Senior Level Ready'
            next_milestone = 'Leadership roles and specialized expertise'
        elif progression_score >= 6:
            level = 'Mid-Level Professional'
            next_milestone = 'Senior individual contributor roles'
        elif progression_score >= 4:
            level = 'Junior Professional'
            next_milestone = 'Mid-level positions with increased responsibility'
        else:
            level = 'Entry Level'
            next_milestone = 'Junior professional roles'
        
        return {
            'current_level': level,
            'progression_score': round(progression_score, 1),
            'next_milestone': next_milestone,
            'estimated_timeline': '6-12 months with focused development',
            'key_development_areas': job_report.get('recommendations', [])[:3]
        }
        
    except Exception as e:
        logger.error(f"Error analyzing career progression: {str(e)}")
        return {}

def compare_with_market_standards(job_report: Dict, interview_report: Dict) -> Dict:
    """Compare user performance with market standards"""
    try:
        # This would typically involve market data analysis
        # For now, provide basic comparison metrics
        
        user_avg_score = interview_report.get('summary', {}).get('average_score', 0)
        user_compatibility = job_report.get('summary', {}).get('average_compatibility_score', 0)
        
        # Simulated market benchmarks (in production, these would come from actual data)
        market_benchmarks = {
            'average_interview_score': 6.5,
            'average_compatibility_score': 6.8,
            'top_performer_threshold': 8.0
        }
        
        interview_percentile = min(95, max(5, (user_avg_score / market_benchmarks['average_interview_score']) * 50))
        compatibility_percentile = min(95, max(5, (user_compatibility / market_benchmarks['average_compatibility_score']) * 50))
        
        overall_percentile = (interview_percentile + compatibility_percentile) / 2
        
        if overall_percentile >= 75:
            market_position = 'Top performer'
        elif overall_percentile >= 50:
            market_position = 'Above average'
        elif overall_percentile >= 25:
            market_position = 'Average performer'
        else:
            market_position = 'Below average'
        
        return {
            'overall_percentile': round(overall_percentile, 1),
            'market_position': market_position,
            'interview_performance_vs_market': round(interview_percentile, 1),
            'job_compatibility_vs_market': round(compatibility_percentile, 1),
            'benchmarks': market_benchmarks
        }
        
    except Exception as e:
        logger.error(f"Error comparing with market standards: {str(e)}")
        return {}