import React, { useEffect, useState } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Authenticator } from '@aws-amplify/ui-react';
import { getCurrentUser } from 'aws-amplify/auth';
import '@aws-amplify/ui-react/styles.css';
import './App.css';

// Import components
import Dashboard from './components/Dashboard';
import JobSearch from './components/JobSearch';
import ResumeUpload from './components/ResumeUpload';
import Recommendations from './components/Recommendations';
import Interview from './components/Interview';
import Reports from './components/Reports';
import Navigation from './components/Navigation';

// AWS SDK imports for S3 and API integration (imported for future use)
// import { uploadData, downloadData } from 'aws-amplify/storage';
// import { get, post } from 'aws-amplify/api';

// Check if we're in development mode and should bypass authentication
const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
  process.env.REACT_APP_BYPASS_AUTH === 'true';

// Mock user for development
const mockUser = {
  username: 'dev-user',
  userId: 'dev-user-123',
  attributes: {
    email: 'dev@example.com',
    name: 'Development User'
  }
};

function App() {
  const [user, setUser] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isDevelopmentMode) {
      // Skip authentication in development mode
      console.log('Development mode: Bypassing authentication');
      setUser(mockUser);
      setLoading(false);
    } else {
      checkAuthState();
    }
  }, []);

  const checkAuthState = async () => {
    try {
      const currentUser = await getCurrentUser();
      setUser(currentUser);
    } catch (error) {
      console.log('No authenticated user');
    } finally {
      setLoading(false);
    }
  };

  const mockSignOut = () => {
    console.log('Mock sign out in development mode');
    // In development, just reload the page
    window.location.reload();
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading AI Job Matcher...</p>
      </div>
    );
  }

  // Development mode: bypass authentication
  if (isDevelopmentMode) {
    return (
      <Router>
        <div className="App">
          <Navigation user={mockUser} signOut={mockSignOut} />
          <main className="main-content">
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/job-search" element={<JobSearch />} />
              <Route path="/resume-upload" element={<ResumeUpload />} />
              <Route path="/recommendations" element={<Recommendations />} />
              <Route path="/interview" element={<Interview />} />
              <Route path="/reports" element={<Reports />} />
            </Routes>
          </main>
        </div>
      </Router>
    );
  }

  // Production mode: use AWS Amplify authentication
  return (
    <Authenticator>
      {({ signOut, user: authUser }) => (
        <Router>
          <div className="App">
            <Navigation user={authUser || user} signOut={signOut || (() => {})} />
            <main className="main-content">
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/job-search" element={<JobSearch />} />
                <Route path="/resume-upload" element={<ResumeUpload />} />
                <Route path="/recommendations" element={<Recommendations />} />
                <Route path="/interview" element={<Interview />} />
                <Route path="/reports" element={<Reports />} />
              </Routes>
            </main>
          </div>
        </Router>
      )}
    </Authenticator>
  );
}

export default App;