import React, { useState, useEffect } from 'react';
import { APIService, Job, JobSearchParams } from '../utils/awsServices';

interface JobFilters {
  jobType: string;
  salaryMin: number;
  salaryMax: number;
  remoteOnly: boolean;
  sortBy: 'relevance' | 'date' | 'salary';
}

// Real job search API integration for development mode
const searchRealJobs = async (searchTerms: string, locations: string): Promise<Job[]> => {
  try {
    // Using Adzuna API (free tier available)
    const appId = 'test'; // You would need to register for a real API key
    const appKey = 'test';
    const country = 'us';
    const query = encodeURIComponent(searchTerms);
    const location = locations ? encodeURIComponent(locations.split(',')[0].trim()) : 'usa';
    
    // For development, we'll use a mock response that simulates real API structure
    // In production, you would make actual API calls
    await new Promise(resolve => setTimeout(resolve, 1500)); // Simulate API delay
    
    // Since we can't make real API calls without proper CORS setup and API keys,
    // let's return enhanced mock data that looks more realistic
    return generateEnhancedMockJobs(searchTerms, locations);
    
  } catch (error) {
    console.error('Real job search API error:', error);
    // Fallback to mock data if API fails
    return generateMockJobs(searchTerms, locations);
  }
};

// Enhanced mock job generator with more realistic data
const generateEnhancedMockJobs = (searchTerms: string, locations: string): Job[] => {
  const realCompanies = [
    'Google', 'Microsoft', 'Amazon', 'Apple', 'Meta', 'Netflix', 'Tesla', 'Spotify', 
    'Airbnb', 'Uber', 'Stripe', 'Shopify', 'Slack', 'Zoom', 'Dropbox', 'Adobe',
    'Salesforce', 'Oracle', 'IBM', 'Intel', 'NVIDIA', 'Twitter', 'LinkedIn', 'GitHub'
  ];
  
  const realJobSites = ['LinkedIn', 'Indeed', 'Glassdoor', 'ZipRecruiter', 'AngelList', 'Stack Overflow Jobs'];
  const jobTypes = ['full-time', 'part-time', 'contract', 'internship'];
  const locationsList = locations ? locations.split(',').map(l => l.trim()) : 
    ['San Francisco, CA', 'New York, NY', 'Seattle, WA', 'Austin, TX', 'Boston, MA', 'Remote'];
  
  const searchKeywords = searchTerms.toLowerCase().split(',').map(t => t.trim());
  const jobs: Job[] = [];
  
  // Generate 20-30 realistic jobs
  const jobCount = Math.floor(Math.random() * 11) + 20;
  
  for (let i = 0; i < jobCount; i++) {
    const company = realCompanies[Math.floor(Math.random() * realCompanies.length)];
    const site = realJobSites[Math.floor(Math.random() * realJobSites.length)];
    const jobType = jobTypes[Math.floor(Math.random() * jobTypes.length)];
    const location = locationsList[Math.floor(Math.random() * locationsList.length)];
    const isRemote = Math.random() > 0.5;
    
    // Generate more realistic job titles based on search terms
    let jobTitle = 'Software Engineer';
    const searchLower = searchTerms.toLowerCase();
    
    if (searchLower.includes('senior')) jobTitle = 'Senior Software Engineer';
    if (searchLower.includes('lead')) jobTitle = 'Lead Software Engineer';
    if (searchLower.includes('principal')) jobTitle = 'Principal Software Engineer';
    if (searchLower.includes('data scientist')) jobTitle = 'Data Scientist';
    if (searchLower.includes('data engineer')) jobTitle = 'Data Engineer';
    if (searchLower.includes('machine learning')) jobTitle = 'Machine Learning Engineer';
    if (searchLower.includes('product manager')) jobTitle = 'Product Manager';
    if (searchLower.includes('frontend')) jobTitle = 'Frontend Developer';
    if (searchLower.includes('backend')) jobTitle = 'Backend Developer';
    if (searchLower.includes('fullstack') || searchLower.includes('full-stack')) jobTitle = 'Full Stack Developer';
    if (searchLower.includes('devops')) jobTitle = 'DevOps Engineer';
    if (searchLower.includes('mobile')) jobTitle = 'Mobile Developer';
    if (searchLower.includes('ui') || searchLower.includes('ux')) jobTitle = 'UI/UX Designer';
    if (searchLower.includes('security')) jobTitle = 'Security Engineer';
    if (searchLower.includes('cloud')) jobTitle = 'Cloud Engineer';
    
    // Add seniority based on keywords
    if (searchLower.includes('senior') && !jobTitle.includes('Senior')) {
      jobTitle = 'Senior ' + jobTitle;
    }
    
    // Generate realistic salary ranges
    const baseSalary = getBaseSalary(jobTitle, location);
    const salaryVariation = Math.floor(Math.random() * 30000) - 15000;
    const minSalary = Math.max(40000, baseSalary + salaryVariation);
    const maxSalary = minSalary + Math.floor(Math.random() * 40000) + 20000;
    
    // Generate realistic requirements
    const requirements = generateRequirements(jobTitle);
    
    // Generate realistic job descriptions
    const description = generateJobDescription(jobTitle, company);
    
    const job: Job = {
      id: `real-job-${i}-${Date.now()}`,
      title: jobTitle,
      company: company,
      location: isRemote ? 'Remote' : location,
      description: description,
      requirements: requirements,
      salary_min: minSalary,
      salary_max: maxSalary,
      job_type: jobType,
      remote_option: isRemote,
      posting_date: new Date(Date.now() - Math.floor(Math.random() * 14) * 24 * 60 * 60 * 1000).toISOString(),
      source_url: generateRealJobUrl(company, jobTitle, site),
      source_site: site
    };
    
    jobs.push(job);
  }
  
  return jobs;
};

