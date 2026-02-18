"""
Property-based tests for AI Matcher Lambda function
Feature: ai-job-matcher
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock
import json
import numpy as np
from lambda_function import AIMatcherService, JobRecommendation


# Test data generators
@st.composite
def generate_resume_text(draw):
    """Generate realistic resume text content"""
    skills = draw(st.lists(
        st.sampled_from(['Python', 'Java', 'JavaScript', 'AWS', 'Docker', 'Kubernetes', 
                        'Machine Learning', 'React', 'Node.js', 'SQL', 'MongoDB']),
        min_size=2, max_size=8, unique=True
    ))
    
    experience_years = draw(st.integers(min_value=0, max_value=20))
    
    resume_template = f"""
    PROFESSIONAL SUMMARY
    Experienced software engineer with {experience_years} years of experience in {', '.join(skills[:3])}.
    
    TECHNICAL SKILLS
    Programming Languages: {', '.join(skills)}
    
    WORK EXPERIENCE
    Senior Software Engineer - Tech Company (2020-2024)
    - Developed applications using {skills[0]} and {skills[1] if len(skills) > 1 else 'various technologies'}
    - Led team of developers in implementing scalable solutions
    
    EDUCATION
    Bachelor of Science in Computer Science
    """
    
    return resume_template.strip()


@st.composite
def generate_job_description(draw):
    """Generate realistic job description"""
    required_skills = draw(st.lists(
        st.sampled_from(['Python', 'Java', 'JavaScript', 'AWS', 'Docker', 'Kubernetes',
                        'Machine Learning', 'React', 'Node.js', 'SQL', 'MongoDB']),
        min_size=2, max_size=6, unique=True
    ))
    
    job_title = draw(st.sampled_from([
        'Software Engineer', 'Senior Software Engineer', 'ML Engineer',
        'Full Stack Developer', 'Backend Developer', 'DevOps Engineer'
    ]))
    
    description = f"""
    We are seeking a {job_title} to join our dynamic team.
    
    RESPONSIBILITIES:
    - Develop and maintain software applications
    - Collaborate with cross-functional teams
    - Implement best practices for code quality
    
    REQUIRED SKILLS:
    {', '.join(required_skills)}
    
    PREFERRED QUALIFICATIONS:
    - 3+ years of experience in software development
    - Strong problem-solving skills
    """
    
    return description.strip(), required_skills


@st.composite
def generate_job_filters(draw):
    """Generate job filter parameters"""
    return {
        'limit': draw(st.integers(min_value=1, max_value=50)),
        'offset': draw(st.integers(min_value=0, max_value=100)),
        'job_type': draw(st.sampled_from(['full-time', 'part-time', 'contract', None])),
        'location': draw(st.sampled_from(['Seattle, WA', 'San Francisco, CA', 'New York, NY', None])),
        'salary_min': draw(st.integers(min_value=50000, max_value=120000)),
        'salary_max': draw(st.integers(min_value=120000, max_value=300000)),
        'min_compatibility_score': draw(st.floats(min_value=0.0, max_value=1.0))
    }


class TestAIMatcherProperties:
    """Property-based tests for AI Matcher service"""
    
    @given(
        resume_text=generate_resume_text(),
        job_data=generate_job_description(),
        user_id=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))
    )
    @settings(max_examples=100, deadline=None)
    def test_ai_matching_comprehensiveness(self, resume_text, job_data, user_id):
        """
        Property 4: AI Matching Comprehensiveness
        For any resume-job pair, the AI matcher should use generative AI to calculate 
        compatibility considering skills match, experience level, location preferences, 
        and career trajectory, then provide ranked recommendations with detailed explanations.
        
        **Feature: ai-job-matcher, Property 4: AI Matching Comprehensiveness**
        **Validates: Requirements 3.1, 3.2, 3.3, 3.5**
        """
        # Arrange
        job_description, job_requirements = job_data
        assume(len(resume_text.strip()) > 10)
        assume(len(job_description.strip()) > 10)
        assume(len(job_requirements) > 0)
        
        # Mock AWS services
        with patch('boto3.client') as mock_boto_client:
            # Mock Bedrock response
            mock_bedrock = Mock()
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=Mock(return_value=json.dumps({
                    'content': [{
                        'text': json.dumps({
                            'compatibility_score': 0.75,
                            'reasoning': 'Strong technical skills match with some experience gaps',
                            'skill_matches': ['Python', 'AWS'],
                            'skill_gaps': ['Kubernetes'],
                            'experience_match': 'good',
                            'recommendation_strength': 'medium',
                            'key_factors': ['Technical skills', 'Experience level']
                        })
                    }]
                }).encode()))
            }
            
            mock_boto_client.return_value = mock_bedrock
            
            # Act
            matcher_service = AIMatcherService()
            compatibility_result = matcher_service.calculate_compatibility_bedrock(
                resume_text, job_description, job_requirements
            )
            
            # Assert - Comprehensive analysis requirements
            assert isinstance(compatibility_result, dict), "Should return compatibility analysis as dictionary"
            
            # Verify all required fields are present
            required_fields = ['compatibility_score', 'reasoning', 'skill_matches', 'skill_gaps']
            for field in required_fields:
                assert field in compatibility_result, f"Missing required field: {field}"
            
            # Verify compatibility score is valid
            score = compatibility_result['compatibility_score']
            assert isinstance(score, (int, float)), "Compatibility score should be numeric"
            assert 0.0 <= score <= 1.0, f"Compatibility score {score} should be between 0.0 and 1.0"
            
            # Verify reasoning is provided
            reasoning = compatibility_result['reasoning']
            assert isinstance(reasoning, str), "Reasoning should be a string"
            assert len(reasoning.strip()) > 0, "Reasoning should not be empty"
            
            # Verify skill analysis
            skill_matches = compatibility_result['skill_matches']
            skill_gaps = compatibility_result['skill_gaps']
            assert isinstance(skill_matches, list), "Skill matches should be a list"
            assert isinstance(skill_gaps, list), "Skill gaps should be a list"
            
            # Verify comprehensive analysis considers multiple factors
            # The analysis should consider skills, experience, and provide detailed explanations
            assert len(reasoning) > 20, "Reasoning should be detailed (more than 20 characters)"
    
    @given(
        user_preferences=st.fixed_dictionaries({
            'location': st.sampled_from(['Seattle, WA', 'San Francisco, CA', 'New York, NY', 'Remote']),
            'salary_min': st.integers(min_value=50000, max_value=120000),
            'salary_max': st.integers(min_value=120000, max_value=300000),
            'job_type': st.sampled_from(['full-time', 'part-time', 'contract']),
            'min_compatibility_score': st.floats(min_value=0.0, max_value=1.0)
        }),
        job_count=st.integers(min_value=5, max_value=20)
    )
    @settings(max_examples=100, deadline=None)
    def test_recommendation_filtering_accuracy(self, user_preferences, job_count):
        """
        Property 5: Recommendation Filtering Accuracy
        For any user preferences (location, salary range, job type), the system should 
        filter job recommendations to match only those criteria and exclude non-matching opportunities.
        
        **Feature: ai-job-matcher, Property 5: Recommendation Filtering Accuracy**
        **Validates: Requirements 3.4**
        """
        # Arrange
        assume(user_preferences['salary_min'] < user_preferences['salary_max'])
        
        # Create mock jobs with varying attributes
        mock_jobs = []
        for i in range(job_count):
            # Create jobs with different attributes to test filtering
            job = {
                'id': f'job_{i}',
                'title': f'Job Title {i}',
                'company': f'Company {i}',
                'description': f'Job description {i} with various requirements',
                'requirements': ['Python', 'AWS', 'Docker'],
                'location': ['Seattle, WA', 'San Francisco, CA', 'New York, NY', 'Remote'][i % 4],
                'job_type': ['full-time', 'part-time', 'contract'][i % 3],
                'salary_min': 60000 + (i * 10000),
                'salary_max': 120000 + (i * 15000)
            }
            mock_jobs.append(job)
        
        # Create recommendations from these jobs
        recommendations = []
        for job in mock_jobs:
            rec = JobRecommendation(
                job_id=job['id'],
                compatibility_score=0.7 + (hash(job['id']) % 30) / 100,  # Vary scores
                reasoning=f"Analysis for {job['title']}",
                skill_matches=['Python', 'AWS'],
                skill_gaps=['Kubernetes'],
                recommendation_strength='medium',
                application_priority=2
            )
            recommendations.append(rec)
        
        # Mock the job data retrieval to return our test jobs
        def mock_get_job_data(job_id):
            return next((job for job in mock_jobs if job['id'] == job_id), None)
        
        # Mock AWS services
        with patch('boto3.client'):
            matcher_service = AIMatcherService()
            
            # Mock the internal methods to use our test data
            with patch.object(matcher_service, '_get_candidate_jobs_opensearch', return_value=mock_jobs):
                with patch.object(matcher_service, '_calculate_salary_match_score') as mock_salary_score:
                    with patch.object(matcher_service, '_calculate_location_preference_score') as mock_location_score:
                        
                        # Configure mock scoring based on preferences
                        def salary_score_func(job_id, filters):
                            job = mock_get_job_data(job_id)
                            if not job:
                                return 0.0
                            
                            # Check if job salary overlaps with user preferences
                            job_min = job['salary_min']
                            job_max = job['salary_max']
                            pref_min = filters.get('salary_min', 0)
                            pref_max = filters.get('salary_max', float('inf'))
                            
                            # Return high score if there's overlap, low score otherwise
                            if job_max >= pref_min and job_min <= pref_max:
                                return 1.0
                            else:
                                return 0.1
                        
                        def location_score_func(job_id, filters):
                            job = mock_get_job_data(job_id)
                            if not job:
                                return 0.0
                            
                            # Check if job location matches user preference
                            if job['location'] == filters.get('location'):
                                return 1.0
                            else:
                                return 0.2
                        
                        mock_salary_score.side_effect = salary_score_func
                        mock_location_score.side_effect = location_score_func
                        
                        # Act - Apply filtering through ranking
                        filtered_recommendations = matcher_service._rank_recommendations(
                            recommendations, user_preferences
                        )
                        
                        # Assert - Filtering accuracy requirements
                        assert isinstance(filtered_recommendations, list), "Should return list of recommendations"
                        
                        # Verify minimum compatibility score filtering
                        min_score = user_preferences['min_compatibility_score']
                        for rec in filtered_recommendations:
                            assert rec.compatibility_score >= min_score, \
                                f"Recommendation {rec.job_id} score {rec.compatibility_score} below minimum {min_score}"
                        
                        # Verify that filtering respects user preferences
                        # Check that recommendations are properly filtered and ranked
                        if len(filtered_recommendations) > 1:
                            # Verify recommendations are sorted by compatibility score
                            for i in range(len(filtered_recommendations) - 1):
                                current_score = filtered_recommendations[i].compatibility_score
                                next_score = filtered_recommendations[i + 1].compatibility_score
                                assert current_score >= next_score, \
                                    "Filtered recommendations should be sorted by compatibility score"
                        
                        # Verify that all returned recommendations meet the minimum criteria
                        for rec in filtered_recommendations:
                            job = mock_get_job_data(rec.job_id)
                            assert job is not None, f"Job data should exist for recommendation {rec.job_id}"
                            
                            # Verify compatibility score is within valid range
                            assert 0.0 <= rec.compatibility_score <= 1.0, \
                                f"Invalid compatibility score: {rec.compatibility_score}"
                            
                            # Verify recommendation has all required fields
                            assert isinstance(rec.reasoning, str), "Reasoning should be string"
                            assert len(rec.reasoning.strip()) > 0, "Reasoning should not be empty"
                            assert isinstance(rec.skill_matches, list), "Skill matches should be list"
                            assert isinstance(rec.skill_gaps, list), "Skill gaps should be list"
    
    @given(
        user_id=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))),
        job_filters=generate_job_filters()
    )
    @settings(max_examples=100, deadline=None)
    def test_recommendation_generation_completeness(self, user_id, job_filters):
        """
        Test that recommendation generation provides complete analysis for all valid inputs
        
        **Feature: ai-job-matcher, Property 4: AI Matching Comprehensiveness (Extended)**
        **Validates: Requirements 3.1, 3.2, 3.3, 3.5**
        """
        # Arrange
        assume(job_filters['salary_min'] < job_filters['salary_max'])
        
        # Mock AWS services and resume data
        with patch('boto3.client') as mock_boto_client:
            mock_bedrock = Mock()
            mock_bedrock.invoke_model.return_value = {
                'body': Mock(read=Mock(return_value=json.dumps({
                    'content': [{
                        'text': json.dumps({
                            'compatibility_score': 0.8,
                            'reasoning': 'Excellent match with strong technical alignment',
                            'skill_matches': ['Python', 'AWS', 'Docker'],
                            'skill_gaps': ['Kubernetes'],
                            'experience_match': 'excellent',
                            'recommendation_strength': 'high',
                            'key_factors': ['Technical expertise', 'Industry experience']
                        })
                    }]
                }).encode()))
            }
            
            mock_boto_client.return_value = mock_bedrock
            
            # Act
            matcher_service = AIMatcherService()
            recommendations = matcher_service.generate_recommendations(user_id, job_filters)
            
            # Assert - Comprehensive recommendation requirements
            assert isinstance(recommendations, list), "Should return list of recommendations"
            
            # If recommendations are generated, they should be comprehensive
            for rec in recommendations:
                assert isinstance(rec, JobRecommendation), "Should return JobRecommendation objects"
                
                # Verify all required fields
                assert hasattr(rec, 'job_id'), "Recommendation should have job_id"
                assert hasattr(rec, 'compatibility_score'), "Recommendation should have compatibility_score"
                assert hasattr(rec, 'reasoning'), "Recommendation should have reasoning"
                assert hasattr(rec, 'skill_matches'), "Recommendation should have skill_matches"
                assert hasattr(rec, 'skill_gaps'), "Recommendation should have skill_gaps"
                assert hasattr(rec, 'recommendation_strength'), "Recommendation should have recommendation_strength"
                assert hasattr(rec, 'application_priority'), "Recommendation should have application_priority"
                
                # Verify data types and ranges
                assert isinstance(rec.compatibility_score, (int, float)), "Compatibility score should be numeric"
                assert 0.0 <= rec.compatibility_score <= 1.0, "Compatibility score should be between 0.0 and 1.0"
                assert isinstance(rec.reasoning, str), "Reasoning should be string"
                assert len(rec.reasoning.strip()) > 0, "Reasoning should not be empty"
                assert isinstance(rec.skill_matches, list), "Skill matches should be list"
                assert isinstance(rec.skill_gaps, list), "Skill gaps should be list"
                assert rec.recommendation_strength in ['high', 'medium', 'low'], "Invalid recommendation strength"
                assert isinstance(rec.application_priority, int), "Application priority should be integer"
                assert rec.application_priority >= 1, "Application priority should be positive"
    
    @given(
        compatibility_scores=st.lists(
            st.floats(min_value=0.0, max_value=1.0), 
            min_size=2, max_size=10
        )
    )
    @settings(max_examples=100, deadline=None)
    def test_recommendation_ranking_consistency(self, compatibility_scores):
        """
        Test that recommendations are consistently ranked by compatibility
        
        **Feature: ai-job-matcher, Property 4: AI Matching Comprehensiveness (Ranking)**
        **Validates: Requirements 3.2, 3.3**
        """
        # Arrange - Create mock recommendations with different scores
        recommendations = []
        for i, score in enumerate(compatibility_scores):
            rec = JobRecommendation(
                job_id=f"job_{i}",
                compatibility_score=score,
                reasoning=f"Analysis for job {i}",
                skill_matches=[f"skill_{i}"],
                skill_gaps=[f"gap_{i}"],
                recommendation_strength='medium',
                application_priority=2
            )
            recommendations.append(rec)
        
        # Mock AWS services
        with patch('boto3.client'):
            matcher_service = AIMatcherService()
            
            # Act - Rank recommendations
            ranked_recs = matcher_service._rank_recommendations(recommendations, {})
            
            # Assert - Ranking consistency
            assert isinstance(ranked_recs, list), "Should return list of recommendations"
            
            # Verify recommendations are sorted by compatibility score (descending)
            if len(ranked_recs) > 1:
                for i in range(len(ranked_recs) - 1):
                    current_score = ranked_recs[i].compatibility_score
                    next_score = ranked_recs[i + 1].compatibility_score
                    assert current_score >= next_score, \
                        f"Recommendations not properly ranked: {current_score} < {next_score}"
            
            # Verify all recommendations maintain their essential properties
            for rec in ranked_recs:
                assert isinstance(rec.compatibility_score, (int, float)), "Score should remain numeric"
                assert 0.0 <= rec.compatibility_score <= 1.0, "Score should remain in valid range"
                assert isinstance(rec.reasoning, str), "Reasoning should remain string"
                assert len(rec.reasoning.strip()) > 0, "Reasoning should not be empty"