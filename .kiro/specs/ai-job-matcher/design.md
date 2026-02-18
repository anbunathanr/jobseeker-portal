# Design Document: AI Job Matcher

## Overview

The AI Job Matcher is a comprehensive cloud-native web application that combines automated job scraping, intelligent resume analysis, and interview preparation into a unified platform. The system leverages the JobSpy library for multi-platform job collection, implements RAG (Retrieval-Augmented Generation) using AWS AI services for personalized job matching, and integrates a complete interview simulation environment.

The application follows a modern serverless architecture built entirely on AWS services, with a React frontend hosted on AWS Amplify, serverless backend functions using AWS Lambda, and managed AI services through Amazon Bedrock. The system provides an intuitive single-page application interface that guides users through the complete job search and preparation workflow.

## Architecture

The system employs a layered architecture with the following key components:

```mermaid
graph TB
    subgraph "Frontend Layer - AWS Amplify"
        UI[React SPA]
        RT[React Router]
        WS[WebSocket Client]
    end
    
    subgraph "API Layer - AWS"
        APIGW[API Gateway]
        WSAPI[WebSocket API Gateway]
        AUTH[AWS Cognito]
        CF[CloudFront CDN]
    end
    
    subgraph "Compute Layer - AWS Lambda"
        JS_LAMBDA[Job Scraper Lambda]
        AM_LAMBDA[AI Matcher Lambda]
        IS_LAMBDA[Interview Simulator Lambda]
        RA_LAMBDA[Resume Analyzer Lambda]
        RG_LAMBDA[Report Generator Lambda]
    end
    
    subgraph "AI Services - AWS"
        BEDROCK[Amazon Bedrock]
        TEXTRACT[AWS Textract]
        COMPREHEND[AWS Comprehend]
        TITAN[Titan Embeddings]
    end
    
    subgraph "Data Layer - AWS"
        S3[Amazon S3]
        OPENSEARCH[Amazon OpenSearch]
        DYNAMODB[Amazon DynamoDB]
        RDS[Amazon RDS]
    end
    
    subgraph "External Services"
        JSL[JobSpy Library]
    end
    
    UI --> CF
    CF --> APIGW
    UI --> WSAPI
    APIGW --> AUTH
    
    APIGW --> JS_LAMBDA
    APIGW --> AM_LAMBDA
    APIGW --> IS_LAMBDA
    APIGW --> RA_LAMBDA
    APIGW --> RG_LAMBDA
    
    WSAPI --> IS_LAMBDA
    
    JS_LAMBDA --> JSL
    JS_LAMBDA --> RDS
    
    RA_LAMBDA --> TEXTRACT
    RA_LAMBDA --> TITAN
    RA_LAMBDA --> COMPREHEND
    RA_LAMBDA --> S3
    RA_LAMBDA --> OPENSEARCH
    
    AM_LAMBDA --> BEDROCK
    AM_LAMBDA --> OPENSEARCH
    AM_LAMBDA --> RDS
    
    IS_LAMBDA --> BEDROCK
    IS_LAMBDA --> OPENSEARCH
    IS_LAMBDA --> DYNAMODB
    
    RG_LAMBDA --> DYNAMODB
    RG_LAMBDA --> RDS
    RG_LAMBDA --> S3
```

### Component Responsibilities

**Frontend Layer - AWS Amplify:**
- React SPA: Modern single-page application with component-based architecture
- React Router: Client-side routing and navigation management
- WebSocket Client: Real-time communication for interview sessions
- CloudFront CDN: Global content delivery and caching

**API Layer - AWS:**
- API Gateway: RESTful API endpoints with automatic scaling and throttling
- WebSocket API Gateway: Real-time bidirectional communication for interviews
- AWS Cognito: User authentication, authorization, and session management
- CloudFront: Content delivery network for static assets

**Compute Layer - AWS Lambda:**
- Job Scraper Lambda: Serverless job collection using JobSpy library
- AI Matcher Lambda: Serverless job-resume compatibility analysis
- Interview Simulator Lambda: Serverless mock interview experiences
- Resume Analyzer Lambda: Serverless document processing and analysis
- Report Generator Lambda: Serverless report creation and export

**AI Services - AWS:**
- Amazon Bedrock: Foundation models for natural language processing
- AWS Textract: Document text and data extraction
- AWS Comprehend: Natural language processing for skill extraction
- Titan Embeddings: Vector embeddings generation for similarity search

**Data Layer - AWS:**
- Amazon S3: Object storage for resume files and generated reports
- Amazon OpenSearch: Vector search and similarity matching
- Amazon DynamoDB: NoSQL database for user sessions and interview data
- Amazon RDS: Relational database for structured job data

## Components and Interfaces

### Job Scraper Lambda Function

**Purpose:** Serverless job collection and processing from multiple platforms.