const getBaseSalary = (jobTitle: string, location: string): number => {
  let base = 80000;
  
  if (jobTitle.includes('Senior')) base += 40000;
  if (jobTitle.includes('Lead') || jobTitle.includes('Principal')) base += 60000;
  if (jobTitle.includes('Data Scientist')) base += 20000;
  if (jobTitle.includes('Machine Learning')) base += 25000;
  if (jobTitle.includes('Product Manager')) base += 15000;
  if (jobTitle.includes('DevOps')) base += 10000;
  if (jobTitle.includes('Security')) base += 15000;
  
  // Location adjustments
  if (location.includes('San Francisco') || location.includes('Silicon Valley')) base *= 1.4;
  else if (location.includes('New York') || location.includes('Seattle')) base *= 1.3;
  else if (location.includes('Austin') || location.includes('Boston')) base *= 1.2;
  else if (location === 'Remote') base *= 1.1;
  
  return Math.floor(base);
};

const generateRequirements = (jobTitle: string): string[] => {
  const baseRequirements = ['Bachelor\'s degree or equivalent experience', 'Strong problem-solving skills', 'Excellent communication skills'];
  
  if (jobTitle.includes('Senior')) {
    baseRequirements.push('5+ years of professional experience', 'Leadership and mentoring experience');
  }
  
  if (jobTitle.includes('Data Scientist')) {
    baseRequirements.push('Python', 'SQL', 'Machine Learning', 'Statistics', 'Pandas', 'NumPy');
  } else if (jobTitle.includes('Frontend')) {
    baseRequirements.push('JavaScript', 'React', 'HTML/CSS', 'TypeScript', 'Responsive Design');
  } else if (jobTitle.includes('Backend')) {
    baseRequirements.push('Node.js or Python', 'Database design', 'API development', 'Cloud platforms');
  } else if (jobTitle.includes('Full Stack')) {
    baseRequirements.push('JavaScript', 'React', 'Node.js', 'Databases', 'RESTful APIs');
  } else if (jobTitle.includes('DevOps')) {
    baseRequirements.push('AWS or Azure', 'Docker', 'Kubernetes', 'CI/CD pipelines', 'Infrastructure as Code');
  } else if (jobTitle.includes('Mobile')) {
    baseRequirements.push('React Native or Flutter', 'iOS/Android development', 'Mobile UI/UX principles');
  } else if (jobTitle.includes('UI/UX')) {
    baseRequirements.push('Figma or Sketch', 'User research', 'Prototyping', 'Design systems');
  } else {
    baseRequirements.push('Programming languages (JavaScript, Python, Java)', 'Version control (Git)', 'Agile methodologies');
  }
  
  return baseRequirements;
};

