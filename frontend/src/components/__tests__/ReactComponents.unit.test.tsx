/**
 * Unit Tests for React Components
 * Tests AWS SDK integration, S3 upload functionality, API Gateway communication,
 * Cognito authentication flows, and component rendering
 * 
 * Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import '@testing-library/jest-dom';

// Mock AWS Amplify
import { getCurrentUser } from 'aws-amplify/auth';
import { uploadData, downloadData, remove } from 'aws-amplify/storage';

jest.mock('aws-amplify/auth', () => ({
  getCurrentUser: jest.fn()
}));

jest.mock('aws-amplify/storage', () => ({
  uploadData: jest.fn(),
  downloadData: jest.fn(),
  remove: jest.fn()
}));

jest.mock('aws-amplify/api', () => ({
  get: jest.fn(),
  post: jest.fn()
}));

// Get the mocked functions
const mockGetCurrentUser = getCurrentUser as jest.MockedFunction<typeof getCurrentUser>;
const mockUploadData = uploadData as jest.MockedFunction<typeof uploadData>;
const mockDownloadData = downloadData as jest.MockedFunction<typeof downloadData>;
const mockRemove = remove as jest.MockedFunction<typeof remove>;

// Mock Chart.js
jest.mock('react-chartjs-2', () => ({
  Line: ({ data }: any) => <div data-testid="line-chart">{JSON.stringify(data)}</div>,
  Bar: ({ data }: any) => <div data-testid="bar-chart">{JSON.stringify(data)}</div>,
  Doughnut: ({ data }: any) => <div data-testid="doughnut-chart">{JSON.stringify(data)}</div>
}));

// Import components
import Dashboard from '../Dashboard';
import ResumeUpload from '../ResumeUpload';
import JobSearch from '../JobSearch';
import Recommendations from '../Recommendations';
import Interview from '../Interview';
import Reports from '../Reports';
import Navigation from '../Navigation';

// Test wrapper
const TestWrapper: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <BrowserRouter>{children}</BrowserRouter>
);

describe('React Components Unit Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockGetCurrentUser.mockResolvedValue({
      userId: 'test-user-123',
      username: 'testuser'
    });
  });

  describe('Navigation Component', () => {
    test('renders navigation with user info and sign out button', () => {
      const mockSignOut = jest.fn();
      const mockUser = { username: 'testuser' };

      render(
        <TestWrapper>
          <Navigation user={mockUser} signOut={mockSignOut} />
        </TestWrapper>
      );

      expect(screen.getByText('AI Job Matcher')).toBeInTheDocument();
      expect(screen.getByText('Welcome, testuser')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /sign out/i })).toBeInTheDocument();

      // Test navigation links
      expect(screen.getByRole('link', { name: /dashboard/i })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /job search/i })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /resume upload/i })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /recommendations/i })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /interview/i })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /reports/i })).toBeInTheDocument();
    });

    test('calls signOut function when sign out button is clicked', () => {
      const mockSignOut = jest.fn();
      const mockUser = { username: 'testuser' };

      render(
        <TestWrapper>
          <Navigation user={mockUser} signOut={mockSignOut} />
        </TestWrapper>
      );

      fireEvent.click(screen.getByRole('button', { name: /sign out/i }));
      expect(mockSignOut).toHaveBeenCalledTimes(1);
    });
  });

  describe('Dashboard Component', () => {
    test('renders dashboard with welcome message and quick actions', async () => {
      render(
        <TestWrapper>
          <Dashboard />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(screen.getByText(/welcome back/i)).toBeInTheDocument();
      });

      expect(screen.getByText('Dashboard')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /upload resume/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /search jobs/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /practice interview/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /view recommendations/i })).toBeInTheDocument();
    });

    test('displays user statistics', async () => {
      render(
        <TestWrapper>
          <Dashboard />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(screen.getByText('Jobs Matched')).toBeInTheDocument();
      });

      expect(screen.getByText('Interviews Completed')).toBeInTheDocument();
      expect(screen.getByText('Reports Generated')).toBeInTheDocument();
    });
  });

  describe('ResumeUpload Component - AWS S3 Integration', () => {
    test('renders upload interface with drag and drop area', () => {
      render(
        <TestWrapper>
          <ResumeUpload />
        </TestWrapper>
      );

      expect(screen.getByText('Resume Upload')).toBeInTheDocument();
      expect(screen.getByText(/upload your resume/i)).toBeInTheDocument();
      expect(screen.getByText(/drag and drop your resume files here/i)).toBeInTheDocument();
      expect(screen.getByText(/supported formats.*pdf.*docx/i)).toBeInTheDocument();
    });

    test('handles file upload with S3 integration', async () => {
      mockUploadData.mockResolvedValue({
        result: { key: 'resumes/test-user-123/test-resume.pdf' }
      });

      render(
        <TestWrapper>
          <ResumeUpload />
        </TestWrapper>
      );

      const file = new File(['test content'], 'test-resume.pdf', { type: 'application/pdf' });
      const input = screen.getByRole('textbox', { hidden: true }) || 
                   document.querySelector('input[type="file"]');

      if (input) {
        fireEvent.change(input, { target: { files: [file] } });

        await waitFor(() => {
          expect(mockUploadData).toHaveBeenCalledWith({
            key: expect.stringContaining('resumes/test-user-123/'),
            data: file,
            options: expect.objectContaining({
              contentType: 'application/pdf',
              metadata: expect.objectContaining({
                userId: 'test-user-123',
                originalName: 'test-resume.pdf'
              })
            })
          });
        });
      }
    });

    test('displays upload progress and success message', async () => {
      mockUploadData.mockResolvedValue({
        result: { key: 'resumes/test-user-123/test-resume.pdf' }
      });

      render(
        <TestWrapper>
          <ResumeUpload />
        </TestWrapper>
      );

      // Simulate file drop
      const dropzone = screen.getByText(/drag and drop/i).closest('div');
      const file = new File(['test'], 'test.pdf', { type: 'application/pdf' });

      if (dropzone) {
        fireEvent.drop(dropzone, {
          dataTransfer: { files: [file] }
        });

        await waitFor(() => {
          expect(screen.getByText(/successfully uploaded/i)).toBeInTheDocument();
        });
      }
    });

    test('handles file deletion with S3 remove', async () => {
      mockRemove.mockResolvedValue({});

      render(
        <TestWrapper>
          <ResumeUpload />
        </TestWrapper>
      );

      // First upload a file to have something to delete
      mockUploadData.mockResolvedValue({
        result: { key: 'test-key' }
      });

      const file = new File(['test'], 'test.pdf', { type: 'application/pdf' });
      const dropzone = screen.getByText(/drag and drop/i).closest('div');

      if (dropzone) {
        fireEvent.drop(dropzone, {
          dataTransfer: { files: [file] }
        });

        await waitFor(() => {
          const deleteButton = screen.getByRole('button', { name: /delete/i });
          fireEvent.click(deleteButton);
        });

        await waitFor(() => {
          expect(mockRemove).toHaveBeenCalledWith({ key: 'test-key' });
        });
      }
    });
  });

  describe('JobSearch Component - API Gateway Integration', () => {
    test('renders job search form with proper inputs', () => {
      render(
        <TestWrapper>
          <JobSearch />
        </TestWrapper>
      );

      expect(screen.getByText('Job Search')).toBeInTheDocument();
      expect(screen.getByLabelText(/job titles or keywords/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/locations/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /search jobs/i })).toBeInTheDocument();
    });

    test('makes API call when search is performed', async () => {
      const mockJobs = [
        {
          id: 'job-1',
          title: 'Software Engineer',
          company: 'Test Company',
          location: 'Remote',
          description: 'Test job description',
          requirements: ['JavaScript', 'React'],
          salary_min: 80000,
          salary_max: 120000,
          job_type: 'full-time',
          remote_option: true,
          posting_date: '2024-01-01',
          source_url: 'https://example.com/job-1',
          source_site: 'TestSite'
        }
      ];

      mockPost.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ jobs: mockJobs })
          }
        }
      });

      render(
        <TestWrapper>
          <JobSearch />
        </TestWrapper>
      );

      const searchInput = screen.getByLabelText(/job titles or keywords/i);
      const searchButton = screen.getByRole('button', { name: /search jobs/i });

      fireEvent.change(searchInput, { target: { value: 'Software Engineer' } });
      fireEvent.click(searchButton);

      await waitFor(() => {
        expect(mockPost).toHaveBeenCalledWith({
          apiName: 'ai-job-matcher-api',
          path: '/jobs/search',
          options: {
            body: expect.objectContaining({
              searchTerms: ['Software Engineer'],
              locations: []
            })
          }
        });
      });
    });

    test('displays search results with job information', async () => {
      const mockJobs = [
        {
          id: 'job-1',
          title: 'Software Engineer',
          company: 'Test Company',
          location: 'Remote',
          description: 'Test job description',
          requirements: ['JavaScript', 'React'],
          salary_min: 80000,
          salary_max: 120000,
          job_type: 'full-time',
          remote_option: true,
          posting_date: '2024-01-01T00:00:00Z',
          source_url: 'https://example.com/job-1',
          source_site: 'TestSite'
        }
      ];

      mockPost.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ jobs: mockJobs })
          }
        }
      });

      render(
        <TestWrapper>
          <JobSearch />
        </TestWrapper>
      );

      const searchInput = screen.getByLabelText(/job titles or keywords/i);
      fireEvent.change(searchInput, { target: { value: 'Software Engineer' } });
      fireEvent.click(screen.getByRole('button', { name: /search jobs/i }));

      await waitFor(() => {
        expect(screen.getByText('Software Engineer')).toBeInTheDocument();
        expect(screen.getByText('Test Company')).toBeInTheDocument();
        expect(screen.getByText(/remote/i)).toBeInTheDocument();
      });
    });

    test('handles search errors gracefully', async () => {
      mockPost.mockRejectedValue(new Error('Network error'));

      render(
        <TestWrapper>
          <JobSearch />
        </TestWrapper>
      );

      const searchInput = screen.getByLabelText(/job titles or keywords/i);
      fireEvent.change(searchInput, { target: { value: 'Software Engineer' } });
      fireEvent.click(screen.getByRole('button', { name: /search jobs/i }));

      await waitFor(() => {
        expect(screen.getByText(/failed to search jobs/i)).toBeInTheDocument();
      });
    });
  });

  describe('Recommendations Component - Real-time API Integration', () => {
    test('renders recommendations interface', () => {
      render(
        <TestWrapper>
          <Recommendations />
        </TestWrapper>
      );

      expect(screen.getByText('Job Recommendations')).toBeInTheDocument();
      expect(screen.getByText(/ai-powered job matches/i)).toBeInTheDocument();
    });

    test('loads recommendations from API', async () => {
      const mockRecommendations = [
        {
          job_id: 'job-1',
          compatibility_score: 0.85,
          reasoning: 'Great match based on your skills',
          skill_matches: ['JavaScript', 'React'],
          skill_gaps: ['Python'],
          recommendation_strength: 'high',
          application_priority: 1
        }
      ];

      mockGet.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ recommendations: mockRecommendations })
          }
        }
      });

      render(
        <TestWrapper>
          <Recommendations />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(mockGet).toHaveBeenCalledWith({
          apiName: 'ai-job-matcher-api',
          path: '/recommendations/test-user-123',
          options: {
            queryParams: {}
          }
        });
      });
    });

    test('displays recommendation cards with compatibility scores', async () => {
      const mockRecommendations = [
        {
          job_id: 'job-1',
          compatibility_score: 0.85,
          reasoning: 'Great match based on your skills',
          skill_matches: ['JavaScript', 'React'],
          skill_gaps: ['Python'],
          recommendation_strength: 'high',
          application_priority: 1
        }
      ];

      mockGet.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ recommendations: mockRecommendations })
          }
        }
      });

      render(
        <TestWrapper>
          <Recommendations />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(screen.getByText('85%')).toBeInTheDocument();
        expect(screen.getByText(/great match based on your skills/i)).toBeInTheDocument();
        expect(screen.getByText('JavaScript')).toBeInTheDocument();
        expect(screen.getByText('React')).toBeInTheDocument();
      });
    });
  });

  describe('Interview Component - WebSocket Integration', () => {
    test('renders interview configuration interface', () => {
      render(
        <TestWrapper>
          <Interview />
        </TestWrapper>
      );

      expect(screen.getByText('Interview Simulation')).toBeInTheDocument();
      expect(screen.getByLabelText(/interview type/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/target role/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /start interview/i })).toBeInTheDocument();
    });

    test('starts interview session with API call', async () => {
      const mockSession = {
        session_id: 'session-123',
        user_id: 'test-user-123',
        job_id: 'general',
        interview_type: 'technical',
        role_type: 'software-engineer',
        questions: [
          {
            id: 'q1',
            text: 'What is React?',
            type: 'technical',
            difficulty: 'medium'
          }
        ],
        responses: [],
        overall_score: 0,
        feedback: {
          overall_score: 0,
          strengths: [],
          improvement_areas: [],
          recommendations: []
        },
        session_timestamp: '2024-01-01T00:00:00Z'
      };

      mockPost.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ session: mockSession })
          }
        }
      });

      render(
        <TestWrapper>
          <Interview />
        </TestWrapper>
      );

      fireEvent.click(screen.getByRole('button', { name: /start interview/i }));

      await waitFor(() => {
        expect(mockPost).toHaveBeenCalledWith({
          apiName: 'ai-job-matcher-api',
          path: '/interview/start',
          options: {
            body: {
              userId: 'test-user-123',
              jobId: 'general',
              interviewType: 'technical',
              roleType: 'software-engineer'
            }
          }
        });
      });
    });

    test('displays interview question and answer interface', async () => {
      const mockSession = {
        session_id: 'session-123',
        user_id: 'test-user-123',
        job_id: 'general',
        interview_type: 'technical',
        role_type: 'software-engineer',
        questions: [
          {
            id: 'q1',
            text: 'What is React?',
            type: 'technical',
            difficulty: 'medium'
          }
        ],
        responses: [],
        overall_score: 0,
        feedback: {
          overall_score: 0,
          strengths: [],
          improvement_areas: [],
          recommendations: []
        },
        session_timestamp: '2024-01-01T00:00:00Z'
      };

      mockPost.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ session: mockSession })
          }
        }
      });

      render(
        <TestWrapper>
          <Interview />
        </TestWrapper>
      );

      fireEvent.click(screen.getByRole('button', { name: /start interview/i }));

      await waitFor(() => {
        expect(screen.getByText('What is React?')).toBeInTheDocument();
        expect(screen.getByLabelText(/your answer/i)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /submit answer/i })).toBeInTheDocument();
      });
    });
  });

  describe('Reports Component - Chart.js Integration', () => {
    test('renders reports interface with chart placeholders', () => {
      render(
        <TestWrapper>
          <Reports />
        </TestWrapper>
      );

      expect(screen.getByText('Reports & Analytics')).toBeInTheDocument();
      expect(screen.getByText(/performance dashboard/i)).toBeInTheDocument();
    });

    test('loads report data and displays charts', async () => {
      const mockJobReport = {
        totalMatches: 10,
        averageScore: 0.75,
        topSkills: ['JavaScript', 'React'],
        matchTrends: [
          { date: '2024-01-01', score: 0.7 },
          { date: '2024-01-02', score: 0.8 }
        ],
        applied: 3,
        interviewed: 1,
        offers: 0,
        successRate: 0.0
      };

      const mockInterviewReport = {
        totalSessions: 5,
        averageScore: 0.8,
        improvementTrend: [
          { date: '2024-01-01', score: 0.7 },
          { date: '2024-01-02', score: 0.8 }
        ],
        skillBreakdown: [
          { skill: 'Technical Skills', score: 0.8 },
          { skill: 'Communication', score: 0.7 }
        ]
      };

      mockPost
        .mockResolvedValueOnce({
          response: {
            body: {
              json: () => Promise.resolve(mockJobReport)
            }
          }
        })
        .mockResolvedValueOnce({
          response: {
            body: {
              json: () => Promise.resolve(mockInterviewReport)
            }
          }
        });

      render(
        <TestWrapper>
          <Reports />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(screen.getByText('10')).toBeInTheDocument(); // Total matches
        expect(screen.getByText('5')).toBeInTheDocument();  // Total sessions
      });

      // Check for chart components
      expect(screen.queryByTestId('line-chart')).toBeInTheDocument();
    });

    test('handles export functionality', async () => {
      mockGet.mockResolvedValue({
        response: {
          body: {
            json: () => Promise.resolve({ downloadUrl: 'https://example.com/report.json' })
          }
        }
      });

      render(
        <TestWrapper>
          <Reports />
        </TestWrapper>
      );

      // Wait for component to load
      await waitFor(() => {
        const exportButton = screen.getByText(/export json/i);
        fireEvent.click(exportButton);
      });

      await waitFor(() => {
        expect(mockGet).toHaveBeenCalledWith({
          apiName: 'ai-job-matcher-api',
          path: expect.stringContaining('/export'),
          options: {
            queryParams: { format: 'json' }
          }
        });
      });
    });
  });

  describe('AWS Cognito Authentication Integration', () => {
    test('components handle authentication state correctly', async () => {
      // Test successful authentication
      mockGetCurrentUser.mockResolvedValue({
        userId: 'test-user-123',
        username: 'testuser'
      });

      render(
        <TestWrapper>
          <Dashboard />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(mockGetCurrentUser).toHaveBeenCalled();
        expect(screen.getByText(/welcome back, testuser/i)).toBeInTheDocument();
      });
    });

    test('components handle authentication errors', async () => {
      mockGetCurrentUser.mockRejectedValue(new Error('Not authenticated'));

      render(
        <TestWrapper>
          <Recommendations />
        </TestWrapper>
      );

      await waitFor(() => {
        expect(screen.getByText(/failed to load job recommendations/i)).toBeInTheDocument();
      });
    });
  });

  describe('Component Rendering and User Interactions', () => {
    test('all components render without crashing', () => {
      const components = [
        Dashboard,
        ResumeUpload,
        JobSearch,
        Recommendations,
        Interview,
        Reports
      ];

      components.forEach(Component => {
        const { container } = render(
          <TestWrapper>
            <Component />
          </TestWrapper>
        );
        expect(container.firstChild).toBeInTheDocument();
      });
    });

    test('form inputs accept user input correctly', () => {
      render(
        <TestWrapper>
          <JobSearch />
        </TestWrapper>
      );

      const searchInput = screen.getByLabelText(/job titles or keywords/i);
      const locationInput = screen.getByLabelText(/locations/i);

      fireEvent.change(searchInput, { target: { value: 'Software Engineer' } });
      fireEvent.change(locationInput, { target: { value: 'San Francisco' } });

      expect(searchInput).toHaveValue('Software Engineer');
      expect(locationInput).toHaveValue('San Francisco');
    });

    test('buttons are clickable and trigger appropriate actions', () => {
      const mockSignOut = jest.fn();
      const mockUser = { username: 'testuser' };

      render(
        <TestWrapper>
          <Navigation user={mockUser} signOut={mockSignOut} />
        </TestWrapper>
      );

      const signOutButton = screen.getByRole('button', { name: /sign out/i });
      expect(signOutButton).not.toBeDisabled();

      fireEvent.click(signOutButton);
      expect(mockSignOut).toHaveBeenCalled();
    });
  });
});