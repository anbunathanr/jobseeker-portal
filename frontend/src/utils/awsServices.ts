import { uploadData, downloadData, remove } from 'aws-amplify/storage';
import { get, post, put, del } from 'aws-amplify/api';
import { getCurrentUser } from 'aws-amplify/auth';

// Types for API responses
export interface JobSearchParams {
  searchTerms: string[];
  locations: string[];
  maxResults: number;
  jobType?: string;
  salaryMin?: number;
  salaryMax?: number;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  description: string;
  requirements: string[];
  salary_min?: number;
  salary_max?: number;
  job_type: string;
  remote_option: boolean;
  posting_date: string;
  source_url: string;
  source_site: string;
}

export interface JobRecommendation {
  job_id: string;
  compatibility_score: number;
  reasoning: string;
  skill_matches: string[];
  skill_gaps: string[];
  recommendation_strength: string;
  application_priority: number;
}

export interface InterviewSession {
  session_id: string;
  user_id: string;
  job_id: string;
  interview_type: string;
  role_type: string;
  questions: Question[];
  responses: Response[];
  overall_score: number;
  feedback: FeedbackReport;
  session_timestamp: string;
}

export interface Question {
  id: string;
  text: string;
  type: string;
  difficulty: string;
}

export interface Response {
  question_id: string;
  answer: string;
  score: number;
  feedback: string;
}

export interface FeedbackReport {
  overall_score: number;
  strengths: string[];
  improvement_areas: string[];
  recommendations: string[];
}

// S3 Storage Operations
export class S3Service {
  static async uploadResume(file: File, userId: string): Promise<string> {
    try {
      const key = `resumes/${userId}/${Date.now()}-${file.name}`;
      const result = await uploadData({
        key,
        data: file,
        options: {
          contentType: file.type,
          metadata: {
            userId,
            originalName: file.name,
            uploadDate: new Date().toISOString()
          }
        }
      }).result;
      
      return result.key;
    } catch (error) {
      console.error('Error uploading resume:', error);
      throw new Error('Failed to upload resume');
    }
  }

  static async downloadFile(key: string): Promise<Blob> {
    try {
      const result = await downloadData({ key }).result;
      return result.body as unknown as Blob;
    } catch (error) {
      console.error('Error downloading file:', error);
      throw new Error('Failed to download file');
    }
  }

  static async deleteFile(key: string): Promise<void> {
    try {
      await remove({ key });
    } catch (error) {
      console.error('Error deleting file:', error);
      throw new Error('Failed to delete file');
    }
  }

  static async getPresignedUrl(key: string): Promise<string> {
    try {
      // This would typically be handled by a Lambda function
      const response = await get({
        apiName: 'ai-job-matcher-api',
        path: `/storage/presigned-url`,
        options: {
          queryParams: { key }
        }
      }).response;
      
      const data = await response.body.json() as any;
      return data.url;
    } catch (error) {
      console.error('Error getting presigned URL:', error);
      throw new Error('Failed to get download URL');
    }
  }
}

// API Gateway Integration
export class APIService {
  static async searchJobs(params: JobSearchParams): Promise<Job[]> {
    try {
      const response = await post({
        apiName: 'ai-job-matcher-api',
        path: '/jobs/search',
        options: {
          body: JSON.stringify(params)
        }
      }).response;

      const data = await response.body.json() as any;
      return data.jobs || [];
    } catch (error) {
      console.error('Error searching jobs:', error);
      throw new Error('Failed to search jobs');
    }
  }

  static async getJobRecommendations(userId: string, filters?: any): Promise<JobRecommendation[]> {
    try {
      const response = await get({
        apiName: 'ai-job-matcher-api',
        path: `/recommendations/${userId}`,
        options: {
          queryParams: filters || {}
        }
      }).response;

      const data = await response.body.json() as any;
      return data.recommendations || [];
    } catch (error) {
      console.error('Error getting recommendations:', error);
      throw new Error('Failed to get job recommendations');
    }
  }

  static async analyzeResume(resumeKey: string): Promise<any> {
    try {
      const response = await post({
        apiName: 'ai-job-matcher-api',
        path: '/resume/analyze',
        options: {
          body: JSON.stringify({ resumeKey })
        }
      }).response;

      const data = await response.body.json() as any;
      return data;
    } catch (error) {
      console.error('Error analyzing resume:', error);
      throw new Error('Failed to analyze resume');
    }
  }

  static async startInterviewSession(jobId: string, interviewType: string, roleType: string): Promise<InterviewSession> {
    try {
      const user = await getCurrentUser();
      const response = await post({
        apiName: 'ai-job-matcher-api',
        path: '/interview/start',
        options: {
          body: JSON.stringify({
            userId: user.userId,
            jobId,
            interviewType,
            roleType
          })
        }
      }).response;

      const data = await response.body.json() as any;
      return data.session;
    } catch (error) {
      console.error('Error starting interview session:', error);
      throw new Error('Failed to start interview session');
    }
  }