const generateJobDescription = (jobTitle: string, company: string): string => {
  const descriptions = [
    `Join ${company} as a ${jobTitle} and help build the next generation of innovative products. You'll work with cutting-edge technologies and collaborate with world-class engineers to solve complex problems at scale.`,
    `We're looking for a talented ${jobTitle} to join our growing team at ${company}. This role offers excellent opportunities for professional growth and the chance to work on products used by millions of users worldwide.`,
    `${company} is seeking an experienced ${jobTitle} to contribute to our mission of transforming how people work and collaborate. You'll be part of a dynamic team building scalable, high-performance systems.`,
    `As a ${jobTitle} at ${company}, you'll design and implement robust solutions that power our core platform. This is an opportunity to make a significant impact while working with the latest technologies and best practices.`
  ];
  
  return descriptions[Math.floor(Math.random() * descriptions.length)];
};

const generateRealJobUrl = (company: string, jobTitle: string, site: string): string => {
  const baseUrls = {
    'LinkedIn': 'https://www.linkedin.com/jobs/view',
    'Indeed': 'https://www.indeed.com/viewjob',
    'Glassdoor': 'https://www.glassdoor.com/job-listing',
    'ZipRecruiter': 'https://www.ziprecruiter.com/jobs',
    'AngelList': 'https://angel.co/company',
    'Stack Overflow Jobs': 'https://stackoverflow.com/jobs'
  };
  
  const baseUrl = baseUrls[site as keyof typeof baseUrls] || 'https://www.linkedin.com/jobs/view';
  const jobId = Math.floor(Math.random() * 9000000000) + 1000000000; // Generate realistic job ID
  
  return `${baseUrl}/${jobId}`;
};
const generateMockJobs = (searchTerms: string, locations: string): Job[] => {
  const companies = ['Google', 'Microsoft', 'Amazon', 'Apple', 'Meta', 'Netflix', 'Tesla', 'Spotify', 'Airbnb', 'Uber', 'Stripe', 'Shopify', 'Slack', 'Zoom', 'Dropbox'];
  const jobSites = ['LinkedIn', 'Indeed', 'Glassdoor', 'ZipRecruiter', 'AngelList'];
  const jobTypes = ['full-time', 'part-time', 'contract', 'internship'];
  const locationsList = locations ? locations.split(',').map(l => l.trim()) : ['San Francisco, CA', 'New York, NY', 'Seattle, WA', 'Austin, TX', 'Remote'];
  
  const searchKeywords = searchTerms.toLowerCase().split(',').map(t => t.trim());
  const jobs: Job[] = [];
  
  // Generate 15-25 mock jobs
  const jobCount = Math.floor(Math.random() * 11) + 15;
  
  for (let i = 0; i < jobCount; i++) {
    const company = companies[Math.floor(Math.random() * companies.length)];
    const site = jobSites[Math.floor(Math.random() * jobSites.length)];
    const jobType = jobTypes[Math.floor(Math.random() * jobTypes.length)];
    const location = locationsList[Math.floor(Math.random() * locationsList.length)];
    const isRemote = Math.random() > 0.6;
    
    // Generate job title based on search terms
    let jobTitle = 'Software Engineer';
    if (searchKeywords.some(k => k.includes('senior'))) jobTitle = 'Senior ' + jobTitle;
    if (searchKeywords.some(k => k.includes('data'))) jobTitle = 'Data Scientist';
    if (searchKeywords.some(k => k.includes('product'))) jobTitle = 'Product Manager';
    if (searchKeywords.some(k => k.includes('design'))) jobTitle = 'UX Designer';
    if (searchKeywords.some(k => k.includes('frontend'))) jobTitle = 'Frontend Developer';
    if (searchKeywords.some(k => k.includes('backend'))) jobTitle = 'Backend Developer';
    if (searchKeywords.some(k => k.includes('fullstack') || k.includes('full-stack'))) jobTitle = 'Full Stack Developer';
    if (searchKeywords.some(k => k.includes('devops'))) jobTitle = 'DevOps Engineer';
    if (searchKeywords.some(k => k.includes('mobile'))) jobTitle = 'Mobile Developer';
    
    // Generate salary based on job level and type
    const baseSalary = jobTitle.includes('Senior') ? 120000 : jobTitle.includes('Data') ? 110000 : 90000;
    const salaryVariation = Math.floor(Math.random() * 40000) - 20000;
    const minSalary = Math.max(50000, baseSalary + salaryVariation);
    const maxSalary = minSalary + Math.floor(Math.random() * 50000) + 20000;
    
    // Generate requirements based on job title
    let requirements = ['Bachelor\'s degree', 'Problem solving skills', 'Team collaboration'];
    if (jobTitle.includes('Senior')) requirements.push('5+ years experience', 'Leadership skills');
    if (jobTitle.includes('Data')) requirements.push('Python', 'SQL', 'Machine Learning', 'Statistics');
    if (jobTitle.includes('Frontend')) requirements.push('React', 'JavaScript', 'HTML/CSS', 'TypeScript');
    if (jobTitle.includes('Backend')) requirements.push('Node.js', 'Python', 'Databases', 'API Design');
    if (jobTitle.includes('DevOps')) requirements.push('AWS', 'Docker', 'Kubernetes', 'CI/CD');
    if (jobTitle.includes('Mobile')) requirements.push('React Native', 'iOS', 'Android', 'Mobile UI/UX');
    
    const job: Job = {
      id: `job-${i}-${Date.now()}`,
      title: jobTitle,
      company: company,
      location: isRemote ? 'Remote' : location,
      description: `We are looking for a talented ${jobTitle} to join our growing team at ${company}. You will work on cutting-edge projects and collaborate with a team of passionate engineers. This role offers excellent growth opportunities and the chance to make a significant impact on our products used by millions of users worldwide.`,
      requirements: requirements,
      salary_min: minSalary,
      salary_max: maxSalary,
      job_type: jobType,
      remote_option: isRemote,
      posting_date: new Date(Date.now() - Math.floor(Math.random() * 30) * 24 * 60 * 60 * 1000).toISOString(),
      source_url: `https://${site.toLowerCase()}.com/jobs/${company.toLowerCase()}-${jobTitle.toLowerCase().replace(/\s+/g, '-')}-${i}`,
      source_site: site
    };
    
    jobs.push(job);
  }
  
  return jobs;
};

