from celery import Task
from sqlalchemy.orm import Session
from .celery_app import celery_app
from .database import SessionLocal
from .models import Review, PRDetails, ReviewStatus
from .code_analyzer import code_analyzer
from .github_client import github_client
import logging
from datetime import datetime
from typing import List, Dict, Any
import asyncio

logger = logging.getLogger(__name__)

class DatabaseTask(Task):
    """Base task with database session handling"""
    _db = None
    
    @property
    def db(self) -> Session:
        if self._db is None:
            self._db = SessionLocal()
        return self._db
    
    def after_return(self, status, retval, task_id, args, kwargs, einfo):
        if self._db is not None:
            self._db.close()

@celery_app.task(base=DatabaseTask, bind=True)
def analyze_pull_request(self, pr_details_id: int):
    """Background task to analyze PR code"""
    logger.info(f"Starting analysis for PR details ID: {pr_details_id}")
    
    # Create async function to run async operations
    async def async_analysis():
        try:
            # Update review status to processing
            review = self.db.query(Review).filter(
                Review.pr_details_id == pr_details_id,
                Review.status == ReviewStatus.PENDING
            ).first()
            
            if not review:
                # Create new review
                review = Review(
                    pr_details_id=pr_details_id,
                    status=ReviewStatus.PROCESSING
                )
                self.db.add(review)
                self.db.commit()
                self.db.refresh(review)
            else:
                review.status = ReviewStatus.PROCESSING
                self.db.commit()
            
            # Get PR details
            pr_details = self.db.query(PRDetails).filter(
                PRDetails.id == pr_details_id
            ).first()
            
            if not pr_details:
                raise Exception(f"PR details not found for ID: {pr_details_id}")
            
            repo_full_name = f"{pr_details.repository_owner}/{pr_details.repository_name}"
            
            # Fetch PR files
            logger.info(f"Fetching files from PR #{pr_details.pr_number}")
            files = await github_client.get_pr_files(repo_full_name, pr_details.pr_number)
            
            total_files_reviewed = 0
            total_lines_reviewed = 0
            all_critical_issues = []
            all_warnings = []
            all_suggestions = []
            total_score = 0
            
            # Analyze each file
            for file in files:
                if file['status'] == 'removed':
                    continue
                
                filename = file['filename']
                language = code_analyzer.detect_language(filename)
                
                # Skip binary files and large files
                if file.get('changes', 0) > 1000:
                    all_warnings.append({
                        "line": None,
                        "message": f"File {filename} has {file['changes']} changes, skipping analysis"
                    })
                    continue
                
                # Get file content
                content = await github_client.get_file_content(
                    repo_full_name,
                    filename,
                    pr_details.branch_name
                )
                
                if not content:
                    continue
                
                # Analyze the file
                try:
                    result = await code_analyzer.analyze_code(content, language, filename)
                    
                    total_files_reviewed += 1
                    total_lines_reviewed += file.get('changes', 0)
                    total_score += result.get('overall_score', 0)
                    
                    all_critical_issues.extend(result.get('critical_issues', []))
                    all_warnings.extend(result.get('warnings', []))
                    all_suggestions.extend(result.get('suggestions', []))
                    
                    logger.info(f"Analyzed {filename}: Score {result.get('overall_score', 0)}")
                    
                except Exception as e:
                    logger.error(f"Error analyzing {filename}: {e}")
                    all_warnings.append({
                        "line": None,
                        "message": f"Failed to analyze {filename}: {str(e)}"
                    })
            
            # Calculate average score
            avg_score = total_score / total_files_reviewed if total_files_reviewed > 0 else 50
            
            # Format GitHub comment
            comment_body = format_github_comment(
                avg_score,
                all_critical_issues,
                all_warnings,
                all_suggestions
            )
            
            # Post comment to GitHub
            github_comment = await github_client.post_review_comment(
                repo_full_name,
                pr_details.pr_number,
                comment_body
            )
            
            # Update review record
            review.status = ReviewStatus.COMPLETED
            review.overall_score = avg_score
            review.critical_issues = all_critical_issues
            review.warnings = all_warnings
            review.suggestions = all_suggestions
            review.files_reviewed = total_files_reviewed
            review.lines_reviewed = total_lines_reviewed
            review.github_comment_id = github_comment.get('id')
            review.completed_at = datetime.utcnow()
            review.review_duration_ms = 0
            
            self.db.commit()
            
            logger.info(f"Completed analysis for PR #{pr_details.pr_number}")
            return {
                "status": "completed",
                "score": avg_score,
                "issues_found": len(all_critical_issues) + len(all_warnings),
                "files_reviewed": total_files_reviewed
            }
            
        except Exception as e:
            logger.error(f"Error in analyze_pull_request: {e}")
            
            # Update review with error
            review = self.db.query(Review).filter(
                Review.pr_details_id == pr_details_id
            ).first()
            
            if review:
                review.status = ReviewStatus.FAILED
                review.error_message = str(e)
                self.db.commit()
            
            raise
    
    # Run async function
    return asyncio.run(async_analysis())

def format_github_comment(score: float, critical: List, warnings: List, suggestions: List) -> str:
    """Format analysis results as GitHub markdown comment"""
    
    # Score emoji
    if score >= 80:
        score_emoji = "🟢"
    elif score >= 60:
        score_emoji = "🟡"
    else:
        score_emoji = "🔴"
    
    comment = f"""## 🤖 AI Code Review Results

{score_emoji} **Overall Score: {score:.1f}/100**

"""
    
    # Critical Issues
    if critical:
        comment += "### 🚨 Critical Issues (Must Fix)\n\n"
        for issue in critical:
            line_info = f" (Line {issue['line']})" if issue.get('line') else ""
            comment += f"- {issue['message']}{line_info}\n"
        comment += "\n"
    
    # Warnings
    if warnings:
        comment += "### ⚠️ Warnings (Should Fix)\n\n"
        for warning in warnings:
            line_info = f" (Line {warning['line']})" if warning.get('line') else ""
            comment += f"- {warning['message']}{line_info}\n"
        comment += "\n"
    
    # Suggestions
    if suggestions:
        comment += "### 💡 Suggestions (Nice to Have)\n\n"
        for suggestion in suggestions:
            line_info = f" (Line {suggestion['line']})" if suggestion.get('line') else ""
            comment += f"- **{suggestion['message']}**{line_info}\n"
            if suggestion.get('suggestion'):
                comment += f"  → {suggestion['suggestion']}\n"
        comment += "\n"
    
    # Summary
    comment += f"""---
### 📊 Summary
- 🚨 Critical issues: {len(critical)}
- ⚠️ Warnings: {len(warnings)}
- 💡 Suggestions: {len(suggestions)}

*This is an automated AI review. Please use your judgment for final decisions.*
"""
    
    return comment

@celery_app.task
def cleanup_old_reviews():
    """Clean up reviews older than 30 days"""
    from datetime import timedelta
    
    db = SessionLocal()
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        
        old_reviews = db.query(Review).filter(
            Review.created_at < cutoff_date
        ).delete()
        
        db.commit()
        logger.info(f"Cleaned up {old_reviews} old reviews")
        return {"cleaned": old_reviews}
    finally:
        db.close()