  static async submitInterviewResponse(sessionId: string, questionId: string, answer: string): Promise<Response> {
    try {
      const response = await post({
        apiName: 'ai-job-matcher-api',
        path: '/interview/respond',
        options: {
          body: JSON.stringify({
            sessionId,
            questionId,
            answer
          })
        }
      }).response;

      const data = await response.body.json() as any;
      return data.response;
    } catch (error) {
      console.error('Error submitting interview response:', error);
      throw new Error('Failed to submit response');
    }
  }

  static async generateReport(type: 'job-match' | 'interview', userId: string, filters?: any): Promise<any> {
    try {
      const response = await post({
        apiName: 'ai-job-matcher-api',
        path: '/reports/generate',
        options: {
          body: JSON.stringify({
            type,
            userId,
            filters: filters || {}
          })
        }
      }).response;

      const data = await response.body.json() as any;
      return data.report;
    } catch (error) {
      console.error('Error generating report:', error);
      throw new Error('Failed to generate report');
    }
  }

  static async exportReport(reportId: string, format: 'json' | 'pdf'): Promise<string> {
    try {
      const response = await get({
        apiName: 'ai-job-matcher-api',
        path: `/reports/${reportId}/export`,
        options: {
          queryParams: { format }
        }
      }).response;

      const data = await response.body.json() as any;
      return data.downloadUrl;
    } catch (error) {
      console.error('Error exporting report:', error);
      throw new Error('Failed to export report');
    }
  }
}

// WebSocket Service for Real-time Interview
export class WebSocketService {
  private ws: WebSocket | null = null;
  private connectionId: string | null = null;
  private messageHandlers: Map<string, (data: any) => void> = new Map();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;

  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      try {
        const wsUrl = process.env.REACT_APP_WEBSOCKET_URL || 'wss://localhost:3001';
        console.log('Connecting to WebSocket:', wsUrl);
        
        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
          console.log('WebSocket connected');
          this.reconnectAttempts = 0;
          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            const message = JSON.parse(event.data);
            console.log('WebSocket message received:', message);
            
            // Handle connection ID from server
            if (message.type === 'connection' && message.connectionId) {
              this.connectionId = message.connectionId;
            }
            
            const handler = this.messageHandlers.get(message.type);
            if (handler) {
              handler(message.data);
            }
          } catch (error) {
            console.error('Error parsing WebSocket message:', error);
          }
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          reject(error);
        };

        this.ws.onclose = (event) => {
          console.log('WebSocket disconnected:', event.code, event.reason);
          this.ws = null;
          this.connectionId = null;
          
          // Attempt to reconnect if not a clean close
          if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
            this.attemptReconnect();
          }
        };
      } catch (error) {
        reject(error);
      }
    });
  }

  private attemptReconnect(): void {
    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
    
    console.log(`Attempting to reconnect (${this.reconnectAttempts}/${this.maxReconnectAttempts}) in ${delay}ms`);
    
    setTimeout(() => {
      this.connect().catch(error => {
        console.error('Reconnection failed:', error);
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
          console.error('Max reconnection attempts reached');
        }
      });
    }, delay);
  }

  disconnect(): void {
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect');
    }
  }

  sendMessage(type: string, data: any): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      const message = {
        action: type,
        data,
        connectionId: this.connectionId,
        timestamp: new Date().toISOString()
      };
      
      console.log('Sending WebSocket message:', message);
      this.ws.send(JSON.stringify(message));
    } else {
      throw new Error('WebSocket not connected');
    }
  }

  onMessage(type: string, handler: (data: any) => void): void {
    this.messageHandlers.set(type, handler);
  }

  removeMessageHandler(type: string): void {
    this.messageHandlers.delete(type);
  }

  isConnected(): boolean {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }

  getConnectionId(): string | null {
    return this.connectionId;
  }
}

// Utility functions
export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

export const validateFileType = (file: File, allowedTypes: string[]): boolean => {
  return allowedTypes.includes(file.type);
};

export const validateFileSize = (file: File, maxSizeInMB: number): boolean => {
  const maxSizeInBytes = maxSizeInMB * 1024 * 1024;
  return file.size <= maxSizeInBytes;
};

export const getFileExtension = (filename: string): string => {
  return filename.split('.').pop()?.toLowerCase() || '';
};

// Error handling and monitoring utilities
export class ErrorHandler {
  static logError(error: Error, context: string, additionalData?: any): void {
    console.error(`[${context}] Error:`, error.message, error.stack);
    
    if (additionalData) {
      console.error(`[${context}] Additional data:`, additionalData);
    }

    // Send error to CloudWatch (in production)
    if (process.env.NODE_ENV === 'production') {
      this.sendErrorToCloudWatch(error, context, additionalData);
    }
  }

  private static async sendErrorToCloudWatch(error: Error, context: string, additionalData?: any): Promise<void> {
    try {
      // This would integrate with CloudWatch Logs in production
      const errorData = {
        timestamp: new Date().toISOString(),
        context,
        error: {
          message: error.message,
          stack: error.stack,
          name: error.name
        },
        additionalData,
        userAgent: navigator.userAgent,
        url: window.location.href
      };

      // In a real implementation, this would use AWS SDK to send to CloudWatch
      console.log('Error data for CloudWatch:', errorData);
    } catch (cloudWatchError) {
      console.error('Failed to send error to CloudWatch:', cloudWatchError);
    }
  }

