import json
import logging
from typing import Dict, Any, List
from groq import Groq
from .config import settings

logger = logging.getLogger(__name__)

class CodeAnalyzer:
    def __init__(self):
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL
    
    def _build_prompt(self, code: str, language: str, filename: str) -> str:
        return f"""Analyze this {language} code from file '{filename}' for security vulnerabilities:

CODE:
{code[:2000]}

Look for these SPECIFIC issues:
1. Hardcoded passwords/API keys/tokens (e.g., "password =", "API_KEY =", "SECRET =")
2. SQL injection (string concatenation in SQL queries)
3. Command injection (os.system, subprocess.call with user input)
4. Weak cryptography (MD5, SHA1)
5. Division by zero (no validation before division)
6. Unused imports/variables

Return ONLY valid JSON with this structure:
{{"critical_issues": [{{"line": <line_number>, "message": "<issue>"}}], "warnings": [{{"line": <line_number>, "message": "<issue>"}}], "suggestions": [{{"line": <line_number>, "message": "<issue>", "suggestion": "<fix>"}}], "overall_score": <0-100>}}

If no issues found, return empty arrays and score 100."""
    
    async def analyze_code(self, code: str, language: str, filename: str) -> Dict[str, Any]:
        try:
            logger.info(f"Analyzing {filename}")
            prompt = self._build_prompt(code, language, filename)
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a security expert. Return ONLY valid JSON. No explanations."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=1000
            )
            
            response_text = completion.choices[0].message.content.strip()
            
            # Clean markdown
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            result = json.loads(response_text)
            
            return {
                "critical_issues": result.get("critical_issues", []),
                "warnings": result.get("warnings", []),
                "suggestions": result.get("suggestions", []),
                "overall_score": result.get("overall_score", 50)
            }
        except Exception as e:
            logger.error(f"Error: {e}")
            return {
                "critical_issues": [],
                "warnings": [{"line": 1, "message": f"Analysis error: {str(e)}"}],
                "suggestions": [],
                "overall_score": 50
            }
    
    def detect_language(self, filename: str) -> str:
        ext = filename.split('.')[-1].lower() if '.' in filename else ''
        mapping = {'py': 'python', 'js': 'javascript', 'ts': 'typescript', 'java': 'java'}
        return mapping.get(ext, 'text')

code_analyzer = CodeAnalyzer()
