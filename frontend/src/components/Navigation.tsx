import React from 'react';
import { Link } from 'react-router-dom';

interface NavigationProps {
  user: any;
  signOut: () => void;
}

const Navigation: React.FC<NavigationProps> = ({ user, signOut }) => {
  return (
    <nav className="navigation">
      <div>
        <h2>AI Job Matcher</h2>
      </div>
      <ul className="nav-links">
        <li><Link to="/">Dashboard</Link></li>
        <li><Link to="/job-search">Job Search</Link></li>
        <li><Link to="/resume-upload">Resume Upload</Link></li>
        <li><Link to="/recommendations">Recommendations</Link></li>
        <li><Link to="/interview">Interview</Link></li>
        <li><Link to="/reports">Reports</Link></li>
      </ul>
      <div>
        <span>Welcome, {user?.username}</span>
        <button onClick={signOut} className="button" style={{ marginLeft: '1rem' }}>
          Sign Out
        </button>
      </div>
    </nav>
  );
};

export default Navigation;