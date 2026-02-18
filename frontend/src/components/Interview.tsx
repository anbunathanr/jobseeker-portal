import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { getCurrentUser } from 'aws-amplify/auth';
import { APIService, WebSocketService, InterviewSession, Question, Response } from '../utils/awsServices';

interface InterviewConfig {
  interviewType: 'technical' | 'behavioral' | 'mixed';
  roleType: 'software-engineer' | 'data-scientist' | 'product-manager' | 'devops' | 'ui-ux' | 'marketing-sales';
  jobId?: string;
}

// Mock interview session generator for development mode
const generateMockInterviewSession = (config: InterviewConfig): InterviewSession => {
  const technicalQuestions: Question[] = [
    {
      id: 'tech-1',
      text: 'Explain the difference between synchronous and asynchronous programming. Provide examples of when you would use each approach.',
      type: 'technical',
      difficulty: 'medium'
    },
    {
      id: 'tech-2',
      text: 'Design a simple REST API for a todo application. What endpoints would you create and what HTTP methods would you use?',
      type: 'technical',
      difficulty: 'medium'
    },
    {
      id: 'tech-3',
      text: 'How would you optimize a slow database query? Walk me through your debugging process.',
      type: 'technical',
      difficulty: 'hard'
    }
  ];

  const behavioralQuestions: Question[] = [
    {
      id: 'behav-1',
      text: 'Tell me about a time when you had to work with a difficult team member. How did you handle the situation?',
      type: 'behavioral',
      difficulty: 'medium'
    },
    {
      id: 'behav-2',
      text: 'Describe a project where you had to learn a new technology quickly. What was your approach?',
      type: 'behavioral',
      difficulty: 'easy'
    },
    {
      id: 'behav-3',
      text: 'Give me an example of a time when you had to make a decision with incomplete information. What was the outcome?',
      type: 'behavioral',
      difficulty: 'medium'
    }
  ];

  const roleSpecificQuestions: { [key: string]: Question[] } = {
    'data-scientist': [
      {
        id: 'ds-1',
        text: 'Explain the bias-variance tradeoff in machine learning. How do you identify and address high bias vs high variance?',
        type: 'technical',
        difficulty: 'hard'
      }
    ],
    'product-manager': [
      {
        id: 'pm-1',
        text: 'How would you prioritize features for a product roadmap when you have limited engineering resources?',
        type: 'behavioral',
        difficulty: 'medium'
      }
    ]
  };

  let questions: Question[] = [];
  
  if (config.interviewType === 'technical') {
    questions = [...technicalQuestions];
  } else if (config.interviewType === 'behavioral') {
    questions = [...behavioralQuestions];
  } else {
    questions = [...technicalQuestions.slice(0, 2), ...behavioralQuestions.slice(0, 2)];
  }

  // Add role-specific questions
  if (roleSpecificQuestions[config.roleType]) {
    questions.push(...roleSpecificQuestions[config.roleType]);
  }

  return {
    session_id: `mock-session-${Date.now()}`,
    user_id: 'dev-user-123',
    job_id: config.jobId || 'general',
    interview_type: config.interviewType,
    role_type: config.roleType,
    questions: questions.slice(0, 5), // Limit to 5 questions
    responses: [],
    overall_score: 0,
    feedback: {
      overall_score: 0,
      strengths: [],
      improvement_areas: [],
      recommendations: []
    },
    session_timestamp: new Date().toISOString()
  };
};

