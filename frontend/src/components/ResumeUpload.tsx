import React, { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { getCurrentUser } from 'aws-amplify/auth';
import { S3Service, APIService, formatFileSize, validateFileType, validateFileSize } from '../utils/awsServices';

interface UploadedFile {
  id: string;
  name: string;
  size: number;
  type: string;
  uploadDate: string;
  s3Key: string;
  analysisStatus: 'pending' | 'processing' | 'completed' | 'error';
  analysisResults?: any;
}

const ResumeUpload: React.FC = () => {
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const allowedTypes = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
  const maxSizeInMB = 10;

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    setError(null);
    setSuccess(null);

    for (const file of acceptedFiles) {
      // Validate file type
      if (!validateFileType(file, allowedTypes)) {
        setError(`File ${file.name} is not a supported format. Please upload PDF or DOCX files only.`);
        continue;
      }

      // Validate file size
      if (!validateFileSize(file, maxSizeInMB)) {
        setError(`File ${file.name} is too large. Maximum size is ${maxSizeInMB}MB.`);
        continue;
      }

      await uploadFile(file);
    }
  }, []);

  const uploadFile = async (file: File) => {
    try {
      setUploading(true);
      setUploadProgress(0);

      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let s3Key: string;
      let userId: string;

      if (isDevelopmentMode) {
        // Mock upload in development mode
        userId = 'dev-user-123';
        s3Key = `resumes/${userId}/${Date.now()}-${file.name}`;
        
        // Simulate upload progress
        for (let i = 0; i <= 100; i += 20) {
          setUploadProgress(i);
          await new Promise(resolve => setTimeout(resolve, 200));
        }
      } else {
        // Production mode: use real AWS calls
        const user = await getCurrentUser();
        userId = user.userId;
        s3Key = await S3Service.uploadResume(file, userId);
      }

      const newFile: UploadedFile = {
        id: Date.now().toString(),
        name: file.name,
        size: file.size,
        type: file.type,
        uploadDate: new Date().toISOString(),
        s3Key,
        analysisStatus: 'pending'
      };

      setUploadedFiles(prev => [...prev, newFile]);
      setUploadProgress(100);
      setSuccess(`Successfully uploaded ${file.name}`);

      // Start analysis
      await analyzeResume(newFile);

    } catch (error) {
      console.error('Upload error:', error);
      setError(`Failed to upload ${file.name}. Please try again.`);
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const analyzeResume = async (file: UploadedFile) => {
    try {
      setAnalyzing(true);
      
      // Update status to processing
      setUploadedFiles(prev => 
        prev.map(f => f.id === file.id ? { ...f, analysisStatus: 'processing' } : f)
      );

      // Check if we're in development mode with bypass auth
      const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
        process.env.REACT_APP_BYPASS_AUTH === 'true';

      let analysisResults: any;

      if (isDevelopmentMode) {
        // Mock analysis in development mode
        await new Promise(resolve => setTimeout(resolve, 2000)); // Simulate processing time
        
        // Generate mock analysis results based on file name
        const fileName = file.name.toLowerCase();
        analysisResults = {
          skills: fileName.includes('senior') || fileName.includes('lead') 
            ? ['JavaScript', 'React', 'Node.js', 'Python', 'AWS', 'Docker', 'Leadership', 'Team Management']
            : fileName.includes('data') 
            ? ['Python', 'SQL', 'Machine Learning', 'Pandas', 'TensorFlow', 'Statistics', 'Data Visualization']
            : fileName.includes('design')
            ? ['Figma', 'Adobe Creative Suite', 'UI/UX Design', 'Prototyping', 'User Research']
            : ['JavaScript', 'React', 'HTML/CSS', 'Git', 'Problem Solving'],
          experienceLevel: fileName.includes('senior') ? 'Senior (5+ years)' 
            : fileName.includes('junior') ? 'Junior (0-2 years)'
            : 'Mid-level (2-5 years)',
          careerFocus: fileName.includes('data') ? 'Data Science & Analytics'
            : fileName.includes('design') ? 'UI/UX Design'
            : fileName.includes('backend') ? 'Backend Development'
            : fileName.includes('frontend') ? 'Frontend Development'
            : 'Full-Stack Development',
          matchingJobs: Math.floor(Math.random() * 50) + 10,
          strengthScore: Math.floor(Math.random() * 30) + 70
        };
      } else {
        // Production mode: use real AWS calls
        analysisResults = await APIService.analyzeResume(file.s3Key);
      }

      // Update with results
      setUploadedFiles(prev => 
        prev.map(f => f.id === file.id ? { 
          ...f, 
          analysisStatus: 'completed',
          analysisResults 
        } : f)
      );

      setSuccess(`Resume analysis completed for ${file.name}`);

    } catch (error) {
      console.error('Analysis error:', error);
      setUploadedFiles(prev => 
        prev.map(f => f.id === file.id ? { ...f, analysisStatus: 'error' } : f)
      );
      setError(`Failed to analyze ${file.name}. The file was uploaded but analysis failed.`);
    } finally {
      setAnalyzing(false);
    }
  };

  const deleteFile = async (fileId: string) => {
    try {
      const file = uploadedFiles.find(f => f.id === fileId);
      if (file) {
        // Check if we're in development mode with bypass auth
        const isDevelopmentMode = process.env.NODE_ENV === 'development' && 
          process.env.REACT_APP_BYPASS_AUTH === 'true';

        if (!isDevelopmentMode) {
          // Production mode: delete from S3
          await S3Service.deleteFile(file.s3Key);
        }
        // In development mode, just remove from local state
        
        setUploadedFiles(prev => prev.filter(f => f.id !== fileId));
        setSuccess(`Deleted ${file.name}`);
      }
    } catch (error) {
      console.error('Delete error:', error);
      setError('Failed to delete file');
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx']
    },
    maxSize: maxSizeInMB * 1024 * 1024,
    multiple: true
  });

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return '#28a745';
      case 'processing': return '#007bff';
      case 'error': return '#dc3545';
      default: return '#6c757d';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'pending': return 'Pending Analysis';
      case 'processing': return 'Analyzing...';
      case 'completed': return 'Analysis Complete';
      case 'error': return 'Analysis Failed';
      default: return 'Unknown';
    }
  };

  return (
    <div className="component-container">
      <h1>Resume Upload</h1>
      
      {/* Upload Area */}
      <div className="card">
        <h3>Upload Your Resume</h3>
        <p style={{ marginBottom: '1.5rem', color: '#666' }}>
          Upload your resume in PDF or DOCX format. Our AI will analyze your skills, experience, and qualifications 
          to provide personalized job recommendations.
        </p>

        <div
          {...getRootProps()}
          style={{
            border: `2px dashed ${isDragActive ? '#007bff' : '#ddd'}`,
            borderRadius: '8px',
            padding: '3rem 2rem',
            textAlign: 'center',
            cursor: 'pointer',
            backgroundColor: isDragActive ? '#f8f9fa' : '#fff',
            transition: 'all 0.3s ease'
          }}
        >
          <input {...getInputProps()} />
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>📄</div>
          {isDragActive ? (
            <p style={{ fontSize: '1.1rem', color: '#007bff', margin: 0 }}>
              Drop your resume files here...
            </p>
          ) : (
            <div>
              <p style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>
                Drag and drop your resume files here, or click to browse
              </p>
              <p style={{ color: '#666', fontSize: '0.9rem', margin: 0 }}>
                Supported formats: PDF, DOCX • Maximum size: {maxSizeInMB}MB
              </p>
            </div>
          )}
        </div>

        {/* Upload Progress */}
        {uploading && (
          <div style={{ marginTop: '1rem' }}>
            <div className="flex justify-between align-center" style={{ marginBottom: '0.5rem' }}>
              <span>Uploading...</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="progress-bar">
              <div 
                className="progress-fill" 
                style={{ width: `${uploadProgress}%` }}
              ></div>
            </div>
          </div>
        )}

        {/* Analysis Progress */}
        {analyzing && (
          <div className="alert alert-info" style={{ marginTop: '1rem' }}>
            <div className="flex align-center gap-1">
              <div className="loading-spinner" style={{ width: '20px', height: '20px' }}></div>
              <span>Analyzing resume with AI...</span>
            </div>
          </div>
        )}
      </div>

      {/* Error/Success Messages */}
      {error && (
        <div className="alert alert-error">
          {error}
          <button 
            onClick={() => setError(null)}
            style={{ 
              background: 'none', 
              border: 'none', 
              float: 'right', 
              cursor: 'pointer',
              fontSize: '1.2rem'
            }}
          >
            ×
          </button>
        </div>
      )}

      {success && (
        <div className="alert alert-success">
          {success}
          <button 
            onClick={() => setSuccess(null)}
            style={{ 
              background: 'none', 
              border: 'none', 
              float: 'right', 
              cursor: 'pointer',
              fontSize: '1.2rem'
            }}
          >
            ×
          </button>
        </div>
      )}

      {/* Uploaded Files */}
      {uploadedFiles.length > 0 && (
        <div className="card">
          <h3>Uploaded Resumes</h3>
          <div className="grid">
            {uploadedFiles.map((file) => (
              <div key={file.id} className="card" style={{ margin: 0 }}>
                <div className="flex justify-between align-center" style={{ marginBottom: '1rem' }}>
                  <div>
                    <h4 style={{ margin: 0, marginBottom: '0.25rem' }}>{file.name}</h4>
                    <p style={{ margin: 0, color: '#666', fontSize: '0.9rem' }}>
                      {formatFileSize(file.size)} • Uploaded {new Date(file.uploadDate).toLocaleDateString()}
                    </p>
                  </div>
                  <button
                    onClick={() => deleteFile(file.id)}
                    className="button button-danger"
                    style={{ padding: '0.5rem' }}
                  >
                    Delete
                  </button>
                </div>

                <div className="flex align-center gap-1" style={{ marginBottom: '1rem' }}>
                  <div
                    style={{
                      width: '12px',
                      height: '12px',
                      borderRadius: '50%',
                      backgroundColor: getStatusColor(file.analysisStatus)
                    }}
                  ></div>
                  <span style={{ fontSize: '0.9rem' }}>{getStatusText(file.analysisStatus)}</span>
                </div>

                {file.analysisResults && (
                  <div style={{ 
                    backgroundColor: '#4d4d4d', 
                    padding: '1rem', 
                    borderRadius: '4px',
                    fontSize: '0.9rem'
                  }}>
                    <h5 style={{ margin: '0 0 0.5rem 0', color: '#ffffff' }}>Analysis Results:</h5>
                    <p style={{ margin: '0 0 0.5rem 0', color: '#e0e0e0' }}>
                      <strong>Skills Found:</strong> {file.analysisResults.skills?.join(', ') || 'None detected'}
                    </p>
                    <p style={{ margin: '0 0 0.5rem 0', color: '#e0e0e0' }}>
                      <strong>Experience Level:</strong> {file.analysisResults.experienceLevel || 'Not determined'}
                    </p>
                    <p style={{ margin: '0 0 0.5rem 0', color: '#e0e0e0' }}>
                      <strong>Career Focus:</strong> {file.analysisResults.careerFocus || 'Not determined'}
                    </p>
                    {file.analysisResults.matchingJobs && (
                      <p style={{ margin: '0 0 0.5rem 0', color: '#e0e0e0' }}>
                        <strong>Potential Job Matches:</strong> {file.analysisResults.matchingJobs} jobs found
                      </p>
                    )}
                    {file.analysisResults.strengthScore && (
                      <p style={{ margin: 0, color: '#e0e0e0' }}>
                        <strong>Resume Strength:</strong> {file.analysisResults.strengthScore}/100
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Instructions */}
      <div className="card">
        <h3>Tips for Better Results</h3>
        <div className="grid grid-2">
          <div>
            <h4 style={{ color: '#007bff', marginBottom: '0.5rem' }}>📝 Format Your Resume</h4>
            <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
              <li>Use clear section headers (Experience, Education, Skills)</li>
              <li>Include specific technologies and tools you've used</li>
              <li>Quantify your achievements with numbers and metrics</li>
            </ul>
          </div>
          <div>
            <h4 style={{ color: '#28a745', marginBottom: '0.5rem' }}>🎯 Optimize for AI</h4>
            <ul style={{ paddingLeft: '1.5rem', color: '#666' }}>
              <li>Use standard job titles and industry terminology</li>
              <li>Include relevant keywords for your target roles</li>
              <li>Keep formatting simple and avoid complex layouts</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ResumeUpload;