**Key Methods:**
```python
import boto3
from jobspy import scrape_jobs

class JobScraperService:
    def __init__(self):
        self.rds_client = boto3.client('rds-data')
        self.s3_client = boto3.client('s3')
    
    def lambda_handler(self, event, context):
        # Lambda entry point for job scraping
        pass
    
    def scrape_jobs(self, search_terms: List[str], locations: List[str], 
                   max_results: int) -> pd.DataFrame
    def deduplicate_jobs(self, jobs_df: pd.DataFrame) -> pd.DataFrame
    def store_to_rds(self, jobs_df: pd.DataFrame) -> bool
    def get_supported_sites(self) -> List[str]
```

**AWS Integration:** Uses JobSpy library within Lambda runtime, stores results in Amazon RDS, and triggers downstream processing via EventBridge.

### Resume Analyzer Lambda Function

**Purpose:** Serverless document processing and embedding generation for resume content.

**Key Methods:**
```python
import boto3

class ResumeAnalyzer:
    def __init__(self):
        self.textract_client = boto3.client('textract')
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.comprehend_client = boto3.client('comprehend')
        self.opensearch_client = boto3.client('opensearch')
        self.s3_client = boto3.client('s3')
    
    def lambda_handler(self, event, context):
        # Lambda entry point for resume analysis
        pass
    
    def process_document_from_s3(self, bucket: str, key: str) -> str
    def generate_embeddings_bedrock(self, text: str) -> np.ndarray
    def extract_skills_comprehend(self, text: str) -> List[str]
    def analyze_experience_level(self, text: str) -> str
    def store_to_opensearch(self, user_id: str, embeddings: np.ndarray, 
                           metadata: Dict) -> str
```

**AWS Integration:** Processes documents from S3 using Textract, generates embeddings with Bedrock Titan, extracts insights with Comprehend, and stores in OpenSearch.

### AI Matcher Lambda Function

**Purpose:** Serverless intelligent job-resume compatibility analysis using AWS AI services.

**Key Methods:**
```python
import boto3

class AIMatcherService:
    def __init__(self):
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.opensearch_client = boto3.client('opensearch')
        self.rds_client = boto3.client('rds-data')
    
    def lambda_handler(self, event, context):
        # Lambda entry point for AI matching
        pass
    
    def calculate_compatibility_bedrock(self, resume_embedding: np.ndarray, 
                                      job_description: str) -> float
    def generate_recommendations(self, user_id: str, 
                               job_filters: Dict) -> List[JobRecommendation]
    def explain_match_reasoning_bedrock(self, job_id: str, 
                                      resume_id: str) -> str
    def rank_opportunities(self, jobs: List[Job], 
                         user_profile: UserProfile) -> List[RankedJob]
```

**AWS Integration:** Uses Bedrock Claude/Llama models for analysis, OpenSearch for vector similarity, and RDS for job data retrieval.

### Interview Simulator Lambda Function

**Purpose:** Serverless mock interview experiences with personalized questions and real-time feedback.

**Key Methods:**
```python
import boto3

class InterviewSimulator:
    def __init__(self):
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.opensearch_client = boto3.client('opensearch')
        self.dynamodb = boto3.resource('dynamodb')
    
    def lambda_handler(self, event, context):
        # Lambda entry point for interview simulation
        pass
    
    def generate_questions_bedrock(self, job_role: str, resume_context: str, 
                                 interview_type: str) -> List[Question]
    def evaluate_response_bedrock(self, question: str, response: str, 
                                context: str) -> EvaluationResult
    def conduct_session_websocket(self, connection_id: str, job_id: str, 
                                session_config: Dict) -> InterviewSession
    def provide_feedback_bedrock(self, session_id: str) -> FeedbackReport
```

**AWS Integration:** Leverages Bedrock for question generation and evaluation, OpenSearch for resume context retrieval, DynamoDB for session storage, and API Gateway WebSocket for real-time communication.

### AWS Data Storage Interface

**Purpose:** Unified interface for AWS data storage and retrieval operations across multiple services.

**Key Methods:**
```python
import boto3

class AWSDataInterface:
    def __init__(self):
        self.s3_client = boto3.client('s3')
        self.opensearch_client = boto3.client('opensearch')
        self.dynamodb = boto3.resource('dynamodb')
        self.rds_client = boto3.client('rds-data')
    
    def store_file_s3(self, bucket: str, key: str, file_data: bytes) -> str
    def store_embeddings_opensearch(self, index: str, vectors: np.ndarray, 
                                   metadata: Dict) -> List[str]
    def similarity_search_opensearch(self, index: str, query_vector: np.ndarray, 
                                   top_k: int) -> List[SearchResult]
    def store_session_dynamodb(self, table: str, session_data: Dict) -> bool
    def query_jobs_rds(self, filters: Dict) -> List[Job]
    def backup_data_s3(self, source_data: Any, backup_key: str) -> bool
```

