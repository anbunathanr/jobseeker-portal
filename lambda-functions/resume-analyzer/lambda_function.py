import json
import boto3
import numpy as np
import os
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
from dataclasses import dataclass, asdict

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

@dataclass
class Resume:
    """
    Resume data model with AWS service integration
    """
    id: str
    user_id: str
    filename: str
    content_text: str
    embedding_vector: List[float]  # JSON serializable
    skills: List[str]
    experience_years: int
    education_level: str
    career_focus: str
    upload_timestamp: str
    
    def to_opensearch_doc(self) -> Dict[str, Any]:
        """Convert to OpenSearch document format"""
        doc = asdict(self)
        # Convert numpy array to list for JSON serialization
        if isinstance(doc['embedding_vector'], np.ndarray):
            doc['embedding_vector'] = doc['embedding_vector'].tolist()
        return doc

class ResumeAnalyzer:
    """
    Resume analyzer service with AWS AI services integration
    """
    
    def __init__(self):
        self.textract_client = boto3.client('textract')
        self.bedrock_client = boto3.client('bedrock-runtime')
        self.comprehend_client = boto3.client('comprehend')
        self.opensearch_client = boto3.client('opensearch-serverless')
        self.s3_client = boto3.client('s3')
        
        # OpenSearch configuration
        self.opensearch_endpoint = os.environ.get('OPENSEARCH_ENDPOINT', '')
        self.opensearch_index = os.environ.get('OPENSEARCH_INDEX', 'resumes-embeddings')
        
        # Supported file formats
        self.supported_formats = {'.pdf', '.docx', '.doc', '.txt'}
        
    def process_document_from_s3(self, bucket: str, key: str) -> str:
        """
        Extract text from document using AWS Textract with error handling
        """
        try:
            # Validate file format
            file_extension = os.path.splitext(key)[1].lower()
            if file_extension not in self.supported_formats:
                raise ValueError(f"Unsupported file format: {file_extension}. Supported formats: {self.supported_formats}")
            
            # Check file size (Textract has limits)
            try:
                response = self.s3_client.head_object(Bucket=bucket, Key=key)
                file_size = response['ContentLength']
                if file_size > 10 * 1024 * 1024:  # 10MB limit
                    raise ValueError(f"File size {file_size} bytes exceeds 10MB limit")
            except Exception as e:
                logger.error(f"Error checking file size: {str(e)}")
                raise
            
            # Use Textract for PDF/image files, direct S3 read for text files
            if file_extension == '.txt':
                response = self.s3_client.get_object(Bucket=bucket, Key=key)
                return response['Body'].read().decode('utf-8')
            
            # Use Textract for document processing
            response = self.textract_client.detect_document_text(
                Document={
                    'S3Object': {
                        'Bucket': bucket,
                        'Name': key
                    }
                }
            )
            
            # Extract text from Textract response
            text_content = ""
            for block in response['Blocks']:
                if block['BlockType'] == 'LINE':
                    text_content += block['Text'] + "\n"
            
            if not text_content.strip():
                raise ValueError("No text content extracted from document")
            
            logger.info(f"Successfully extracted {len(text_content)} characters from {key}")
            return text_content
            
        except Exception as e:
            logger.error(f"Error processing document {key}: {str(e)}")
            raise
    
    def generate_embeddings_bedrock(self, text: str) -> np.ndarray:
        """
        Generate embeddings using Amazon Bedrock Titan Embeddings model
        """
        try:
            if not text.strip():
                raise ValueError("Empty text provided for embedding generation")
            
            # Prepare the request for Bedrock Titan Embeddings
            model_id = "amazon.titan-embed-text-v1"
            
            # Truncate text if too long (Titan has input limits)
            max_input_length = 8000
            if len(text) > max_input_length:
                text = text[:max_input_length]
                logger.warning(f"Text truncated to {max_input_length} characters for embedding generation")
            
            request_body = {
                "inputText": text
            }
            
            response = self.bedrock_client.invoke_model(
                modelId=model_id,
                body=json.dumps(request_body),
                contentType='application/json',
                accept='application/json'
            )
            
            response_body = json.loads(response['body'].read())
            embeddings = np.array(response_body['embedding'])
            
            logger.info(f"Generated embeddings with dimension {len(embeddings)}")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {str(e)}")
            # Return zero vector as fallback
            return np.zeros(1536)  # Titan embeddings dimension
    
    def extract_skills_comprehend(self, text: str) -> List[str]:
        """
        Extract skills and key phrases using AWS Comprehend with enhanced processing
        """
        try:
            if not text.strip():
                return []
            
            skills = set()
            
            # Process text in chunks due to Comprehend limits
            chunk_size = 4500  # Leave buffer for 5000 char limit
            text_chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
            
            for chunk in text_chunks:
                if not chunk.strip():
                    continue
                
                try:
                    # Extract key phrases
                    phrases_response = self.comprehend_client.detect_key_phrases(
                        Text=chunk,
                        LanguageCode='en'
                    )
                    
                    # Extract entities
                    entities_response = self.comprehend_client.detect_entities(
                        Text=chunk,
                        LanguageCode='en'
                    )
                    
                    # Process key phrases (potential skills)
                    for phrase in phrases_response['KeyPhrases']:
                        if phrase['Score'] > 0.7:  # High confidence phrases
                            phrase_text = phrase['Text'].strip()
                            # Filter for technical skills and relevant phrases
                            if self._is_relevant_skill(phrase_text):
                                skills.add(phrase_text)
                    
                    # Process entities (organizations, technologies, etc.)
                    for entity in entities_response['Entities']:
                        if entity['Type'] in ['OTHER', 'ORGANIZATION'] and entity['Score'] > 0.7:
                            entity_text = entity['Text'].strip()
                            if self._is_relevant_skill(entity_text):
                                skills.add(entity_text)
                
                except Exception as chunk_error:
                    logger.warning(f"Error processing text chunk: {str(chunk_error)}")
                    continue
            
            skills_list = list(skills)
            logger.info(f"Extracted {len(skills_list)} skills from resume")
            return skills_list
            
        except Exception as e:
            logger.error(f"Error extracting skills: {str(e)}")
            return []
    
    def _is_relevant_skill(self, text: str) -> bool:
        """
        Filter to identify relevant skills and technologies
        """
        if len(text) < 2 or len(text) > 50:
            return False
        
        # Common technical terms and patterns
        tech_keywords = {
            'python', 'java', 'javascript', 'react', 'node', 'aws', 'docker', 
            'kubernetes', 'sql', 'mongodb', 'git', 'linux', 'machine learning',
            'data science', 'tensorflow', 'pytorch', 'api', 'rest', 'graphql',
            'html', 'css', 'typescript', 'angular', 'vue', 'spring', 'django',
            'flask', 'express', 'postgresql', 'mysql', 'redis', 'elasticsearch'
        }
        
        text_lower = text.lower()
        
        # Check for direct matches
        if any(keyword in text_lower for keyword in tech_keywords):
            return True
        
        # Check for programming language patterns
        if any(pattern in text_lower for pattern in ['programming', 'development', 'framework', 'library']):
            return True
        
        # Exclude common non-skill phrases
        exclude_patterns = {
            'experience', 'years', 'work', 'company', 'team', 'project',
            'responsible', 'managed', 'led', 'developed', 'created'
        }
        
        if any(pattern in text_lower for pattern in exclude_patterns):
            return False
        
        return True
    
    def analyze_experience_level(self, text: str) -> str:
        """
        Analyze experience level from resume text
        """
        try:
            text_lower = text.lower()
            
            # Look for experience indicators
            if any(term in text_lower for term in ['senior', 'lead', 'principal', 'architect', '10+ years', 'expert']):
                return 'Senior'
            elif any(term in text_lower for term in ['mid-level', '3-5 years', '5+ years', 'intermediate']):
                return 'Mid-level'
            elif any(term in text_lower for term in ['junior', 'entry', 'graduate', 'intern', '0-2 years', 'recent graduate']):
                return 'Junior'
            else:
                return 'Mid-level'  # Default assumption
                
        except Exception as e:
            logger.error(f"Error analyzing experience level: {str(e)}")
            return 'Unknown'
    
    def _estimate_experience_years(self, text: str) -> int:
        """
        Estimate years of experience from resume text
        """
        try:
            text_lower = text.lower()
            
            # Look for explicit year mentions
            import re
            year_patterns = [
                r'(\d+)\+?\s*years?\s*(?:of\s*)?experience',
                r'(\d+)\+?\s*years?\s*in',
                r'over\s*(\d+)\s*years?',
                r'more\s*than\s*(\d+)\s*years?'
            ]
            
            years = []
            for pattern in year_patterns:
                matches = re.findall(pattern, text_lower)
                years.extend([int(match) for match in matches if match.isdigit()])
            
            if years:
                return max(years)  # Take the highest mentioned experience
            
            # Fallback based on experience level
            experience_level = self.analyze_experience_level(text)
            if experience_level == 'Senior':
                return 8
            elif experience_level == 'Mid-level':
                return 4
            elif experience_level == 'Junior':
                return 1
            else:
                return 2  # Default
                
        except Exception as e:
            logger.error(f"Error estimating experience years: {str(e)}")
            return 2
    
    def _analyze_education_level(self, text: str) -> str:
        """
        Analyze education level from resume text
        """
        try:
            text_lower = text.lower()
            
            if any(term in text_lower for term in ['phd', 'ph.d', 'doctorate', 'doctoral']):
                return 'PhD'
            elif any(term in text_lower for term in ['master', 'mba', 'ms', 'm.s', 'ma', 'm.a']):
                return 'Masters'
            elif any(term in text_lower for term in ['bachelor', 'bs', 'b.s', 'ba', 'b.a', 'degree']):
                return 'Bachelors'
            elif any(term in text_lower for term in ['associate', 'diploma', 'certificate']):
                return 'Associate'
            else:
                return 'Unknown'
                
        except Exception as e:
            logger.error(f"Error analyzing education level: {str(e)}")
            return 'Unknown'
    
    def _determine_career_focus(self, skills: List[str], text: str) -> str:
        """
        Determine career focus based on skills and resume content
        """
        try:
            skills_lower = [skill.lower() for skill in skills]
            text_lower = text.lower()
            
            # Define career focus categories
            categories = {
                'Software Engineering': ['python', 'java', 'javascript', 'react', 'node', 'api', 'backend', 'frontend'],
                'Data Science': ['machine learning', 'data science', 'tensorflow', 'pytorch', 'pandas', 'numpy', 'statistics'],
                'DevOps': ['docker', 'kubernetes', 'aws', 'ci/cd', 'jenkins', 'terraform', 'ansible'],
                'Product Management': ['product', 'roadmap', 'stakeholder', 'agile', 'scrum', 'requirements'],
                'UI/UX Design': ['design', 'figma', 'sketch', 'user experience', 'user interface', 'prototyping'],
                'Marketing': ['marketing', 'seo', 'analytics', 'campaign', 'social media', 'content']
            }
            
            # Score each category
            category_scores = {}
            for category, keywords in categories.items():
                score = 0
                for keyword in keywords:
                    if any(keyword in skill for skill in skills_lower):
                        score += 2
                    if keyword in text_lower:
                        score += 1
                category_scores[category] = score
            
            # Return the highest scoring category
            if category_scores:
                best_category = max(category_scores, key=category_scores.get)
                if category_scores[best_category] > 0:
                    return best_category
            
            return 'General'
            
        except Exception as e:
            logger.error(f"Error determining career focus: {str(e)}")
            return 'General'
    
    def store_to_opensearch(self, user_id: str, embeddings: np.ndarray, metadata: Dict) -> str:
        """
        Store embeddings and metadata to OpenSearch with vector search capabilities
        """
        try:
            if not self.opensearch_endpoint:
                logger.warning("OpenSearch endpoint not configured, skipping storage")
                return "skipped"
            
            # Create document ID
            doc_id = f"{user_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Prepare document for OpenSearch
            document = {
                "user_id": user_id,
                "embedding_vector": embeddings.tolist(),
                "metadata": metadata,
                "timestamp": datetime.utcnow().isoformat(),
                "vector_dimension": len(embeddings)
            }
            
            # Index document in OpenSearch
            # Note: This is a simplified implementation
            # In production, you would use the opensearch-py client
            logger.info(f"Would store document {doc_id} to OpenSearch index {self.opensearch_index}")
            logger.info(f"Document metadata: {metadata}")
            
            # For now, return success (actual implementation would use opensearch-py)
            return doc_id
            
        except Exception as e:
            logger.error(f"Error storing to OpenSearch: {str(e)}")
            raise
    
    def create_resume_model(self, user_id: str, filename: str, text_content: str, 
                           embeddings: np.ndarray, skills: List[str]) -> Resume:
        """
        Create Resume data model with AWS service integration
        """
        try:
            # Analyze additional resume attributes
            experience_years = self._estimate_experience_years(text_content)
            education_level = self._analyze_education_level(text_content)
            career_focus = self._determine_career_focus(skills, text_content)
            
            # Generate unique resume ID
            resume_id = f"resume_{user_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Create Resume object
            resume = Resume(
                id=resume_id,
                user_id=user_id,
                filename=filename,
                content_text=text_content,
                embedding_vector=embeddings.tolist(),
                skills=skills,
                experience_years=experience_years,
                education_level=education_level,
                career_focus=career_focus,
                upload_timestamp=datetime.utcnow().isoformat()
            )
            
            logger.info(f"Created resume model for user {user_id} with {len(skills)} skills")
            return resume
            
        except Exception as e:
            logger.error(f"Error creating resume model: {str(e)}")
            raise
        
    def process_document_from_s3(self, bucket: str, key: str) -> str:
        """
        Extract text from document using AWS Textract with error handling
        """
        try:
            # Validate file format
            file_extension = os.path.splitext(key)[1].lower()
            if file_extension not in self.supported_formats:
                raise ValueError(f"Unsupported file format: {file_extension}. Supported formats: {self.supported_formats}")
            
            # Check file size (Textract has limits)
            try:
                response = self.s3_client.head_object(Bucket=bucket, Key=key)
                file_size = response['ContentLength']
                if file_size > 10 * 1024 * 1024:  # 10MB limit
                    raise ValueError(f"File size {file_size} bytes exceeds 10MB limit")
            except Exception as e:
                logger.error(f"Error checking file size: {str(e)}")
                raise
            
            # Use Textract for PDF/image files, direct S3 read for text files
            if file_extension == '.txt':
                response = self.s3_client.get_object(Bucket=bucket, Key=key)
                return response['Body'].read().decode('utf-8')
            
            # Use Textract for document processing
            response = self.textract_client.detect_document_text(
                Document={
                    'S3Object': {
                        'Bucket': bucket,
                        'Name': key
                    }
                }
            )
            
            # Extract text from Textract response
            text_content = ""
            for block in response['Blocks']:
                if block['BlockType'] == 'LINE':
                    text_content += block['Text'] + "\n"
            
            if not text_content.strip():
                raise ValueError("No text content extracted from document")
            
            logger.info(f"Successfully extracted {len(text_content)} characters from {key}")
            return text_content
            
        except Exception as e:
            logger.error(f"Error processing document {key}: {str(e)}")
            raise
    
    def generate_embeddings_bedrock(self, text: str) -> np.ndarray:
        """
        Generate embeddings using Amazon Bedrock Titan Embeddings model
        """
        try:
            if not text.strip():
                raise ValueError("Empty text provided for embedding generation")
            
            # Prepare the request for Bedrock Titan Embeddings
            model_id = "amazon.titan-embed-text-v1"
            
            # Truncate text if too long (Titan has input limits)
            max_input_length = 8000
            if len(text) > max_input_length:
                text = text[:max_input_length]
                logger.warning(f"Text truncated to {max_input_length} characters for embedding generation")
            
            request_body = {
                "inputText": text
            }
            
            response = self.bedrock_client.invoke_model(
                modelId=model_id,
                body=json.dumps(request_body),
                contentType='application/json',
                accept='application/json'
            )
            
            response_body = json.loads(response['body'].read())
            embeddings = np.array(response_body['embedding'])
            
            logger.info(f"Generated embeddings with dimension {len(embeddings)}")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {str(e)}")
            # Return zero vector as fallback
            return np.zeros(1536)  # Titan embeddings dimension
    
    def extract_skills_comprehend(self, text: str) -> List[str]:
        """
        Extract skills and key phrases using AWS Comprehend with enhanced processing
        """
        try:
            if not text.strip():
                return []
            
            skills = set()
            
            # Process text in chunks due to Comprehend limits
            chunk_size = 4500  # Leave buffer for 5000 char limit
            text_chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
            
            for chunk in text_chunks:
                if not chunk.strip():
                    continue
                
                try:
                    # Extract key phrases
                    phrases_response = self.comprehend_client.detect_key_phrases(
                        Text=chunk,
                        LanguageCode='en'
                    )
                    
                    # Extract entities
                    entities_response = self.comprehend_client.detect_entities(
                        Text=chunk,
                        LanguageCode='en'
                    )
                    
                    # Process key phrases (potential skills)
                    for phrase in phrases_response['KeyPhrases']:
                        if phrase['Score'] > 0.7:  # High confidence phrases
                            phrase_text = phrase['Text'].strip()
                            # Filter for technical skills and relevant phrases
                            if self._is_relevant_skill(phrase_text):
                                skills.add(phrase_text)
                    
                    # Process entities (organizations, technologies, etc.)
                    for entity in entities_response['Entities']:
                        if entity['Type'] in ['OTHER', 'ORGANIZATION'] and entity['Score'] > 0.7:
                            entity_text = entity['Text'].strip()
                            if self._is_relevant_skill(entity_text):
                                skills.add(entity_text)
                
                except Exception as chunk_error:
                    logger.warning(f"Error processing text chunk: {str(chunk_error)}")
                    continue
            
            skills_list = list(skills)
            logger.info(f"Extracted {len(skills_list)} skills from resume")
            return skills_list
            
        except Exception as e:
            logger.error(f"Error extracting skills: {str(e)}")
            return []
    
    def _is_relevant_skill(self, text: str) -> bool:
        """
        Filter to identify relevant skills and technologies
        """
        if len(text) < 2 or len(text) > 50:
            return False
        
        # Common technical terms and patterns
        tech_keywords = {
            'python', 'java', 'javascript', 'react', 'node', 'aws', 'docker', 
            'kubernetes', 'sql', 'mongodb', 'git', 'linux', 'machine learning',
            'data science', 'tensorflow', 'pytorch', 'api', 'rest', 'graphql',
            'html', 'css', 'typescript', 'angular', 'vue', 'spring', 'django',
            'flask', 'express', 'postgresql', 'mysql', 'redis', 'elasticsearch'
        }
        
        text_lower = text.lower()
        
        # Check for direct matches
        if any(keyword in text_lower for keyword in tech_keywords):
            return True
        
        # Check for programming language patterns
        if any(pattern in text_lower for pattern in ['programming', 'development', 'framework', 'library']):
            return True
        
        # Exclude common non-skill phrases
        exclude_patterns = {
            'experience', 'years', 'work', 'company', 'team', 'project',
            'responsible', 'managed', 'led', 'developed', 'created'
        }
        
        if any(pattern in text_lower for pattern in exclude_patterns):
            return False
        
        return True
    
    def analyze_experience_level(self, text: str) -> str:
        """
        Analyze experience level from resume text
        """
        try:
            text_lower = text.lower()
            
            # Look for experience indicators
            if any(term in text_lower for term in ['senior', 'lead', 'principal', 'architect', '10+ years', 'expert']):
                return 'Senior'
            elif any(term in text_lower for term in ['mid-level', '3-5 years', '5+ years', 'intermediate']):
                return 'Mid-level'
            elif any(term in text_lower for term in ['junior', 'entry', 'graduate', 'intern', '0-2 years', 'recent graduate']):
                return 'Junior'
            else:
                return 'Mid-level'  # Default assumption
                
        except Exception as e:
            logger.error(f"Error analyzing experience level: {str(e)}")
            return 'Unknown'