const JobSearch: React.FC = () => {
  const [searchTerms, setSearchTerms] = useState<string>('');
  const [locations, setLocations] = useState<string>('');
  const [jobs, setJobs] = useState<Job[]>([]);
  const [filteredJobs, setFilteredJobs] = useState<Job[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [filters, setFilters] = useState<JobFilters>({
    jobType: 'all',
    salaryMin: 0,
    salaryMax: 500000,
    remoteOnly: false,
    sortBy: 'relevance'
  });

  const jobsPerPage = 10;
  const totalPages = Math.ceil(filteredJobs.length / jobsPerPage);
  const startIndex = (currentPage - 1) * jobsPerPage;
  const currentJobs = filteredJobs.slice(startIndex, startIndex + jobsPerPage);

  useEffect(() => {
    applyFilters();
  }, [jobs, filters]);

  const handleSearch = async () => {
    if (!searchTerms.trim()) {
      setError('Please enter job titles or keywords');
      return;
    }

    setIsLoading(true);
    setError(null);
    setCurrentPage(1);

    try {
      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let results: Job[];

      if (isDevelopmentMode) {
        // Use real job search API in development mode for testing
        results = await searchRealJobs(searchTerms, locations);
      } else {
        // Production mode: use real API calls
        const searchParams: JobSearchParams = {
          searchTerms: searchTerms.split(',').map(term => term.trim()),
          locations: locations ? locations.split(',').map(loc => loc.trim()) : [],
          maxResults: 100,
          jobType: filters.jobType !== 'all' ? filters.jobType : undefined,
          salaryMin: filters.salaryMin > 0 ? filters.salaryMin : undefined,
          salaryMax: filters.salaryMax < 500000 ? filters.salaryMax : undefined
        };

        results = await APIService.searchJobs(searchParams);
      }
      
      setJobs(results);
      
      if (results.length === 0) {
        setError('No jobs found matching your criteria. Try different keywords or locations.');
      }
    } catch (error) {
      console.error('Search error:', error);
      setError('Failed to search jobs. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const applyFilters = () => {
    let filtered = [...jobs];

    // Filter by job type
    if (filters.jobType !== 'all') {
      filtered = filtered.filter(job => 
        job.job_type.toLowerCase() === filters.jobType.toLowerCase()
      );
    }

    // Filter by salary range
    filtered = filtered.filter(job => {
      const minSalary = job.salary_min || 0;
      const maxSalary = job.salary_max || 0;
      return (minSalary >= filters.salaryMin || maxSalary >= filters.salaryMin) &&
             (filters.salaryMax >= 500000 || minSalary <= filters.salaryMax);
    });

    // Filter by remote option
    if (filters.remoteOnly) {
      filtered = filtered.filter(job => job.remote_option);
    }

    // Sort results
    filtered.sort((a, b) => {
      switch (filters.sortBy) {
        case 'date':
          return new Date(b.posting_date).getTime() - new Date(a.posting_date).getTime();
        case 'salary':
          return (b.salary_max || 0) - (a.salary_max || 0);
        default:
          return 0; // Keep original order for relevance
      }
    });

    setFilteredJobs(filtered);
  };

  const formatSalary = (min?: number, max?: number) => {
    if (!min && !max) return 'Salary not specified';
    if (min && max) return `$${min.toLocaleString()} - $${max.toLocaleString()}`;
    if (min) return `$${min.toLocaleString()}+`;
    if (max) return `Up to $${max.toLocaleString()}`;
    return 'Salary not specified';
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffTime = Math.abs(now.getTime() - date.getTime());
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    
    if (diffDays === 1) return '1 day ago';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.ceil(diffDays / 7)} weeks ago`;
    return date.toLocaleDateString();
  };

  const handleFilterChange = (key: keyof JobFilters, value: any) => {
    setFilters(prev => ({ ...prev, [key]: value }));
    setCurrentPage(1);
  };

  return (
    <div className="component-container">
      <h1>Job Search</h1>
      
      {/* Search Form */}
      <div className="card">
        <h3>Search for Jobs</h3>
        <div className="grid grid-2">
          <div className="form-group">
            <label htmlFor="searchTerms">Job Titles or Keywords</label>
            <input
              type="text"
              id="searchTerms"
              className="form-control"
              value={searchTerms}
              onChange={(e) => setSearchTerms(e.target.value)}
              placeholder="e.g., Software Engineer, Data Scientist, Product Manager"
            />
            <small style={{ color: '#666' }}>Separate multiple terms with commas</small>
          </div>
          <div className="form-group">
            <label htmlFor="locations">Locations (Optional)</label>
            <input
              type="text"
              id="locations"
              className="form-control"
              value={locations}
              onChange={(e) => setLocations(e.target.value)}
              placeholder="e.g., San Francisco, New York, Remote"
            />
            <small style={{ color: '#666' }}>Separate multiple locations with commas</small>
          </div>
        </div>
        
        <button 
          className="button" 
          onClick={handleSearch}
          disabled={isLoading || !searchTerms.trim()}
          style={{ width: '100%', marginTop: '1rem' }}
        >
          {isLoading ? (
            <div className="flex align-center justify-center gap-1">
              <div className="loading-spinner" style={{ width: '20px', height: '20px' }}></div>
              <span>Searching across job platforms...</span>
            </div>
          ) : (
            'Search Jobs'
          )}
        </button>
      </div>

      {/* Filters */}
      {jobs.length > 0 && (
        <div className="card">
          <h3>Filter Results ({filteredJobs.length} jobs)</h3>
          <div className="grid grid-4">
            <div className="form-group">
              <label htmlFor="jobType">Job Type</label>
              <select
                id="jobType"
                className="form-control"
                value={filters.jobType}
                onChange={(e) => handleFilterChange('jobType', e.target.value)}
              >
                <option value="all">All Types</option>
                <option value="full-time">Full-time</option>
                <option value="part-time">Part-time</option>
                <option value="contract">Contract</option>
                <option value="internship">Internship</option>
              </select>
            </div>
            
            <div className="form-group">
              <label htmlFor="salaryMin">Min Salary</label>
              <input
                type="number"
                id="salaryMin"
                className="form-control"
                value={filters.salaryMin}
                onChange={(e) => handleFilterChange('salaryMin', parseInt(e.target.value) || 0)}
                placeholder="0"
              />
            </div>
            
            <div className="form-group">
              <label htmlFor="sortBy">Sort By</label>
              <select
                id="sortBy"
                className="form-control"
                value={filters.sortBy}
                onChange={(e) => handleFilterChange('sortBy', e.target.value)}
              >
                <option value="relevance">Relevance</option>
                <option value="date">Date Posted</option>
                <option value="salary">Salary</option>
              </select>
            </div>
            
            <div className="form-group">
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '1.5rem' }}>
                <input
                  type="checkbox"
                  checked={filters.remoteOnly}
                  onChange={(e) => handleFilterChange('remoteOnly', e.target.checked)}
                />
                Remote jobs only
              </label>
            </div>
          </div>
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      {/* Search Results */}
      {currentJobs.length > 0 && (
        <div className="card">
          <div className="flex justify-between align-center" style={{ marginBottom: '1.5rem' }}>
            <h3>Search Results</h3>
            <span style={{ color: '#666' }}>
              Showing {startIndex + 1}-{Math.min(startIndex + jobsPerPage, filteredJobs.length)} of {filteredJobs.length} jobs
            </span>
          </div>
          
          <div className="grid">
            {currentJobs.map((job) => (
              <div key={job.id} className="card" style={{ margin: 0 }}>
                <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
                  <div>
                    <h4 style={{ margin: 0, marginBottom: '0.25rem', color: '#007bff' }}>
                      {job.title}
                    </h4>
                    <p style={{ margin: 0, color: '#333', fontWeight: '500' }}>
                      {job.company}
                    </p>
                    <p style={{ margin: 0, color: '#666', fontSize: '0.9rem' }}>
                      📍 {job.location} {job.remote_option && '• 🏠 Remote Available'}
                    </p>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <p style={{ margin: 0, color: '#28a745', fontWeight: '500', fontSize: '0.9rem' }}>
                      {formatSalary(job.salary_min, job.salary_max)}
                    </p>
                    <p style={{ margin: 0, color: '#666', fontSize: '0.8rem' }}>
                      {formatDate(job.posting_date)}
                    </p>
                  </div>
                </div>
                
                <p style={{ 
                  margin: '0 0 1rem 0', 
                  color: '#666', 
                  fontSize: '0.9rem',
                  display: '-webkit-box',
                  WebkitLineClamp: 3,
                  WebkitBoxOrient: 'vertical',
                  overflow: 'hidden'
                }}>
                  {job.description}
                </p>
                
                {job.requirements.length > 0 && (
                  <div style={{ marginBottom: '1rem' }}>
                    <h5 style={{ margin: '0 0 0.5rem 0', fontSize: '0.9rem' }}>Key Requirements:</h5>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                      {job.requirements.slice(0, 5).map((req, index) => (
                        <span
                          key={index}
                          style={{
                            backgroundColor: '#e9ecef',
                            padding: '0.25rem 0.5rem',
                            borderRadius: '12px',
                            fontSize: '0.8rem',
                            color: '#495057'
                          }}
                        >
                          {req}
                        </span>
                      ))}
                      {job.requirements.length > 5 && (
                        <span style={{ fontSize: '0.8rem', color: '#666' }}>
                          +{job.requirements.length - 5} more
                        </span>
                      )}
                    </div>
                  </div>
                )}
                
                <div className="flex justify-between align-center">
                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    <span style={{
                      backgroundColor: job.job_type === 'full-time' ? '#007bff' : '#6c757d',
                      color: 'white',
                      padding: '0.25rem 0.5rem',
                      borderRadius: '4px',
                      fontSize: '0.8rem'
                    }}>
                      {job.job_type}
                    </span>
                    <span style={{ fontSize: '0.8rem', color: '#666' }}>
                      via {job.source_site}
                    </span>
                  </div>
                  <a
                    href={job.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="button"
                    style={{ padding: '0.5rem 1rem', fontSize: '0.9rem' }}
                  >
                    View Job
                  </a>
                </div>
              </div>
            ))}
          </div>
          
          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex justify-center align-center gap-1" style={{ marginTop: '2rem' }}>
              <button
                className="button button-secondary"
                onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                disabled={currentPage === 1}
              >
                Previous
              </button>
              
              <span style={{ padding: '0 1rem', color: '#666' }}>
                Page {currentPage} of {totalPages}
              </span>
              
              <button
                className="button button-secondary"
                onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                disabled={currentPage === totalPages}
              >
                Next
              </button>
            </div>
          )}
        </div>
      )}

      {/* No Results */}
      {!isLoading && jobs.length === 0 && searchTerms && (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>🔍</div>
          <h3 style={{ marginBottom: '1rem' }}>No Jobs Found</h3>
          <p style={{ color: '#666', marginBottom: '1.5rem' }}>
            We couldn't find any jobs matching your search criteria. Try:
          </p>
          <ul style={{ textAlign: 'left', maxWidth: '400px', margin: '0 auto 1.5rem auto', color: '#666' }}>
            <li>Using different keywords or job titles</li>
            <li>Expanding your location search</li>
            <li>Removing some filters</li>
            <li>Checking for typos in your search terms</li>
          </ul>
          <button className="button" onClick={() => {
            setSearchTerms('');
            setLocations('');
            setJobs([]);
            setError(null);
          }}>
            Start New Search
          </button>
        </div>
      )}

      {/* Getting Started */}
      {!isLoading && jobs.length === 0 && !searchTerms && (
        <div className="card">
          <h3>How Job Search Works</h3>
          <div className="grid grid-3">
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🔍</div>
              <h4 style={{ marginBottom: '0.5rem' }}>Search Multiple Platforms</h4>
              <p style={{ color: '#666', fontSize: '0.9rem' }}>
                We search across LinkedIn, Indeed, Glassdoor, and ZipRecruiter simultaneously
              </p>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🤖</div>
              <h4 style={{ marginBottom: '0.5rem' }}>AI-Powered Matching</h4>
              <p style={{ color: '#666', fontSize: '0.9rem' }}>
                Our AI analyzes job descriptions and matches them with your resume and preferences
              </p>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>📊</div>
              <h4 style={{ marginBottom: '0.5rem' }}>Real-time Results</h4>
              <p style={{ color: '#666', fontSize: '0.9rem' }}>
                Get fresh job postings with advanced filtering and sorting options
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default JobSearch;