**AWS Integration:** Manages S3 for file storage, OpenSearch for vector operations, DynamoDB for session data, and RDS for structured job data with automatic backups and scaling.

## Data Models

### Core Data Structures

**Job Model:**
```python
@dataclass
class Job:
    id: str
    title: str
    company: str
    location: str
    description: str
    requirements: List[str]
    salary_min: Optional[float]
    salary_max: Optional[float]
    job_type: str  # full-time, part-time, contract
    remote_option: bool
    posting_date: datetime
    source_url: str
    source_site: str
```

**Resume Model:**
```python
@dataclass
class Resume:
    id: str
    user_id: str
    filename: str
    content_text: str
    embedding_vector: np.ndarray
    skills: List[str]
    experience_years: int
    education_level: str
    career_focus: str
    upload_timestamp: datetime
```

**Job Recommendation Model:**
```python
@dataclass
class JobRecommendation:
    job_id: str
    compatibility_score: float
    reasoning: str
    skill_matches: List[str]
    skill_gaps: List[str]
    recommendation_strength: str  # high, medium, low
    application_priority: int
```

**Interview Session Model:**
```python
@dataclass
class InterviewSession:
    session_id: str
    user_id: str
    job_id: str
    interview_type: str  # technical, behavioral, mixed
    role_type: str
    questions: List[Question]
    responses: List[Response]
    overall_score: float
    feedback: FeedbackReport
    session_timestamp: datetime
```

### AWS Data Storage Schema

**Amazon S3 Buckets:**
- `ai-job-matcher-resumes`: User-uploaded resume files with versioning enabled
- `ai-job-matcher-reports`: Generated reports and export files
- `ai-job-matcher-backups`: Automated backups of critical data

**Amazon OpenSearch Indices:**
- `resumes-embeddings`: User resume embeddings with metadata for similarity search
- `jobs-embeddings`: Job description embeddings for matching algorithms
- `interview-context`: Historical interview data for personalization

**Amazon DynamoDB Tables:**
- `user-sessions`: Real-time session data and WebSocket connection management
- `interview-sessions`: Interview session history and performance tracking
- `user-preferences`: User settings and job search preferences

**Amazon RDS Database:**
- Jobs table: Complete job posting data with indexing on location, company, posting_date
- Users table: User profiles and authentication data (integrated with Cognito)
- Reports table: Generated reports metadata and access history

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

The following properties define the correctness requirements for the AI Job Matcher system. Each property represents a universal behavior that must hold across all valid inputs and system states.

### Property 1: Job Scraping Pipeline Integrity
*For any* job scraping request with valid search parameters, the system should use JobSpy library to collect jobs from multiple sites, extract all required fields (title, company, location, description, requirements, salary), remove duplicates, and store results in structured format.
**Validates: Requirements 1.1, 1.2, 1.3, 1.4**

### Property 2: Resume Analysis Pipeline Completeness  
*For any* valid resume file (PDF or DOCX), the system should extract text using the specified libraries, generate embeddings using SentenceTransformers all-MiniLM-L6-v2, and identify skills, experience level, and career focus areas.
**Validates: Requirements 2.1, 2.2, 2.3, 2.5**

### Property 3: Vector Storage Consistency
*For any* embedding data operation, the system should maintain consistency between Pinecone primary storage and FAISS fallback, enable efficient similarity searches, and provide reliable backup/recovery mechanisms.
**Validates: Requirements 2.4, 7.1, 7.3, 7.5**

### Property 4: AI Matching Comprehensiveness
*For any* resume-job pair, the AI matcher should use generative AI to calculate compatibility considering skills match, experience level, location preferences, and career trajectory, then provide ranked recommendations with detailed explanations.
**Validates: Requirements 3.1, 3.2, 3.3, 3.5**

### Property 5: Recommendation Filtering Accuracy
*For any* user preferences (location, salary range, job type), the system should filter job recommendations to match only those criteria and exclude non-matching opportunities.
**Validates: Requirements 3.4**

### Property 6: Interview Question Personalization
*For any* resume and job combination, the interview simulator should generate personalized questions using RAG-powered analysis that are relevant to both the user's background and the target position.
**Validates: Requirements 4.3, 7.2**

### Property 7: Interview Evaluation Completeness
*For any* interview response, the system should provide instant feedback including numerical scoring, identified strengths, improvement suggestions, and role-specific actionable recommendations.
**Validates: Requirements 4.4, 4.5**

### Property 8: Report Generation Completeness
*For any* user data (job matches or interview sessions), the report generator should include all required elements: compatibility scores, reasoning, performance metrics, strengths, improvement areas, and actionable next steps.
**Validates: Requirements 5.1, 5.2**

