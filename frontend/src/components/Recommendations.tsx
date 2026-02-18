import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCurrentUser } from 'aws-amplify/auth';
import { APIService, JobRecommendation, S3Service } from '../utils/awsServices';

interface RecommendationFilters {
  jobType: string;
  remoteOption: string;
  salaryRange: string;
  location: string;
  experienceLevel: string;
}

// Mock recommendations generator for development mode
const generateMockRecommendations = (): JobRecommendation[] => {
  const jobTitles = [
    'Senior Software Engineer',
    'Full Stack Developer',
    'Frontend Developer',
    'Backend Engineer',
    'Data Scientist',
    'Product Manager',
    'DevOps Engineer',
    'UI/UX Designer'
  ];

  const companies = ['Google', 'Microsoft', 'Amazon', 'Apple', 'Meta', 'Netflix', 'Spotify', 'Stripe'];
  
  const recommendations: JobRecommendation[] = [];
  
  for (let i = 0; i < 8; i++) {
    const jobTitle = jobTitles[i];
    const company = companies[i];
    const compatibilityScore = Math.random() * 0.4 + 0.6; // 60-100%
    const strength = compatibilityScore > 0.8 ? 'high' : compatibilityScore > 0.6 ? 'medium' : 'low';
    
    const skillMatches = jobTitle.includes('Data') 
      ? ['Python', 'SQL', 'Machine Learning', 'Statistics']
      : jobTitle.includes('Frontend')
      ? ['React', 'JavaScript', 'HTML/CSS', 'TypeScript']
      : jobTitle.includes('Backend')
      ? ['Node.js', 'Python', 'Databases', 'API Design']
      : ['JavaScript', 'React', 'Problem Solving', 'Git'];
    
    const skillGaps = jobTitle.includes('Senior')
      ? ['Leadership', 'System Design', 'Mentoring']
      : jobTitle.includes('Data')
      ? ['TensorFlow', 'Deep Learning', 'Big Data']
      : ['Docker', 'AWS', 'Testing'];
    
    recommendations.push({
      job_id: `job-${company.toLowerCase()}-${i}`,
      compatibility_score: compatibilityScore,
      reasoning: `Strong match based on your ${skillMatches[0]} and ${skillMatches[1]} experience. ${company} is looking for someone with your background in ${jobTitle.toLowerCase()} roles. Your skills align well with their tech stack and company culture.`,
      skill_matches: skillMatches,
      skill_gaps: skillGaps,
      recommendation_strength: strength,
      application_priority: i + 1
    });
  }
  
  return recommendations.sort((a, b) => b.compatibility_score - a.compatibility_score);
};