const Interview: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [config, setConfig] = useState<InterviewConfig>({
    interviewType: 'technical',
    roleType: 'software-engineer',
    jobId: searchParams.get('jobId') || undefined
  });
  
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [currentQuestion, setCurrentQuestion] = useState<Question | null>(null);
  const [currentAnswer, setCurrentAnswer] = useState('');
  const [responses, setResponses] = useState<Response[]>([]);
  const [isActive, setIsActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [timeRemaining, setTimeRemaining] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  
  const wsRef = useRef<WebSocketService | null>(null);
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.disconnect();
      }
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (timeRemaining > 0 && isActive) {
      timerRef.current = setTimeout(() => {
        setTimeRemaining(prev => prev - 1);
      }, 1000);
    } else if (timeRemaining === 0 && isActive && currentQuestion) {
      handleTimeUp();
    }
    
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, [timeRemaining, isActive]);

  const startInterview = async () => {
    try {
      setLoading(true);
      setError(null);

      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let newSession: InterviewSession;

      if (isDevelopmentMode) {
        // Mock interview session in development mode
        await new Promise(resolve => setTimeout(resolve, 1000)); // Simulate API delay
        
        newSession = generateMockInterviewSession(config);
      } else {
        // Production mode: use real AWS calls
        newSession = await APIService.startInterviewSession(
          config.jobId || 'general',
          config.interviewType,
          config.roleType
        );
      }
      
      setSession(newSession);
      setIsActive(true);
      
      if (!isDevelopmentMode) {
        // Initialize WebSocket connection only in production
        wsRef.current = new WebSocketService();
        await wsRef.current.connect();
        
        // Set up message handlers
        wsRef.current.onMessage('question', (data) => {
          setCurrentQuestion(data.question);
          setTimeRemaining(data.timeLimit || 300); // 5 minutes default
        });
        
        wsRef.current.onMessage('feedback', (data) => {
          const newResponse: Response = {
            question_id: currentQuestion?.id || '',
            answer: currentAnswer,
            score: data.score,
            feedback: data.feedback
          };
          setResponses(prev => [...prev, newResponse]);
        });
      }

      // Start with first question
      if (newSession.questions.length > 0) {
        setCurrentQuestion(newSession.questions[0]);
        setTimeRemaining(300); // 5 minutes per question
      }

    } catch (error) {
      console.error('Error starting interview:', error);
      setError('Failed to start interview. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const submitAnswer = async () => {
    if (!session || !currentQuestion || !currentAnswer.trim()) {
      return;
    }

    try {
      setLoading(true);
      
      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let response: Response;

      if (isDevelopmentMode) {
        // Mock response in development mode
        await new Promise(resolve => setTimeout(resolve, 1000)); // Simulate API delay
        
        // Generate mock feedback based on answer length and content
        const answerLength = currentAnswer.trim().length;
        const score = Math.min(0.9, Math.max(0.3, (answerLength / 200) + Math.random() * 0.3));
        
        const feedbackMessages = [
          "Good technical explanation with clear examples.",
          "Well-structured answer that demonstrates understanding.",
          "Could benefit from more specific examples or details.",
          "Strong problem-solving approach shown in your response.",
          "Consider discussing potential edge cases or alternatives."
        ];
        
        response = {
          question_id: currentQuestion.id,
          answer: currentAnswer,
          score: score,
          feedback: feedbackMessages[Math.floor(Math.random() * feedbackMessages.length)]
        };
      } else {
        // Production mode: use real AWS calls
        response = await APIService.submitInterviewResponse(
          session.session_id,
          currentQuestion.id,
          currentAnswer
        );
      }
      
      setResponses(prev => [...prev, response]);
      setCurrentAnswer('');
      
      // Move to next question
      const nextIndex = questionIndex + 1;
      if (nextIndex < session.questions.length) {
        setQuestionIndex(nextIndex);
        setCurrentQuestion(session.questions[nextIndex]);
        setTimeRemaining(300);
      } else {
        // Interview complete
        await endInterview();
      }
      
    } catch (error) {
      console.error('Error submitting answer:', error);
      setError('Failed to submit answer. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleTimeUp = async () => {
    if (currentAnswer.trim()) {
      await submitAnswer();
    } else {
      // Skip question if no answer
      const nextIndex = questionIndex + 1;
      if (nextIndex < (session?.questions.length || 0)) {
        setQuestionIndex(nextIndex);
        setCurrentQuestion(session!.questions[nextIndex]);
        setTimeRemaining(300);
      } else {
        await endInterview();
      }
    }
  };

  const endInterview = async () => {
    try {
      setIsActive(false);
      
      if (wsRef.current) {
        wsRef.current.disconnect();
      }
      
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
      
      // Navigate to reports to show results
      if (session) {
        navigate(`/reports?sessionId=${session.session_id}`);
      }
      
    } catch (error) {
      console.error('Error ending interview:', error);
      setError('Error ending interview');
    }
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const getProgressPercentage = () => {
    if (!session) return 0;
    return Math.round(((questionIndex + 1) / session.questions.length) * 100);
  };

  const getRoleDisplayName = (role: string) => {
    const roleNames = {
      'software-engineer': 'Software Engineer',
      'data-scientist': 'Data Scientist',
      'product-manager': 'Product Manager',
      'devops': 'DevOps Engineer',
      'ui-ux': 'UI/UX Designer',
      'marketing-sales': 'Marketing & Sales'
    };
    return roleNames[role as keyof typeof roleNames] || role;
  };

  if (loading && !isActive) {
    return (
      <div className="component-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Starting your interview session...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="component-container">
      <h1>Interview Simulation</h1>
      
      {!isActive ? (
        <>
          {/* Configuration Section */}
          <div className="card">
            <h3>Interview Configuration</h3>
            {config.jobId && (
              <div className="alert alert-info" style={{ marginBottom: '1rem' }}>
                This interview is tailored for Job ID: {config.jobId}
              </div>
            )}
            
            <div className="grid grid-2">
              <div className="form-group">
                <label htmlFor="interviewType">Interview Type</label>
                <select
                  id="interviewType"
                  className="form-control"
                  value={config.interviewType}
                  onChange={(e) => setConfig(prev => ({ 
                    ...prev, 
                    interviewType: e.target.value as InterviewConfig['interviewType']
                  }))}
                >
                  <option value="technical">Technical Interview</option>
                  <option value="behavioral">Behavioral Interview</option>
                  <option value="mixed">Mixed Interview</option>
                </select>
                <small style={{ color: '#666' }}>
                  Technical: Coding and problem-solving questions
                </small>
              </div>
              
              <div className="form-group">
                <label htmlFor="roleType">Target Role</label>
                <select
                  id="roleType"
                  className="form-control"
                  value={config.roleType}
                  onChange={(e) => setConfig(prev => ({ 
                    ...prev, 
                    roleType: e.target.value as InterviewConfig['roleType']
                  }))}
                >
                  <option value="software-engineer">Software Engineer</option>
                  <option value="data-scientist">Data Scientist</option>
                  <option value="product-manager">Product Manager</option>
                  <option value="devops">DevOps Engineer</option>
                  <option value="ui-ux">UI/UX Designer</option>
                  <option value="marketing-sales">Marketing & Sales</option>
                </select>
                <small style={{ color: '#666' }}>
                  Questions will be tailored to this role
                </small>
              </div>
            </div>
            
            <button 
              className="button" 
              onClick={startInterview}
              style={{ width: '100%', marginTop: '1rem' }}
              disabled={loading}
            >
              {loading ? 'Starting Interview...' : 'Start Interview'}
            </button>
          </div>
          
          {/* Features Section */}
          <div className="card">
            <h3>Interview Features</h3>
            <div className="grid grid-2">
              <div>
                <h4 style={{ color: '#007bff', marginBottom: '0.5rem' }}>🤖 AI-Powered Questions</h4>
                <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
                  <li>Personalized questions based on your resume</li>
                  <li>Role-specific scenarios and challenges</li>
                  <li>Adaptive difficulty based on your responses</li>
                </ul>
              </div>
              <div>
                <h4 style={{ color: '#28a745', marginBottom: '0.5rem' }}>📊 Real-time Feedback</h4>
                <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
                  <li>Instant scoring and feedback on answers</li>
                  <li>Detailed performance analytics</li>
                  <li>Improvement suggestions and tips</li>
                </ul>
              </div>
            </div>
          </div>

          {/* Tips Section */}
          <div className="card">
            <h3>Interview Tips</h3>
            <div className="grid grid-3">
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🎯</div>
                <h4 style={{ marginBottom: '0.5rem' }}>Be Specific</h4>
                <p style={{ color: '#666', fontSize: '0.9rem' }}>
                  Use concrete examples and quantify your achievements when possible
                </p>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>⏰</div>
                <h4 style={{ marginBottom: '0.5rem' }}>Manage Time</h4>
                <p style={{ color: '#666', fontSize: '0.9rem' }}>
                  Each question has a time limit. Practice concise, structured answers
                </p>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>💭</div>
                <h4 style={{ marginBottom: '0.5rem' }}>Think Aloud</h4>
                <p style={{ color: '#666', fontSize: '0.9rem' }}>
                  Explain your thought process, especially for technical questions
                </p>
              </div>
            </div>
          </div>
        </>
      ) : (
        /* Active Interview Interface */
        <div>
          {/* Interview Header */}
          <div className="card">
            <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
              <div>
                <h3 style={{ margin: 0 }}>
                  {config.interviewType.charAt(0).toUpperCase() + config.interviewType.slice(1)} Interview
                </h3>
                <p style={{ margin: 0, color: '#666' }}>
                  {getRoleDisplayName(config.roleType)} • Question {questionIndex + 1} of {session?.questions.length || 0}
                </p>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ 
                  fontSize: '1.5rem', 
                  fontWeight: 'bold',
                  color: timeRemaining < 60 ? '#dc3545' : '#007bff'
                }}>
                  {formatTime(timeRemaining)}
                </div>
                <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>Time Remaining</p>
              </div>
            </div>
            
            {/* Progress Bar */}
            <div className="progress-bar">
              <div 
                className="progress-fill" 
                style={{ width: `${getProgressPercentage()}%` }}
              ></div>
            </div>
            <p style={{ margin: '0.5rem 0 0 0', fontSize: '0.9rem', color: '#666', textAlign: 'center' }}>
              Progress: {getProgressPercentage()}% Complete
            </p>
          </div>

          {/* Current Question */}
          {currentQuestion && (
            <div className="card">
              <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
                <h3 style={{ margin: 0 }}>Question {questionIndex + 1}</h3>
                <span style={{
                  backgroundColor: currentQuestion.type === 'technical' ? '#007bff' : '#28a745',
                  color: 'white',
                  padding: '0.25rem 0.5rem',
                  borderRadius: '12px',
                  fontSize: '0.8rem',
                  textTransform: 'capitalize'
                }}>
                  {currentQuestion.type} • {currentQuestion.difficulty}
                </span>
              </div>
              
              <div style={{ 
                backgroundColor: '#f8f9fa', 
                padding: '1.5rem', 
                borderRadius: '8px',
                marginBottom: '1.5rem',
                borderLeft: '4px solid #007bff'
              }}>
                <p style={{ 
                  margin: 0, 
                  fontSize: '1.1rem', 
                  lineHeight: '1.6',
                  color: '#333'
                }}>
                  {currentQuestion.text}
                </p>
              </div>

              {/* Answer Input */}
              <div className="form-group">
                <label htmlFor="answer">Your Answer</label>
                <textarea
                  id="answer"
                  className="form-control"
                  value={currentAnswer}
                  onChange={(e) => setCurrentAnswer(e.target.value)}
                  placeholder="Type your answer here... Be specific and provide examples when possible."
                  rows={8}
                  style={{ resize: 'vertical' }}
                />
                <small style={{ color: '#666' }}>
                  Characters: {currentAnswer.length} • 
                  Words: {currentAnswer.trim().split(/\s+/).filter(word => word.length > 0).length}
                </small>
              </div>

              {/* Action Buttons */}
              <div className="flex gap-1">
                <button
                  className="button"
                  onClick={submitAnswer}
                  disabled={loading || !currentAnswer.trim()}
                  style={{ flex: 1 }}
                >
                  {loading ? 'Submitting...' : 'Submit Answer'}
                </button>
                <button
                  className="button button-secondary"
                  onClick={handleTimeUp}
                  disabled={loading}
                >
                  Skip Question
                </button>
                <button
                  className="button button-danger"
                  onClick={endInterview}
                  disabled={loading}
                >
                  End Interview
                </button>
              </div>
            </div>
          )}

          {/* Previous Responses */}
          {responses.length > 0 && (
            <div className="card">
              <h3>Previous Responses</h3>
              <div className="grid">
                {responses.map((response, index) => (
                  <div key={index} className="card" style={{ margin: 0 }}>
                    <div className="flex justify-between align-center" style={{ marginBottom: '0.5rem' }}>
                      <h5 style={{ margin: 0 }}>Question {index + 1}</h5>
                      <div style={{
                        backgroundColor: response.score >= 0.8 ? '#28a745' : 
                                       response.score >= 0.6 ? '#007bff' : 
                                       response.score >= 0.4 ? '#ffc107' : '#dc3545',
                        color: 'white',
                        padding: '0.25rem 0.5rem',
                        borderRadius: '12px',
                        fontSize: '0.8rem'
                      }}>
                        Score: {Math.round(response.score * 100)}%
                      </div>
                    </div>
                    <p style={{ 
                      margin: '0 0 0.5rem 0', 
                      fontSize: '0.9rem',
                      color: '#666',
                      fontStyle: 'italic'
                    }}>
                      {response.feedback}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}
    </div>
  );
};

export default Interview;