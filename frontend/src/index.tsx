import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';
import { Amplify } from 'aws-amplify';
import { ConfigManager, ErrorHandler } from './utils/awsServices';

// Validate configuration before starting the app
if (!ConfigManager.validateConfig()) {
  console.error('Invalid configuration detected. Please check your environment variables.');
}

const config = ConfigManager.getConfig();

// AWS Amplify configuration with comprehensive service integration
const amplifyConfig = {
  Auth: {
    Cognito: {
      userPoolId: config.aws.userPoolId,
      userPoolClientId: config.aws.userPoolClientId,
      identityPoolId: config.aws.identityPoolId
    }
  },
  API: {
    REST: {
      'ai-job-matcher-api': {
        endpoint: config.aws.apiUrl,
        region: config.aws.region
      }
    }
  },
  Storage: {
    S3: {
      bucket: config.aws.resumesBucket,
      region: config.aws.region
    }
  }
};

try {
  Amplify.configure(amplifyConfig);
  console.log('AWS Amplify configured successfully');
} catch (error) {
  ErrorHandler.logError(error as Error, 'AmplifyConfiguration');
}

// Global error handler for unhandled promise rejections
window.addEventListener('unhandledrejection', (event) => {
  ErrorHandler.logError(new Error(event.reason), 'UnhandledPromiseRejection');
});

// Global error handler for uncaught exceptions
window.addEventListener('error', (event) => {
  ErrorHandler.logError(event.error, 'UncaughtException');
});

const root = ReactDOM.createRoot(
  document.getElementById('root') as HTMLElement
);

root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);