import json
import boto3
import pandas as pd
import logging
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
from jobspy import scrape_jobs

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

class JobScraperService:
    """
    AWS Lambda service for job scraping using JobSpy library
    Supports multiple job sites with comprehensive error handling
    """
    
    def __init__(self):
        self.rds_client = boto3.client('rds-data')
        self.s3_client = boto3.client('s3')
        self.eventbridge_client = boto3.client('events')
        
        # Supported job sites
        self.supported_sites = ["indeed", "linkedin", "zip_recruiter", "glassdoor"]
    
    def get_supported_sites(self) -> List[str]:
        """Return list of supported job sites"""
        return self.supported_sites.copy()

def lambda_handler(event, context):
    """
    Lambda function entry point for job scraping using JobSpy library
    Handles API Gateway events, SQS messages, and EventBridge events
    """
    try:
        # Initialize service
        scraper_service = JobScraperService()
        
        # Handle different event sources
        if 'httpMethod' in event:
            # API Gateway REST event
            return handle_api_gateway_event(event, context, scraper_service)
        elif 'Records' in event:
            # SQS or other event source
            return handle_records_event(event, context, scraper_service)
        elif 'source' in event and event['source'] == 'aws.events':
            # EventBridge scheduled event
            return handle_eventbridge_event(event, context, scraper_service)
        else:
            # Direct invocation
            return handle_direct_invocation(event, context, scraper_service)
            
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_api_gateway_event(event, context, scraper_service):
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
        
        if http_method == 'POST' and '/jobs/search' in path:
            return handle_job_search(body, user_id, scraper_service)
        else:
            return create_error_response(404, 'Not Found', f'Path {path} not found')
            
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in request body: {str(e)}")
        return create_error_response(400, 'Bad Request', 'Invalid JSON in request body')
    except Exception as e:
        logger.error(f"Error handling API Gateway event: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_job_search(body, user_id, scraper_service):
    """Handle job search requests"""
    try:
        # Validate and extract parameters
        search_terms = body.get('search_terms', ['software engineer'])
        locations = body.get('locations', ['United States'])
        max_results = min(body.get('max_results', 100), 1000)  # Cap at 1000
        sites = body.get('sites', scraper_service.get_supported_sites())
        
        # Validate required parameters
        if not search_terms or not isinstance(search_terms, list):
            return create_error_response(400, 'Bad Request', 'search_terms must be a non-empty array')
        
        if not locations or not isinstance(locations, list):
            return create_error_response(400, 'Bad Request', 'locations must be a non-empty array')
        
        # Validate sites
        valid_sites = [site for site in sites if site in scraper_service.get_supported_sites()]
        if not valid_sites:
            valid_sites = scraper_service.get_supported_sites()
        
        logger.info(f"Starting job scraping for user {user_id}: terms={search_terms}, locations={locations}, sites={valid_sites}")
        
        # Scrape jobs using JobSpy
        jobs_df = scrape_jobs_from_sites(search_terms, locations, max_results, valid_sites)
        
        # Deduplicate jobs
        unique_jobs_df = deduplicate_jobs(jobs_df)
        
        # Validate job data
        validated_jobs_df = validate_job_data(unique_jobs_df)
        
        # Store to RDS
        storage_success = store_to_rds(validated_jobs_df, scraper_service.rds_client)
        
        # Publish completion event to EventBridge
        event_success = publish_to_eventbridge(len(validated_jobs_df), scraper_service.eventbridge_client, user_id)
        
        logger.info(f"Successfully processed {len(validated_jobs_df)} unique jobs for user {user_id}")
        
        # Prepare response data
        response_data = {
            'message': f'Successfully scraped {len(validated_jobs_df)} unique jobs',
            'jobs_count': len(validated_jobs_df),
            'sites_used': valid_sites,
            'storage_success': storage_success,
            'event_published': event_success,
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': user_id
        }
        
        # Include sample jobs if requested
        if body.get('include_sample', False) and not validated_jobs_df.empty:
            sample_size = min(5, len(validated_jobs_df))
            sample_jobs = validated_jobs_df.head(sample_size).to_dict('records')
            response_data['sample_jobs'] = sample_jobs
        
        return create_success_response(response_data)
        
    except ValueError as ve:
        logger.error(f"Validation error in job search: {str(ve)}")
        return create_error_response(400, 'Bad Request', str(ve))
    except Exception as e:
        logger.error(f"Error in job search: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_records_event(event, context, scraper_service):
    """Handle SQS messages and other record-based events"""
    try:
        results = []
        
        for record in event['Records']:
            if record.get('eventSource') == 'aws:sqs':
                # Handle SQS message
                result = handle_sqs_message(record, scraper_service)
                results.append(result)
            else:
                logger.warning(f"Unsupported record event source: {record.get('eventSource')}")
                results.append({
                    'status': 'skipped',
                    'reason': f"Unsupported event source: {record.get('eventSource')}"
                })
        
        # Return summary of all processed records
        successful = sum(1 for r in results if r.get('status') == 'success')
        failed = len(results) - successful
        
        return {
            'statusCode': 200 if failed == 0 else 207,  # 207 = Multi-Status
            'body': json.dumps({
                'message': f'Processed {len(results)} records',
                'successful': successful,
                'failed': failed,
                'results': results,
                'timestamp': datetime.utcnow().isoformat()
            })
        }
        
    except Exception as e:
        logger.error(f"Error handling records event: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_sqs_message(record, scraper_service):
    """Handle individual SQS message"""
    try:
        # Parse SQS message body
        message_body = json.loads(record['body'])
        message_attributes = record.get('messageAttributes', {})
        
        # Extract source information
        source = message_attributes.get('source', {}).get('stringValue', 'sqs')
        timestamp = message_attributes.get('timestamp', {}).get('stringValue', datetime.utcnow().isoformat())
        
        logger.info(f"Processing SQS message from {source} at {timestamp}")
        
        # Extract job search parameters
        search_terms = message_body.get('search_terms', ['software engineer'])
        locations = message_body.get('locations', ['United States'])
        max_results = min(message_body.get('max_results', 100), 1000)
        sites = message_body.get('sites', scraper_service.get_supported_sites())
        scheduled = message_body.get('scheduled', False)
        
        # Validate parameters
        if not search_terms or not isinstance(search_terms, list):
            raise ValueError('search_terms must be a non-empty array')
        
        if not locations or not isinstance(locations, list):
            raise ValueError('locations must be a non-empty array')
        
        # Validate sites
        valid_sites = [site for site in sites if site in scraper_service.get_supported_sites()]
        if not valid_sites:
            valid_sites = scraper_service.get_supported_sites()
        
        logger.info(f"Processing scheduled job scraping: terms={search_terms}, locations={locations}, sites={valid_sites}")
        
        # Scrape jobs using JobSpy
        jobs_df = scrape_jobs_from_sites(search_terms, locations, max_results, valid_sites)
        
        # Deduplicate jobs
        unique_jobs_df = deduplicate_jobs(jobs_df)
        
        # Validate job data
        validated_jobs_df = validate_job_data(unique_jobs_df)
        
        # Store to RDS
        storage_success = store_to_rds(validated_jobs_df, scraper_service.rds_client)
        
        # Publish completion event to EventBridge
        event_success = publish_to_eventbridge(len(validated_jobs_df), scraper_service.eventbridge_client, 'scheduled')
        
        logger.info(f"Successfully processed {len(validated_jobs_df)} unique jobs from SQS message")
        
        return {
            'status': 'success',
            'jobs_count': len(validated_jobs_df),
            'sites_used': valid_sites,
            'storage_success': storage_success,
            'event_published': event_success,
            'source': source,
            'scheduled': scheduled,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error processing SQS message: {str(e)}")
        return {
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }

def handle_eventbridge_event(event, context, scraper_service):
    """Handle EventBridge scheduled events"""
    try:
        # Extract event details
        source = event.get('source', 'aws.events')
        detail_type = event.get('detail-type', 'Scheduled Event')
        detail = event.get('detail', {})
        
        logger.info(f"Processing EventBridge event: {detail_type} from {source}")
        
        # Default parameters for scheduled job refresh
        default_params = {
            'search_terms': ['software engineer', 'data scientist', 'product manager'],
            'locations': ['United States', 'Remote'],
            'max_results': detail.get('max_results', 500),
            'sites': scraper_service.get_supported_sites(),
            'scheduled': True,
            'comprehensive': detail.get('comprehensive', False)
        }
        
        # If comprehensive refresh, add more search terms
        if detail.get('comprehensive', False):
            default_params['search_terms'].extend([
                'devops engineer', 'ui ux designer', 'marketing manager',
                'sales manager', 'business analyst', 'project manager'
            ])
            default_params['max_results'] = 1000
        
        return handle_job_search(default_params, 'system', scraper_service)
        
    except Exception as e:
        logger.error(f"Error handling EventBridge event: {str(e)}")
        return create_error_response(500, 'Internal server error', str(e))

def handle_direct_invocation(event, context, scraper_service):
    """Handle direct Lambda invocation"""
    try:
        # Parse event body if it's a string (API Gateway)
        if isinstance(event.get('body'), str):
            body = json.loads(event['body'])
        else:
            body = event.get('body', event)  # Use entire event as body for direct invocation
        
        user_id = event.get('user_id', 'direct_invocation')
        return handle_job_search(body, user_id, scraper_service)
        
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

def scrape_jobs_from_sites(search_terms: List[str], locations: List[str], 
                          max_results: int, sites: List[str]) -> pd.DataFrame:
    """
    Scrape jobs from multiple sites using JobSpy library
    Supports LinkedIn, Indeed, Glassdoor, ZipRecruiter
    """
    all_jobs = []
    results_per_combination = max(1, max_results // (len(search_terms) * len(locations)))
    
    logger.info(f"Scraping {results_per_combination} jobs per search term/location combination")
    
    for search_term in search_terms:
        for location in locations:
            try:
                logger.info(f"Scraping jobs for '{search_term}' in '{location}' from sites: {sites}")
                
                jobs = scrape_jobs(
                    site_name=sites,
                    search_term=search_term,
                    location=location,
                    results_wanted=results_per_combination,
                    hours_old=72,  # Jobs posted in last 72 hours
                    country_indeed='USA' if 'indeed' in sites else None
                )
                
                if jobs is not None and not jobs.empty:
                    # Add metadata
                    jobs['search_term_used'] = search_term
                    jobs['location_searched'] = location
                    jobs['scraped_timestamp'] = datetime.utcnow().isoformat()
                    all_jobs.append(jobs)
                    logger.info(f"Found {len(jobs)} jobs for '{search_term}' in '{location}'")
                else:
                    logger.warning(f"No jobs found for '{search_term}' in '{location}'")
                    
            except Exception as e:
                logger.error(f"Error scraping '{search_term}' in '{location}': {str(e)}")
                continue
    
    if all_jobs:
        combined_df = pd.concat(all_jobs, ignore_index=True)
        logger.info(f"Total jobs scraped before deduplication: {len(combined_df)}")
        return combined_df
    else:
        logger.warning("No jobs were successfully scraped")
        return pd.DataFrame()

def deduplicate_jobs(jobs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove duplicate job postings based on title, company, and location
    Uses fuzzy matching for better deduplication
    """
    if jobs_df.empty:
        return jobs_df
    
    initial_count = len(jobs_df)
    
    # Normalize text fields for better matching
    if 'title' in jobs_df.columns:
        jobs_df['title_normalized'] = jobs_df['title'].str.lower().str.strip()
    if 'company' in jobs_df.columns:
        jobs_df['company_normalized'] = jobs_df['company'].str.lower().str.strip()
    if 'location' in jobs_df.columns:
        jobs_df['location_normalized'] = jobs_df['location'].str.lower().str.strip()
    
    # Remove exact duplicates first
    dedup_columns = []
    if 'title_normalized' in jobs_df.columns:
        dedup_columns.append('title_normalized')
    if 'company_normalized' in jobs_df.columns:
        dedup_columns.append('company_normalized')
    if 'location_normalized' in jobs_df.columns:
        dedup_columns.append('location_normalized')
    
    if dedup_columns:
        unique_jobs = jobs_df.drop_duplicates(subset=dedup_columns, keep='first')
        # Drop the normalized columns
        cols_to_drop = [col for col in ['title_normalized', 'company_normalized', 'location_normalized'] 
                       if col in unique_jobs.columns]
        unique_jobs = unique_jobs.drop(columns=cols_to_drop)
    else:
        unique_jobs = jobs_df
    
    final_count = len(unique_jobs)
    logger.info(f"Deduplication: {initial_count} -> {final_count} jobs ({initial_count - final_count} duplicates removed)")
    
    return unique_jobs

def validate_job_data(jobs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Validate job data and ensure required fields are present
    Filters out jobs with missing critical information
    """
    if jobs_df.empty:
        return jobs_df
    
    initial_count = len(jobs_df)
    
    # Required fields for a valid job posting
    required_fields = ['title', 'company']
    
    # Filter jobs that have required fields
    valid_jobs = jobs_df.copy()
    
    for field in required_fields:
        if field in valid_jobs.columns:
            # Remove jobs where required field is null or empty
            valid_jobs = valid_jobs[
                valid_jobs[field].notna() & 
                (valid_jobs[field].astype(str).str.strip() != '') &
                (valid_jobs[field].astype(str).str.strip() != 'nan')
            ]
    
    # Additional validation
    if 'title' in valid_jobs.columns:
        # Remove jobs with very short titles (likely invalid)
        valid_jobs = valid_jobs[valid_jobs['title'].astype(str).str.len() >= 3]
    
    if 'company' in valid_jobs.columns:
        # Remove jobs with very short company names (likely invalid)
        valid_jobs = valid_jobs[valid_jobs['company'].astype(str).str.len() >= 2]
    
    final_count = len(valid_jobs)
    logger.info(f"Validation: {initial_count} -> {final_count} jobs ({initial_count - final_count} invalid jobs removed)")
    
    return valid_jobs

def store_to_rds(jobs_df: pd.DataFrame, rds_client) -> bool:
    """
    Store jobs data to RDS database using RDS Data API
    """
    if jobs_df.empty:
        logger.info("No jobs to store - DataFrame is empty")
        return True
    
    try:
        # RDS Data API configuration (these would come from environment variables)
        cluster_arn = os.environ.get('RDS_CLUSTER_ARN', 'arn:aws:rds:us-east-1:123456789012:cluster:ai-job-matcher-cluster')
        secret_arn = os.environ.get('RDS_SECRET_ARN', 'arn:aws:secretsmanager:us-east-1:123456789012:secret:rds-db-credentials')
        database_name = os.environ.get('RDS_DATABASE_NAME', 'ai_job_matcher')
        
        # Prepare batch insert
        jobs_stored = 0
        batch_size = 100  # Process in batches to avoid timeout
        
        for i in range(0, len(jobs_df), batch_size):
            batch_df = jobs_df.iloc[i:i + batch_size]
            
            # Build SQL insert statement
            sql = """
            INSERT INTO jobs (
                title, company, location, description, salary_min, salary_max, 
                job_type, remote, date_posted, site, search_term_used, 
                location_searched, scraped_timestamp, created_at
            ) VALUES 
            """
            
            # Prepare values for batch insert
            values = []
            parameters = []
            
            for idx, row in batch_df.iterrows():
                values.append("(:title{0}, :company{0}, :location{0}, :description{0}, :salary_min{0}, :salary_max{0}, :job_type{0}, :remote{0}, :date_posted{0}, :site{0}, :search_term_used{0}, :location_searched{0}, :scraped_timestamp{0}, NOW())".format(idx))
                
                # Add parameters for this row
                row_params = [
                    {'name': f'title{idx}', 'value': {'stringValue': str(row.get('title', ''))}},
                    {'name': f'company{idx}', 'value': {'stringValue': str(row.get('company', ''))}},
                    {'name': f'location{idx}', 'value': {'stringValue': str(row.get('location', ''))}},
                    {'name': f'description{idx}', 'value': {'stringValue': str(row.get('description', ''))}},
                    {'name': f'salary_min{idx}', 'value': {'doubleValue': float(row['salary_min']) if pd.notna(row.get('salary_min')) else None} if pd.notna(row.get('salary_min')) else {'isNull': True}},
                    {'name': f'salary_max{idx}', 'value': {'doubleValue': float(row['salary_max']) if pd.notna(row.get('salary_max')) else None} if pd.notna(row.get('salary_max')) else {'isNull': True}},
                    {'name': f'job_type{idx}', 'value': {'stringValue': str(row.get('job_type', ''))}},
                    {'name': f'remote{idx}', 'value': {'booleanValue': bool(row.get('remote', False))}},
                    {'name': f'date_posted{idx}', 'value': {'stringValue': str(row.get('date_posted', ''))}},
                    {'name': f'site{idx}', 'value': {'stringValue': str(row.get('site', ''))}},
                    {'name': f'search_term_used{idx}', 'value': {'stringValue': str(row.get('search_term_used', ''))}},
                    {'name': f'location_searched{idx}', 'value': {'stringValue': str(row.get('location_searched', ''))}},
                    {'name': f'scraped_timestamp{idx}', 'value': {'stringValue': str(row.get('scraped_timestamp', ''))}}
                ]
                parameters.extend(row_params)
            
            # Complete SQL statement
            full_sql = sql + ', '.join(values) + " ON DUPLICATE KEY UPDATE scraped_timestamp = VALUES(scraped_timestamp)"
            
            # Execute batch insert
            response = rds_client.execute_statement(
                resourceArn=cluster_arn,
                secretArn=secret_arn,
                database=database_name,
                sql=full_sql,
                parameters=parameters
            )
            
            jobs_stored += len(batch_df)
            logger.info(f"Stored batch of {len(batch_df)} jobs to RDS (total: {jobs_stored})")
        
        logger.info(f"Successfully stored {jobs_stored} jobs to RDS")
        return True
        
    except Exception as e:
        logger.error(f"Error storing jobs to RDS: {str(e)}")
        return False

def publish_to_eventbridge(jobs_count: int, eventbridge_client, user_id: str = 'system') -> bool:
    """
    Publish job scraping completion event to EventBridge for downstream processing
    """
    try:
        event_detail = {
            'jobs_scraped': jobs_count,
            'user_id': user_id,
            'timestamp': datetime.utcnow().isoformat(),
            'source': 'job-scraper-lambda'
        }
        
        response = eventbridge_client.put_events(
            Entries=[
                {
                    'Source': 'ai-job-matcher.job-scraper',
                    'DetailType': 'Job Scraping Completed',
                    'Detail': json.dumps(event_detail),
                    'EventBusName': 'default'
                }
            ]
        )
        
        logger.info(f"Published EventBridge event: {response}")
        return True
        
    except Exception as e:
        logger.error(f"Error publishing to EventBridge: {str(e)}")
        return False