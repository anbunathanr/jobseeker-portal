-- AI Job Matcher Database Schema
-- Jobs table for storing scraped job data

CREATE DATABASE IF NOT EXISTS ai_job_matcher;
USE ai_job_matcher;

CREATE TABLE IF NOT EXISTS jobs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    company VARCHAR(255) NOT NULL,
    location VARCHAR(255),
    description TEXT,
    salary_min DECIMAL(10,2),
    salary_max DECIMAL(10,2),
    job_type VARCHAR(50),
    remote BOOLEAN DEFAULT FALSE,
    date_posted VARCHAR(50),
    site VARCHAR(50),
    search_term_used VARCHAR(255),
    location_searched VARCHAR(255),
    scraped_timestamp VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    -- Indexes for performance
    INDEX idx_title (title),
    INDEX idx_company (company),
    INDEX idx_location (location),
    INDEX idx_site (site),
    INDEX idx_created_at (created_at),
    
    -- Unique constraint to prevent exact duplicates
    UNIQUE KEY unique_job (title, company, location, site)
);

-- Create indexes for common query patterns
CREATE INDEX idx_title_company ON jobs(title, company);
CREATE INDEX idx_location_remote ON jobs(location, remote);
CREATE INDEX idx_salary_range ON jobs(salary_min, salary_max);
CREATE INDEX idx_scraped_timestamp ON jobs(scraped_timestamp);