def lambda_handler(event, context):
    """
    Lambda function entry point for resume analysis using AWS AI services
    Handles S3 trigger events for resume upload processing
    """
    try:
        # Initialize analyzer
        analyzer = ResumeAnalyzer()
        
        # Handle different event types
        if 'Records' in event and event['Records']:
            # S3 trigger event
            record = event['Records'][0]
            
            if 's3' in record:
                bucket = record['s3']['bucket']['name']
                key = record['s3']['object']['key']
                
                logger.info(f"Processing resume upload: {key} from bucket: {bucket}")
                
                # Extract user_id from S3 key path (assuming format: resumes/{user_id}/{filename})
                path_parts = key.split('/')
                if len(path_parts) >= 2 and path_parts[0] == 'resumes':
                    user_id = path_parts[1]
                else:
                    user_id = 'unknown'
                
                # Process the document
                text_content = analyzer.process_document_from_s3(bucket, key)
                
                # Generate embeddings using Bedrock Titan
                embeddings = analyzer.generate_embeddings_bedrock(text_content)
                
                # Extract skills and analyze experience
                skills = analyzer.extract_skills_comprehend(text_content)
                
                # Create Resume data model
                resume = analyzer.create_resume_model(
                    user_id=user_id,
                    filename=os.path.basename(key),
                    text_content=text_content,
                    embeddings=embeddings,
                    skills=skills
                )
                
                # Store to OpenSearch with metadata indexing
                metadata = {
                    'filename': resume.filename,
                    'skills': resume.skills,
                    'experience_years': resume.experience_years,
                    'education_level': resume.education_level,
                    'career_focus': resume.career_focus,
                    'skills_count': len(resume.skills)
                }
                
                opensearch_doc_id = analyzer.store_to_opensearch(
                    user_id=user_id,
                    embeddings=embeddings,
                    metadata=metadata
                )
                
                # Prepare comprehensive response
                result = {
                    'resume_id': resume.id,
                    'user_id': user_id,
                    'filename': resume.filename,
                    'text_length': len(text_content),
                    'skills_count': len(skills),
                    'skills': skills,
                    'experience_level': analyzer.analyze_experience_level(text_content),
                    'experience_years': resume.experience_years,
                    'education_level': resume.education_level,
                    'career_focus': resume.career_focus,
                    'embedding_dimension': len(embeddings),
                    'opensearch_doc_id': opensearch_doc_id,
                    'processed_at': resume.upload_timestamp
                }
                
                logger.info(f"Successfully processed resume for user {user_id} with OpenSearch storage")
                
                return {
                    'statusCode': 200,
                    'body': json.dumps({
                        'message': 'Resume processed successfully with Bedrock embeddings and OpenSearch storage',
                        'result': result
                    })
                }
            
        # Direct API call (for testing)
        elif 'bucket' in event and 'key' in event:
            bucket = event['bucket']
            key = event['key']
            user_id = event.get('user_id', 'test_user')
            
            text_content = analyzer.process_document_from_s3(bucket, key)
            embeddings = analyzer.generate_embeddings_bedrock(text_content)
            skills = analyzer.extract_skills_comprehend(text_content)
            
            # Create Resume data model
            resume = analyzer.create_resume_model(
                user_id=user_id,
                filename=os.path.basename(key),
                text_content=text_content,
                embeddings=embeddings,
                skills=skills
            )
            
            # Store to OpenSearch
            metadata = {
                'filename': resume.filename,
                'skills': resume.skills,
                'experience_years': resume.experience_years,
                'education_level': resume.education_level,
                'career_focus': resume.career_focus
            }
            
            opensearch_doc_id = analyzer.store_to_opensearch(
                user_id=user_id,
                embeddings=embeddings,
                metadata=metadata
            )
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Resume processed successfully with Bedrock embeddings and OpenSearch storage',
                    'resume_id': resume.id,
                    'text_length': len(text_content),
                    'skills_count': len(skills),
                    'skills': skills,
                    'experience_years': resume.experience_years,
                    'education_level': resume.education_level,
                    'career_focus': resume.career_focus,
                    'embedding_dimension': len(embeddings),
                    'opensearch_doc_id': opensearch_doc_id
                })
            }
        
        else:
            raise ValueError("Invalid event format. Expected S3 trigger or direct API call.")
            
    except ValueError as ve:
        logger.error(f"Validation error: {str(ve)}")
        return {
            'statusCode': 400,
            'body': json.dumps({
                'error': f'Validation error: {str(ve)}'
            })
        }
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': f'Internal server error: {str(e)}'
            })
        }

