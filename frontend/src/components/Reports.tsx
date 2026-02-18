import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { getCurrentUser } from 'aws-amplify/auth';
import { APIService, S3Service } from '../utils/awsServices';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement,
} from 'chart.js';
import { Line, Bar, Doughnut } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement
);

interface ReportData {
  jobMatches: {
    totalMatches: number;
    averageScore: number;
    topSkills: string[];
    matchTrends: { date: string; score: number }[];
  };
  interviews: {
    totalSessions: number;
    averageScore: number;
    improvementTrend: { date: string; score: number }[];
    skillBreakdown: { skill: string; score: number }[];
  };
  recommendations: {
    applied: number;
    interviewed: number;
    offers: number;
    successRate: number;
  };
}

const Reports: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [reportData, setReportData] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedReport, setSelectedReport] = useState<'job-match' | 'interview' | 'overview'>('overview');
  const [dateRange, setDateRange] = useState<'7d' | '30d' | '90d' | 'all'>('30d');
  const [user, setUser] = useState<any>(null);

  const sessionId = searchParams.get('sessionId');

  useEffect(() => {
    loadReportData();
  }, [dateRange]);

  const loadReportData = async () => {
    try {
      setLoading(true);
      const currentUser = await getCurrentUser();
      setUser(currentUser);

      // Load comprehensive report data
      const jobReport = await APIService.generateReport('job-match', currentUser.userId, { dateRange });
      const interviewReport = await APIService.generateReport('interview', currentUser.userId, { dateRange });

      // Combine data (in real implementation, this would come from a single API call)
      const combinedData: ReportData = {
        jobMatches: {
          totalMatches: jobReport.totalMatches || 0,
          averageScore: jobReport.averageScore || 0,
          topSkills: jobReport.topSkills || [],
          matchTrends: jobReport.matchTrends || []
        },
        interviews: {
          totalSessions: interviewReport.totalSessions || 0,
          averageScore: interviewReport.averageScore || 0,
          improvementTrend: interviewReport.improvementTrend || [],
          skillBreakdown: interviewReport.skillBreakdown || []
        },
        recommendations: {
          applied: jobReport.applied || 0,
          interviewed: jobReport.interviewed || 0,
          offers: jobReport.offers || 0,
          successRate: jobReport.successRate || 0
        }
      };

      setReportData(combinedData);
    } catch (error) {
      console.error('Error loading report data:', error);
      setError('Failed to load report data. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (format: 'json' | 'pdf') => {
    try {
      const reportId = `${selectedReport}-${Date.now()}`;
      const downloadUrl = await APIService.exportReport(reportId, format);
      
      // Create download link
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.download = `${selectedReport}-report.${format}`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (error) {
      console.error('Export error:', error);
      setError(`Failed to export report as ${format.toUpperCase()}`);
    }
  };

  // Chart configurations
  const matchTrendsChartData = {
    labels: reportData?.jobMatches.matchTrends.map(item => 
      new Date(item.date).toLocaleDateString()
    ) || [],
    datasets: [
      {
        label: 'Match Score',
        data: reportData?.jobMatches.matchTrends.map(item => item.score * 100) || [],
        borderColor: '#007bff',
        backgroundColor: 'rgba(0, 123, 255, 0.1)',
        tension: 0.4,
      },
    ],
  };

  const interviewTrendsChartData = {
    labels: reportData?.interviews.improvementTrend.map(item => 
      new Date(item.date).toLocaleDateString()
    ) || [],
    datasets: [
      {
        label: 'Interview Score',
        data: reportData?.interviews.improvementTrend.map(item => item.score * 100) || [],
        borderColor: '#28a745',
        backgroundColor: 'rgba(40, 167, 69, 0.1)',
        tension: 0.4,
      },
    ],
  };

  const skillBreakdownChartData = {
    labels: reportData?.interviews.skillBreakdown.map(item => item.skill) || [],
    datasets: [
      {
        label: 'Skill Scores',
        data: reportData?.interviews.skillBreakdown.map(item => item.score * 100) || [],
        backgroundColor: [
          '#007bff',
          '#28a745',
          '#ffc107',
          '#dc3545',
          '#6c757d',
          '#17a2b8',
        ],
      },
    ],
  };

  const applicationFunnelData = {
    labels: ['Recommendations', 'Applied', 'Interviewed', 'Offers'],
    datasets: [
      {
        data: [
          100, // Base recommendations
          reportData?.recommendations.applied || 0,
          reportData?.recommendations.interviewed || 0,
          reportData?.recommendations.offers || 0,
        ],
        backgroundColor: ['#007bff', '#28a745', '#ffc107', '#dc3545'],
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    plugins: {
      legend: {
        position: 'top' as const,
      },
    },
    scales: {
      y: {
        beginAtZero: true,
        max: 100,
      },
    },
  };

  if (loading) {
    return (
      <div className="component-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading your performance reports...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="component-container">
      <h1>Reports & Analytics</h1>
      
      {/* Header Controls */}
      <div className="card">
        <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
          <div>
            <h3 style={{ margin: 0 }}>Performance Dashboard</h3>
            <p style={{ margin: 0, color: '#666' }}>
              Track your job search progress and interview performance
            </p>
          </div>
          <div className="flex gap-1">
            <select
              className="form-control"
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value as typeof dateRange)}
              style={{ width: 'auto' }}
            >
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
              <option value="all">All time</option>
            </select>
            <button 
              className="button button-secondary"
              onClick={() => handleExport('json')}
            >
              Export JSON
            </button>
            <button 
              className="button button-secondary"
              onClick={() => handleExport('pdf')}
            >
              Export PDF
            </button>
          </div>
        </div>

        {/* Report Type Selector */}
        <div className="flex gap-1">
          <button
            className={`button ${selectedReport === 'overview' ? '' : 'button-secondary'}`}
            onClick={() => setSelectedReport('overview')}
          >
            Overview
          </button>
          <button
            className={`button ${selectedReport === 'job-match' ? '' : 'button-secondary'}`}
            onClick={() => setSelectedReport('job-match')}
          >
            Job Matching
          </button>
          <button
            className={`button ${selectedReport === 'interview' ? '' : 'button-secondary'}`}
            onClick={() => setSelectedReport('interview')}
          >
            Interview Performance
          </button>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      {/* Overview Report */}
      {selectedReport === 'overview' && reportData && (
        <>
          {/* Key Metrics */}
          <div className="card">
            <h3>Key Performance Metrics</h3>
            <div className="grid grid-4">
              <div style={{ textAlign: 'center' }}>
                <h4 style={{ color: '#007bff', margin: '0 0 0.25rem 0', fontSize: '2rem' }}>
                  {reportData.jobMatches.totalMatches}
                </h4>
                <p style={{ margin: 0, color: '#666' }}>Job Matches</p>
                <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>
                  Avg: {Math.round(reportData.jobMatches.averageScore * 100)}%
                </p>
              </div>
              <div style={{ textAlign: 'center' }}>
                <h4 style={{ color: '#28a745', margin: '0 0 0.25rem 0', fontSize: '2rem' }}>
                  {reportData.interviews.totalSessions}
                </h4>
                <p style={{ margin: 0, color: '#666' }}>Interviews</p>
                <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>
                  Avg: {Math.round(reportData.interviews.averageScore * 100)}%
                </p>
              </div>
              <div style={{ textAlign: 'center' }}>
                <h4 style={{ color: '#ffc107', margin: '0 0 0.25rem 0', fontSize: '2rem' }}>
                  {reportData.recommendations.applied}
                </h4>
                <p style={{ margin: 0, color: '#666' }}>Applications</p>
                <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>
                  {reportData.recommendations.interviewed} interviews
                </p>
              </div>
              <div style={{ textAlign: 'center' }}>
                <h4 style={{ color: '#dc3545', margin: '0 0 0.25rem 0', fontSize: '2rem' }}>
                  {Math.round(reportData.recommendations.successRate * 100)}%
                </h4>
                <p style={{ margin: 0, color: '#666' }}>Success Rate</p>
                <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>
                  {reportData.recommendations.offers} offers
                </p>
              </div>
            </div>
          </div>

          {/* Application Funnel */}
          <div className="card">
            <h3>Application Funnel</h3>
            <div style={{ maxWidth: '400px', margin: '0 auto' }}>
              <Doughnut data={applicationFunnelData} />
            </div>
          </div>
        </>
      )}

      {/* Job Matching Report */}
      {selectedReport === 'job-match' && reportData && (
        <>
          <div className="card">
            <h3>Job Match Performance</h3>
            <div className="grid grid-2">
              <div>
                <h4>Match Score Trends</h4>
                <Line data={matchTrendsChartData} options={chartOptions} />
              </div>
              <div>
                <h4>Top Skills in Demand</h4>
                <div className="grid">
                  {reportData.jobMatches.topSkills.map((skill, index) => (
                    <div key={index} className="card" style={{ margin: 0, textAlign: 'center' }}>
                      <h5 style={{ margin: 0, color: '#007bff' }}>{skill}</h5>
                      <p style={{ margin: 0, fontSize: '0.8rem', color: '#666' }}>
                        High demand skill
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Interview Performance Report */}
      {selectedReport === 'interview' && reportData && (
        <>
          <div className="card">
            <h3>Interview Performance Analysis</h3>
            <div className="grid grid-2">
              <div>
                <h4>Performance Improvement</h4>
                <Line data={interviewTrendsChartData} options={chartOptions} />
              </div>
              <div>
                <h4>Skill Breakdown</h4>
                <Bar data={skillBreakdownChartData} options={chartOptions} />
              </div>
            </div>
          </div>

          {/* Detailed Skill Analysis */}
          <div className="card">
            <h3>Skill Performance Details</h3>
            <div className="grid">
              {reportData.interviews.skillBreakdown.map((skill, index) => (
                <div key={index} className="card" style={{ margin: 0 }}>
                  <div className="flex justify-between align-center" style={{ marginBottom: '0.5rem' }}>
                    <h5 style={{ margin: 0 }}>{skill.skill}</h5>
                    <span style={{
                      backgroundColor: skill.score >= 0.8 ? '#28a745' : 
                                     skill.score >= 0.6 ? '#007bff' : 
                                     skill.score >= 0.4 ? '#ffc107' : '#dc3545',
                      color: 'white',
                      padding: '0.25rem 0.5rem',
                      borderRadius: '12px',
                      fontSize: '0.8rem'
                    }}>
                      {Math.round(skill.score * 100)}%
                    </span>
                  </div>
                  <div className="progress-bar">
                    <div 
                      className="progress-fill" 
                      style={{ 
                        width: `${skill.score * 100}%`,
                        backgroundColor: skill.score >= 0.8 ? '#28a745' : 
                                       skill.score >= 0.6 ? '#007bff' : 
                                       skill.score >= 0.4 ? '#ffc107' : '#dc3545'
                      }}
                    ></div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {/* No Data State */}
      {!loading && !reportData && (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>📊</div>
          <h3 style={{ marginBottom: '1rem' }}>No Report Data Available</h3>
          <p style={{ color: '#666', marginBottom: '1.5rem' }}>
            Start using the AI Job Matcher to generate performance reports. 
            Upload your resume and complete some interviews to see your analytics.
          </p>
          <div className="flex gap-1 justify-center">
            <button 
              className="button"
              onClick={() => window.location.href = '/resume-upload'}
            >
              Upload Resume
            </button>
            <button 
              className="button button-secondary"
              onClick={() => window.location.href = '/interview'}
            >
              Start Interview
            </button>
          </div>
        </div>
      )}

      {/* Insights and Recommendations */}
      {reportData && (
        <div className="card">
          <h3>AI Insights & Recommendations</h3>
          <div className="grid grid-2">
            <div>
              <h4 style={{ color: '#28a745', marginBottom: '0.5rem' }}>🎯 Strengths</h4>
              <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
                <li>Strong performance in technical interviews</li>
                <li>High compatibility with recommended positions</li>
                <li>Consistent improvement in interview scores</li>
              </ul>
            </div>
            <div>
              <h4 style={{ color: '#dc3545', marginBottom: '0.5rem' }}>📈 Areas for Improvement</h4>
              <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
                <li>Focus on behavioral interview preparation</li>
                <li>Expand skill set in emerging technologies</li>
                <li>Practice articulating project experiences</li>
              </ul>
            </div>
          </div>
          
          <div style={{ 
            backgroundColor: '#f8f9fa', 
            padding: '1rem', 
            borderRadius: '4px',
            marginTop: '1rem',
            borderLeft: '4px solid #007bff'
          }}>
            <h5 style={{ margin: '0 0 0.5rem 0' }}>💡 Next Steps</h5>
            <p style={{ margin: 0, color: '#666' }}>
              Based on your performance data, we recommend focusing on behavioral interview practice 
              and expanding your technical skills in cloud technologies. Consider taking our 
              specialized interview modules for product management roles.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default Reports;