import httpx
import hmac
import hashlib
import logging
from typing import Dict, Any, List, Optional
from .config import settings

logger = logging.getLogger(__name__)

class GitHubClient:
    """GitHub API client for PR operations"""
    
    def __init__(self):
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
    
    async def get_pr_diff(self, repo_full_name: str, pr_number: int) -> str:
        """Fetch PR diff content"""
        async with httpx.AsyncClient() as client:
            url = f"{self.base_url}/repos/{repo_full_name}/pulls/{pr_number}"
            headers = {**self.headers, "Accept": "application/vnd.github.v3.diff"}
            
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.text
    
    async def get_pr_files(self, repo_full_name: str, pr_number: int) -> List[Dict]:
        """Fetch list of files changed in PR"""
        async with httpx.AsyncClient() as client:
            url = f"{self.base_url}/repos/{repo_full_name}/pulls/{pr_number}/files"
            
            response = await client.get(url, headers=self.headers)
            response.raise_for_status()
            return response.json()
    
    async def post_review_comment(
        self, 
        repo_full_name: str, 
        pr_number: int, 
        body: str
    ) -> Dict:
        """Post review comment to PR"""
        async with httpx.AsyncClient() as client:
            url = f"{self.base_url}/repos/{repo_full_name}/pulls/{pr_number}/reviews"
            data = {
                "body": body,
                "event": "COMMENT"
            }
            
            response = await client.post(url, headers=self.headers, json=data)
            response.raise_for_status()
            return response.json()
    
    async def post_inline_comment(
        self,
        repo_full_name: str,
        pr_number: int,
        commit_id: str,
        path: str,
        line: int,
        body: str
    ) -> Dict:
        """Post inline comment on specific line"""
        async with httpx.AsyncClient() as client:
            url = f"{self.base_url}/repos/{repo_full_name}/pulls/{pr_number}/comments"
            data = {
                "body": body,
                "commit_id": commit_id,
                "path": path,
                "line": line,
                "side": "RIGHT"
            }
            
            response = await client.post(url, headers=self.headers, json=data)
            response.raise_for_status()
            return response.json()
    
    def verify_webhook_signature(self, payload_body: bytes, signature_header: str) -> bool:
        """Verify GitHub webhook signature"""
        if not signature_header:
            return False
        
        hash_object = hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode('utf-8'),
            msg=payload_body,
            digestmod=hashlib.sha256
        )
        expected_signature = f"sha256={hash_object.hexdigest()}"
        
        return hmac.compare_digest(expected_signature, signature_header)
    
    async def get_file_content(self, repo_full_name: str, file_path: str, ref: str) -> Optional[str]:
        """Get file content from repository"""
        async with httpx.AsyncClient() as client:
            url = f"{self.base_url}/repos/{repo_full_name}/contents/{file_path}"
            params = {"ref": ref}
            
            response = await client.get(url, headers=self.headers, params=params)
            
            if response.status_code == 200:
                data = response.json()
                import base64
                content = base64.b64decode(data['content']).decode('utf-8')
                return content
            
            return None

github_client = GitHubClient()