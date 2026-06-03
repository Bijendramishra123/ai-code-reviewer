import logging
from typing import Dict, Any, Tuple
from sqlalchemy.orm import Session
from .models import PRDetails, Review, ReviewStatus
from .github_client import github_client
from .tasks import analyze_pull_request

logger = logging.getLogger(__name__)

class WebhookHandler:
    """Handle GitHub webhook events"""
    
    async def handle_pull_request(self, payload: Dict[str, Any], db: Session) -> Tuple[str, int]:
        """Process pull request webhook"""
        
        action = payload.get('action')
        
        # Only process opened, reopened, and synchronize events
        if action not in ['opened', 'reopened', 'synchronize']:
            logger.info(f"Ignoring PR action: {action}")
            return f"Ignored action: {action}", 0
        
        pr_data = payload.get('pull_request', {})
        repository = payload.get('repository', {})
        
        # Extract PR details
        pr_number = pr_data.get('number')
        pr_title = pr_data.get('title', '')
        pr_url = pr_data.get('html_url', '')
        repo_name = repository.get('name', '')
        repo_owner = repository.get('owner', {}).get('login', '')
        author = pr_data.get('user', {}).get('login', '')
        branch_name = pr_data.get('head', {}).get('ref', '')
        base_branch = pr_data.get('base', {}).get('ref', '')
        
        # Check if PR already exists
        existing_pr = db.query(PRDetails).filter(
            PRDetails.repository_owner == repo_owner,
            PRDetails.repository_name == repo_name,
            PRDetails.pr_number == pr_number
        ).first()
        
        if existing_pr:
            existing_pr.pr_title = pr_title
            existing_pr.pr_url = pr_url
            existing_pr.branch_name = branch_name
            existing_pr.base_branch = base_branch
            db.commit()
            db.refresh(existing_pr)
            pr_details_id = existing_pr.id
        else:
            # Create new PR record
            pr_details = PRDetails(
                pr_number=pr_number,
                pr_title=pr_title,
                pr_url=pr_url,
                repository_name=repo_name,
                repository_owner=repo_owner,
                author=author,
                branch_name=branch_name,
                base_branch=base_branch
            )
            db.add(pr_details)
            db.commit()
            db.refresh(pr_details)
            pr_details_id = pr_details.id
        
        # Create pending review
        review = Review(
            pr_details_id=pr_details_id,
            status=ReviewStatus.PENDING
        )
        db.add(review)
        db.commit()
        
        # Trigger async analysis task
        task = analyze_pull_request.delay(pr_details_id)
        
        logger.info(f"PR #{pr_number} queued for analysis. Task ID: {task.id}")
        
        return f"PR #{pr_number} queued for analysis", pr_details_id

webhook_handler = WebhookHandler()