### Property 9: Export Format Consistency
*For any* generated report, the export function should produce valid JSON format containing comprehensive data that accurately represents all report elements.
**Validates: Requirements 5.3**

### Property 10: Historical Data Persistence
*For any* user activity (job searches, interviews, reports), the system should maintain historical records that enable progress tracking over time without data loss.
**Validates: Requirements 5.4, 5.5**

### Property 11: Web Interface Functionality
*For any* user interaction with the web interface, the system should provide drag-and-drop file upload, organized filterable displays, real-time interview interactions, and visual charts with export options.
**Validates: Requirements 6.2, 6.3, 6.4, 6.5**

### Property 12: Scheduling Reliability
*For any* configured update interval, the job scraper should automatically trigger collection operations at the specified times to maintain fresh data.
**Validates: Requirements 1.5**

### Property 13: API Integration Consistency
*For any* AI processing request, the system should correctly integrate with gpt-oss-120b API for job matching and use LangChain for document processing workflows.
**Validates: Requirements 8.1, 8.2**

### Property 14: Error Handling Robustness
*For any* API failure or service unavailability, the system should implement appropriate fallback mechanisms and maintain system functionality without data corruption.
**Validates: Requirements 8.4**

### Property 15: Search Performance Optimization
*For any* vector search query, the system should apply appropriate indexing strategies to optimize performance while maintaining search accuracy.
**Validates: Requirements 8.3**

## Error Handling

The system implements comprehensive error handling using AWS-native services and patterns:

**Job Scraping Errors:**
- Lambda timeout handling with CloudWatch monitoring and alerts
- Network failures during scraping with automatic retry using Step Functions
- Invalid job data with DLQ (Dead Letter Queue) processing
- Rate limiting with exponential backoff and SQS message queuing

**Resume Processing Errors:**
- S3 upload failures with multipart upload retry mechanisms
- Textract processing errors with fallback to alternative extraction methods
- Unsupported file formats with pre-signed URL validation
- Bedrock API failures with circuit breaker pattern implementation

**AI Service Errors:**
- Bedrock model unavailability with model fallback strategies
- API throttling with exponential backoff and jitter
- Invalid responses with CloudWatch logging and SNS notifications
- Cost management with AWS Cost Explorer integration and budget alerts

**Data Storage Errors:**
- OpenSearch cluster unavailability with health checks and auto-recovery
- DynamoDB throttling with auto-scaling and adaptive capacity
- RDS connection failures with connection pooling and read replicas
- Data consistency issues with AWS X-Ray distributed tracing

**Infrastructure Errors:**
- Lambda cold starts with provisioned concurrency for critical functions
- API Gateway timeouts with proper error responses and retry headers
- CloudFront cache misses with origin failover configuration
- Cross-service communication failures with AWS Service Mesh monitoring

## Testing Strategy

The AI Job Matcher employs a dual testing approach combining unit tests for specific scenarios with property-based tests for comprehensive coverage.

### Unit Testing Focus Areas

**Specific Examples and Edge Cases:**
- Empty job search results handling
- Resume files with no extractable text
- API responses with missing required fields
- User sessions with incomplete data
- File uploads exceeding size limits

**Integration Points:**
- JobSpy library integration with mock responses
- Pinecone API connectivity and fallback behavior
- GPT-OSS-120B API integration with rate limiting
- Streamlit component interactions and state management

**Error Conditions:**
- Network failures during job scraping
- Invalid file format uploads
- Vector store connection failures
- AI API service unavailability

### Property-Based Testing Configuration

**Testing Framework:** pytest for Python Lambda functions with AWS moto for service mocking
**Test Iterations:** Minimum 100 iterations per property test
**Coverage Requirements:** All 15 correctness properties must be implemented as property tests

**Property Test Implementation:**
- Each property test references its corresponding design document property
- Test tags follow format: **Feature: ai-job-matcher, Property {number}: {property_text}**
- Generators create realistic test data including resumes, job postings, and user preferences
- Properties verify universal behaviors across all generated inputs using AWS service mocks

**AWS Service Testing:**
- Lambda function testing with AWS SAM CLI local testing
- API Gateway testing with Postman collections and automated testing
- S3 operations testing with localstack for local development
- DynamoDB testing with DynamoDB Local for unit tests
- OpenSearch testing with OpenSearch test containers

**Performance Considerations:**
- Property tests focus on functional correctness using mocked AWS services
- Separate load testing using AWS Load Testing solution
- Integration tests use AWS test environments with proper cleanup
- Parallel test execution using AWS CodeBuild for CI/CD pipeline

The testing strategy ensures both specific functionality works correctly (unit tests) and universal properties hold across all inputs (property tests), providing comprehensive validation of system correctness in the AWS cloud environment.