const Recommendations: React.FC = () => {
  const navigate = useNavigate();
  const [recommendations, setRecommendations] = useState<JobRecommendation[]>([]);
  const [filteredRecommendations, setFilteredRecommendations] = useState<JobRecommendation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [user, setUser] = useState<any>(null);
  const [filters, setFilters] = useState<RecommendationFilters>({
    jobType: 'all',
    remoteOption: 'all',
    salaryRange: 'all',
    location: 'all',
    experienceLevel: 'all'
  });

  useEffect(() => {
    loadRecommendations();
  }, []);

  useEffect(() => {
    applyFilters();
  }, [recommendations, filters]);

  const loadRecommendations = async () => {
    try {
      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let currentUser: any;
      let userRecommendations: JobRecommendation[];

      if (isDevelopmentMode) {
        // Mock user and recommendations in development mode
        currentUser = { userId: 'dev-user-123', username: 'dev-user' };
        await new Promise(resolve => setTimeout(resolve, 1000)); // Simulate API delay
        
        userRecommendations = generateMockRecommendations();
      } else {
        // Production mode: use real AWS calls
        currentUser = await getCurrentUser();
        userRecommendations = await APIService.getJobRecommendations(currentUser.userId, filters);
      }
      
      setUser(currentUser);
      setRecommendations(userRecommendations);
      
      if (userRecommendations.length === 0) {
        setError('No job recommendations found. Please upload your resume first to get personalized recommendations.');
      }
    } catch (error) {
      console.error('Error loading recommendations:', error);
      setError('Failed to load job recommendations. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const applyFilters = () => {
    let filtered = [...recommendations];

    // Apply filters (this would typically be done server-side)
    if (filters.jobType !== 'all') {
      // Filter logic would be implemented based on job data
    }

    setFilteredRecommendations(filtered);
  };

  const getCompatibilityColor = (score: number) => {
    if (score >= 0.8) return '#28a745';
    if (score >= 0.6) return '#007bff';
    if (score >= 0.4) return '#ffc107';
    return '#dc3545';
  };

  const getRecommendationStrengthBadge = (strength: string) => {
    const colors = {
      high: '#28a745',
      medium: '#007bff',
      low: '#6c757d'
    };
    return colors[strength as keyof typeof colors] || '#6c757d';
  };

  const handleStartInterview = (jobId: string) => {
    navigate(`/interview?jobId=${jobId}`);
  };

  const handleExportRecommendations = async () => {
    try {
      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      if (isDevelopmentMode) {
        // Mock export in development mode
        const data = {
          recommendations: filteredRecommendations,
          exportDate: new Date().toISOString(),
          user: user?.username || 'dev-user'
        };
        
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `job-recommendations-${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } else {
        // Production mode: use real AWS calls
        const reportUrl = await APIService.exportReport('recommendations', 'json');
        window.open(reportUrl, '_blank');
      }
    } catch (error) {
      console.error('Export error:', error);
      setError('Failed to export recommendations');
    }
  };

  if (loading) {
    return (
      <div className="component-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading your personalized job recommendations...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="component-container">
      <h1>Job Recommendations</h1>
      
      {/* Header Section */}
      <div className="card">
        <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
          <div>
            <h3>AI-Powered Job Matches</h3>
            <p style={{ margin: 0, color: '#666' }}>
              Personalized recommendations based on your resume analysis and preferences
            </p>
          </div>
          {recommendations.length > 0 && (
            <button 
              className="button button-secondary"
              onClick={handleExportRecommendations}
            >
              Export Recommendations
            </button>
          )}
        </div>
        
        {recommendations.length > 0 && (
          <div className="grid grid-4">
            <div style={{ textAlign: 'center' }}>
              <h4 style={{ color: '#28a745', margin: '0 0 0.25rem 0' }}>
                {filteredRecommendations.filter(r => r.recommendation_strength === 'high').length}
              </h4>
              <p style={{ margin: 0, fontSize: '0.9rem', color: '#666' }}>High Match</p>
            </div>
            <div style={{ textAlign: 'center' }}>
              <h4 style={{ color: '#007bff', margin: '0 0 0.25rem 0' }}>
                {filteredRecommendations.filter(r => r.recommendation_strength === 'medium').length}
              </h4>
              <p style={{ margin: 0, fontSize: '0.9rem', color: '#666' }}>Medium Match</p>
            </div>
            <div style={{ textAlign: 'center' }}>
              <h4 style={{ color: '#6c757d', margin: '0 0 0.25rem 0' }}>
                {filteredRecommendations.filter(r => r.recommendation_strength === 'low').length}
              </h4>
              <p style={{ margin: 0, fontSize: '0.9rem', color: '#666' }}>Low Match</p>
            </div>
            <div style={{ textAlign: 'center' }}>
              <h4 style={{ color: '#333', margin: '0 0 0.25rem 0' }}>
                {Math.round(filteredRecommendations.reduce((sum, r) => sum + r.compatibility_score, 0) / filteredRecommendations.length * 100) || 0}%
              </h4>
              <p style={{ margin: 0, fontSize: '0.9rem', color: '#666' }}>Avg. Match</p>
            </div>
          </div>
        )}
      </div>

      {/* Filters */}
      {recommendations.length > 0 && (
        <div className="card">
          <h3>Filter Recommendations</h3>
          <div className="grid grid-4">
            <div className="form-group">
              <label htmlFor="jobType">Job Type</label>
              <select
                id="jobType"
                className="form-control"
                value={filters.jobType}
                onChange={(e) => setFilters(prev => ({ ...prev, jobType: e.target.value }))}
              >
                <option value="all">All Types</option>
                <option value="full-time">Full-time</option>
                <option value="part-time">Part-time</option>
                <option value="contract">Contract</option>
                <option value="internship">Internship</option>
              </select>
            </div>
            
            <div className="form-group">
              <label htmlFor="remoteOption">Remote Option</label>
              <select
                id="remoteOption"
                className="form-control"
                value={filters.remoteOption}
                onChange={(e) => setFilters(prev => ({ ...prev, remoteOption: e.target.value }))}
              >
                <option value="all">All Options</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-site</option>
              </select>
            </div>
            
            <div className="form-group">
              <label htmlFor="salaryRange">Salary Range</label>
              <select
                id="salaryRange"
                className="form-control"
                value={filters.salaryRange}
                onChange={(e) => setFilters(prev => ({ ...prev, salaryRange: e.target.value }))}
              >
                <option value="all">All Ranges</option>
                <option value="0-50k">Under $50k</option>
                <option value="50k-75k">$50k - $75k</option>
                <option value="75k-100k">$75k - $100k</option>
                <option value="100k-150k">$100k - $150k</option>
                <option value="150k+">$150k+</option>
              </select>
            </div>
            
            <div className="form-group">
              <label htmlFor="experienceLevel">Experience Level</label>
              <select
                id="experienceLevel"
                className="form-control"
                value={filters.experienceLevel}
                onChange={(e) => setFilters(prev => ({ ...prev, experienceLevel: e.target.value }))}
              >
                <option value="all">All Levels</option>
                <option value="entry">Entry Level</option>
                <option value="mid">Mid Level</option>
                <option value="senior">Senior Level</option>
                <option value="lead">Lead/Principal</option>
              </select>
            </div>
          </div>
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className="alert alert-error">
          {error}
          {error.includes('upload your resume') && (
            <div style={{ marginTop: '1rem' }}>
              <button 
                className="button"
                onClick={() => navigate('/resume-upload')}
              >
                Upload Resume
              </button>
            </div>
          )}
        </div>
      )}

      {/* Recommendations List */}
      {filteredRecommendations.length > 0 && (
        <div className="card">
          <h3>Your Recommendations ({filteredRecommendations.length})</h3>
          <div className="grid">
            {filteredRecommendations
              .sort((a, b) => b.compatibility_score - a.compatibility_score)
              .map((recommendation) => (
                <div key={recommendation.job_id} className="card" style={{ margin: 0 }}>
                  {/* Compatibility Score Header */}
                  <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
                    <div className="flex align-center gap-1">
                      <div
                        style={{
                          width: '60px',
                          height: '60px',
                          borderRadius: '50%',
                          backgroundColor: getCompatibilityColor(recommendation.compatibility_score),
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          color: 'white',
                          fontWeight: 'bold',
                          fontSize: '1.1rem'
                        }}
                      >
                        {Math.round(recommendation.compatibility_score * 100)}%
                      </div>
                      <div>
                        <h4 style={{ margin: 0, marginBottom: '0.25rem' }}>
                          Job ID: {recommendation.job_id}
                        </h4>
                        <span
                          style={{
                            backgroundColor: getRecommendationStrengthBadge(recommendation.recommendation_strength),
                            color: 'white',
                            padding: '0.25rem 0.5rem',
                            borderRadius: '12px',
                            fontSize: '0.8rem',
                            textTransform: 'capitalize'
                          }}
                        >
                          {recommendation.recommendation_strength} Match
                        </span>
                      </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <p style={{ margin: 0, fontSize: '0.9rem', color: '#666' }}>
                        Priority: #{recommendation.application_priority}
                      </p>
                    </div>
                  </div>

                  {/* AI Reasoning */}
                  <div style={{ marginBottom: '1rem' }}>
                    <h5 style={{ margin: '0 0 0.5rem 0', color: '#333' }}>Why This Job Matches:</h5>
                    <p style={{ 
                      margin: 0, 
                      color: '#666', 
                      fontSize: '0.9rem',
                      fontStyle: 'italic',
                      backgroundColor: '#f8f9fa',
                      padding: '0.75rem',
                      borderRadius: '4px',
                      borderLeft: '4px solid #007bff'
                    }}>
                      {recommendation.reasoning}
                    </p>
                  </div>

                  {/* Skills Match */}
                  {recommendation.skill_matches.length > 0 && (
                    <div style={{ marginBottom: '1rem' }}>
                      <h5 style={{ margin: '0 0 0.5rem 0', color: '#28a745' }}>
                        ✅ Matching Skills ({recommendation.skill_matches.length})
                      </h5>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                        {recommendation.skill_matches.map((skill, index) => (
                          <span
                            key={index}
                            style={{
                              backgroundColor: '#d4edda',
                              color: '#155724',
                              padding: '0.25rem 0.5rem',
                              borderRadius: '12px',
                              fontSize: '0.8rem',
                              border: '1px solid #c3e6cb'
                            }}
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Skills Gap */}
                  {recommendation.skill_gaps.length > 0 && (
                    <div style={{ marginBottom: '1rem' }}>
                      <h5 style={{ margin: '0 0 0.5rem 0', color: '#dc3545' }}>
                        📚 Skills to Develop ({recommendation.skill_gaps.length})
                      </h5>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                        {recommendation.skill_gaps.map((skill, index) => (
                          <span
                            key={index}
                            style={{
                              backgroundColor: '#f8d7da',
                              color: '#721c24',
                              padding: '0.25rem 0.5rem',
                              borderRadius: '12px',
                              fontSize: '0.8rem',
                              border: '1px solid #f5c6cb'
                            }}
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Action Buttons */}
                  <div className="flex gap-1" style={{ marginTop: '1rem' }}>
                    <button
                      className="button"
                      onClick={() => handleStartInterview(recommendation.job_id)}
                      style={{ flex: 1 }}
                    >
                      Practice Interview
                    </button>
                    <button
                      className="button button-secondary"
                      onClick={() => navigate(`/job-search?jobId=${recommendation.job_id}`)}
                      style={{ flex: 1 }}
                    >
                      View Job Details
                    </button>
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* No Recommendations */}
      {!loading && recommendations.length === 0 && !error && (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>🎯</div>
          <h3 style={{ marginBottom: '1rem' }}>No Recommendations Yet</h3>
          <p style={{ color: '#666', marginBottom: '1.5rem', maxWidth: '500px', margin: '0 auto 1.5rem auto' }}>
            To get personalized job recommendations, please upload your resume first. 
            Our AI will analyze your skills and experience to find the best matching opportunities.
          </p>
          <div className="flex gap-1 justify-center">
            <button 
              className="button"
              onClick={() => navigate('/resume-upload')}
            >
              Upload Resume
            </button>
            <button 
              className="button button-secondary"
              onClick={() => navigate('/job-search')}
            >
              Browse Jobs
            </button>
          </div>
        </div>
      )}

      {/* Tips Section */}
      <div className="card">
        <h3>Improve Your Recommendations</h3>
        <div className="grid grid-3">
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>📄</div>
            <h4 style={{ marginBottom: '0.5rem' }}>Update Your Resume</h4>
            <p style={{ color: '#666', fontSize: '0.9rem' }}>
              Keep your resume current with latest skills and experience for better matches
            </p>
          </div>
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🎯</div>
            <h4 style={{ marginBottom: '0.5rem' }}>Practice Interviews</h4>
            <p style={{ color: '#666', fontSize: '0.9rem' }}>
              Use our interview simulator to prepare for recommended positions
            </p>
          </div>
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>📊</div>
            <h4 style={{ marginBottom: '0.5rem' }}>Track Progress</h4>
            <p style={{ color: '#666', fontSize: '0.9rem' }}>
              Monitor your application success and adjust your strategy accordingly
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Recommendations;