  static createErrorBoundary(component: string) {
    return (error: Error, errorInfo: any) => {
      this.logError(error, `ErrorBoundary-${component}`, errorInfo);
    };
  }
}

// Performance monitoring utilities
export class PerformanceMonitor {
  private static metrics: Map<string, number> = new Map();

  static startTimer(operation: string): void {
    this.metrics.set(operation, performance.now());
  }

  static endTimer(operation: string): number {
    const startTime = this.metrics.get(operation);
    if (!startTime) {
      console.warn(`No start time found for operation: ${operation}`);
      return 0;
    }

    const duration = performance.now() - startTime;
    this.metrics.delete(operation);

    console.log(`[Performance] ${operation}: ${duration.toFixed(2)}ms`);
    
    // Send to CloudWatch in production
    if (process.env.NODE_ENV === 'production') {
      this.sendMetricToCloudWatch(operation, duration);
    }

    return duration;
  }

  private static async sendMetricToCloudWatch(operation: string, duration: number): Promise<void> {
    try {
      // This would integrate with CloudWatch Metrics in production
      const metricData = {
        timestamp: new Date().toISOString(),
        metricName: `Frontend-${operation}`,
        value: duration,
        unit: 'Milliseconds',
        namespace: 'AiJobMatcher/Frontend'
      };

      console.log('Metric data for CloudWatch:', metricData);
    } catch (error) {
      console.error('Failed to send metric to CloudWatch:', error);
    }
  }
}

// Configuration management
export class ConfigManager {
  private static config: any = null;

  static getConfig() {
    if (!this.config) {
      this.config = {
        aws: {
          region: process.env.REACT_APP_AWS_REGION || 'us-east-1',
          userPoolId: process.env.REACT_APP_USER_POOL_ID || '',
          userPoolClientId: process.env.REACT_APP_USER_POOL_CLIENT_ID || '',
          identityPoolId: process.env.REACT_APP_IDENTITY_POOL_ID || '',
          apiUrl: process.env.REACT_APP_API_URL || '',
          websocketUrl: process.env.REACT_APP_WEBSOCKET_URL || '',
          resumesBucket: process.env.REACT_APP_RESUMES_BUCKET || '',
          reportsBucket: process.env.REACT_APP_REPORTS_BUCKET || '',
          cloudFrontUrl: process.env.REACT_APP_CLOUDFRONT_URL || ''
        },
        features: {
          enableAnalytics: process.env.REACT_APP_ENABLE_ANALYTICS === 'true',
          enableNotifications: process.env.REACT_APP_ENABLE_NOTIFICATIONS === 'true',
          debugMode: process.env.REACT_APP_DEBUG_MODE === 'true'
        },
        performance: {
          maxFileSizeMB: parseInt(process.env.REACT_APP_MAX_FILE_SIZE_MB || '10'),
          websocketTimeoutMs: parseInt(process.env.REACT_APP_WEBSOCKET_TIMEOUT_MS || '30000'),
          apiTimeoutMs: parseInt(process.env.REACT_APP_API_TIMEOUT_MS || '10000')
        }
      };
    }
    return this.config;
  }

  static validateConfig(): boolean {
    const config = this.getConfig();
    const required = [
      'aws.userPoolId',
      'aws.userPoolClientId',
      'aws.identityPoolId',
      'aws.apiUrl',
      'aws.websocketUrl',
      'aws.resumesBucket'
    ];

    for (const key of required) {
      const value = key.split('.').reduce((obj, k) => obj?.[k], config);
      if (!value) {
        console.error(`Missing required configuration: ${key}`);
        return false;
      }
    }

    return true;
  }
}

// Health check utilities
export class HealthChecker {
  static async checkAPIHealth(): Promise<boolean> {
    try {
      const config = ConfigManager.getConfig();
      const response = await fetch(`${config.aws.apiUrl}/health`, {
        method: 'GET'
      });
      return response.ok;
    } catch (error) {
      ErrorHandler.logError(error as Error, 'HealthChecker.checkAPIHealth');
      return false;
    }
  }

  static async checkWebSocketHealth(): Promise<boolean> {
    return new Promise((resolve) => {
      try {
        const config = ConfigManager.getConfig();
        const ws = new WebSocket(config.aws.websocketUrl);
        
        const timeout = setTimeout(() => {
          ws.close();
          resolve(false);
        }, 5000);

        ws.onopen = () => {
          clearTimeout(timeout);
          ws.close();
          resolve(true);
        };

        ws.onerror = () => {
          clearTimeout(timeout);
          resolve(false);
        };
      } catch (error) {
        ErrorHandler.logError(error as Error, 'HealthChecker.checkWebSocketHealth');
        resolve(false);
      }
    });
  }

  static async performHealthCheck(): Promise<{api: boolean, websocket: boolean}> {
    const [apiHealth, websocketHealth] = await Promise.all([
      this.checkAPIHealth(),
      this.checkWebSocketHealth()
    ]);

    return {
      api: apiHealth,
      websocket: websocketHealth
    };
  }
}