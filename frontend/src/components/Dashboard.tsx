import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCurrentUser } from 'aws-amplify/auth';
// import { APIService } from '../utils/awsServices'; // For future use

interface DashboardStats {
  jobsMatched: number;
  interviewsCompleted: number;
  reportsGenerated: number;
  lastActivity: string;
}

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const [stats, setStats] = useState<DashboardStats>({
    jobsMatched: 0,
    interviewsCompleted: 0,
    reportsGenerated: 0,
    lastActivity: 'Never'
  });
  const [user, setUser] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';
      
      if (isDevelopmentMode) {
        // Use mock data in development mode
        setUser({ username: 'dev-user', userId: 'dev-user-123' });
        setStats({
          jobsMatched: 5,
          interviewsCompleted: 2,
          reportsGenerated: 1,
          lastActivity: 'Today'
        });
      } else {
        // Production mode: use real AWS calls
        const currentUser = await getCurrentUser();
        setUser(currentUser);
        
        // Load user statistics (would come from API)
        // For now, using placeholder data
        setStats({
          jobsMatched: 0,
          interviewsCompleted: 0,
          reportsGenerated: 0,
          lastActivity: 'Never'
        });
      }
    } catch (error) {
      console.error('Error loading dashboard data:', error);
      // Fallback to mock data if AWS fails
      setUser({ username: 'guest-user', userId: 'guest-123' });
      setStats({
        jobsMatched: 0,
        interviewsCompleted: 0,
        reportsGenerated: 0,
        lastActivity: 'Never'
      });
    } finally {
      setLoading(false);
    }
  };

  const handleQuickAction = (action: string) => {
    switch (action) {
      case 'upload':
        navigate('/resume-upload');
        break;
      case 'search':
        navigate('/job-search');
        break;
      case 'interview':
        navigate('/interview');
        break;
      case 'recommendations':
        navigate('/recommendations');
        break;
      default:
        break;
    }
  };

  if (loading) {
    return (
      <div className="component-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading dashboard...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="component-container">
      <h1>Dashboard</h1>
      
      {/* Welcome Section */}
      <div className="card">
        <h3>Welcome back, {user?.username || 'User'}!</h3>
        <p>
          Your intelligent job matching platform with integrated interview preparation.
          Get started by uploading your resume or searching for jobs.
        </p>
        <div className="flex gap-1" style={{ marginTop: '1rem', flexWrap: 'wrap' }}>
          <button 
            className="button" 
            onClick={() => handleQuickAction('upload')}
          >
            Upload Resume
          </button>
          <button 
            className="button button-secondary" 
            onClick={() => handleQuickAction('search')}
          >
            Search Jobs
          </button>
          <button 
            className="button button-success" 
            onClick={() => handleQuickAction('interview')}
          >
            Practice Interview
          </button>
          <button 
            className="button" 
            onClick={() => handleQuickAction('recommendations')}
          >
            View Recommendations
          </button>
        </div>
      </div>
      
      {/* Statistics Section */}
      <div className="card">
        <h3>Your Progress</h3>
        <div className="grid grid-3">
          <div className="card" style={{ textAlign: 'center', margin: 0 }}>
            <h4 style={{ color: '#007bff', marginBottom: '0.5rem', fontWeight: '600' }}>Jobs Matched</h4>
            <p style={{ fontSize: '2.5rem', fontWeight: 'bold', margin: 0, color: '#ffffff' }}>
              {stats.jobsMatched}
            </p>
            <p style={{ color: '#e0e0e0', fontSize: '0.9rem', fontWeight: '500' }}>Total matches found</p>
          </div>
          <div className="card" style={{ textAlign: 'center', margin: 0 }}>
            <h4 style={{ color: '#28a745', marginBottom: '0.5rem', fontWeight: '600' }}>Interviews Completed</h4>
            <p style={{ fontSize: '2.5rem', fontWeight: 'bold', margin: 0, color: '#ffffff' }}>
              {stats.interviewsCompleted}
            </p>
            <p style={{ color: '#e0e0e0', fontSize: '0.9rem', fontWeight: '500' }}>Practice sessions</p>
          </div>
          <div className="card" style={{ textAlign: 'center', margin: 0 }}>
            <h4 style={{ color: '#dc3545', marginBottom: '0.5rem', fontWeight: '600' }}>Reports Generated</h4>
            <p style={{ fontSize: '2.5rem', fontWeight: 'bold', margin: 0, color: '#ffffff' }}>
              {stats.reportsGenerated}
            </p>
            <p style={{ color: '#e0e0e0', fontSize: '0.9rem', fontWeight: '500' }}>Performance reports</p>
          </div>
        </div>
      </div>

      {/* Recent Activity Section */}
      <div className="card">
        <h3>Recent Activity</h3>
        <div style={{ padding: '1rem', backgroundColor: '#4d4d4d', borderRadius: '4px' }}>
          <p style={{ color: '#ffffff', textAlign: 'center', margin: 0, fontWeight: '500' }}>
            Last activity: {stats.lastActivity}
          </p>
          <p style={{ color: '#e0e0e0', textAlign: 'center', margin: '0.5rem 0 0 0', fontSize: '0.9rem' }}>
            Start by uploading your resume to see personalized job recommendations
          </p>
        </div>
      </div>

      {/* Quick Tips Section */}
      <div className="card">
        <h3>Getting Started Tips</h3>
        <div className="grid grid-2">
          <div>
            <h4 style={{ color: '#007bff', marginBottom: '0.5rem', fontWeight: '600' }}>📄 Upload Your Resume</h4>
            <p style={{ fontSize: '0.9rem', color: '#e0e0e0' }}>
              Upload your resume in PDF or DOCX format to get AI-powered job matching and personalized recommendations.
            </p>
          </div>
          <div>
            <h4 style={{ color: '#28a745', marginBottom: '0.5rem', fontWeight: '600' }}>🎯 Practice Interviews</h4>
            <p style={{ fontSize: '0.9rem', color: '#e0e0e0' }}>
              Use our AI interview simulator to practice for different roles and get instant feedback on your responses.
            </p>
          </div>
          <div>
            <h4 style={{ color: '#dc3545', marginBottom: '0.5rem', fontWeight: '600' }}>📊 Track Progress</h4>
            <p style={{ fontSize: '0.9rem', color: '#e0e0e0' }}>
              Generate detailed reports to track your job search progress and interview performance over time.
            </p>
          </div>
          <div>
            <h4 style={{ color: '#6c757d', marginBottom: '0.5rem', fontWeight: '600' }}>🔍 Smart Job Search</h4>
            <p style={{ fontSize: '0.9rem', color: '#e0e0e0' }}>
              Search across multiple job platforms with AI-powered filtering and get real-time job recommendations.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;