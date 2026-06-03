from fastapi import FastAPI, Request, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
import logging

from .config import settings
from .database import get_db, init_db
from .models import Review, PRDetails
from .schemas import ReviewResult, PRDetailsResponse, WebhookResponse
from .webhook_handler import webhook_handler
from .github_client import github_client

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered code review automation tool"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    logger.info("Starting up...")
    init_db()
    logger.info("Database initialized")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down...")

# Health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": settings.APP_NAME}

# GitHub webhook endpoint
@app.post("/webhook/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Handle GitHub webhook for pull requests"""
    
    # Temporarily disable signature verification for testing
    # signature = request.headers.get("X-Hub-Signature-256")
    # payload_body = await request.body()
    
    # if not github_client.verify_webhook_signature(payload_body, signature):
    #     logger.warning("Invalid webhook signature")
    #     raise HTTPException(status_code=401, detail="Invalid signature")
    
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")
    
    event_type = request.headers.get("X-GitHub-Event")
    
    if event_type == "pull_request":
        message, pr_details_id = await webhook_handler.handle_pull_request(payload, db)
        return WebhookResponse(message=message, task_id="", pr_details_id=pr_details_id)
    else:
        logger.info(f"Ignoring event type: {event_type}")
        return {"message": f"Ignored event: {event_type}"}

# API endpoints
@app.get("/api/reviews", response_model=List[ReviewResult])
async def get_all_reviews(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all reviews with pagination"""
    reviews = db.query(Review).order_by(Review.created_at.desc()).offset(skip).limit(limit).all()
    return reviews

@app.get("/api/reviews/{review_id}", response_model=ReviewResult)
async def get_review_by_id(review_id: int, db: Session = Depends(get_db)):
    """Get single review by ID"""
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review

@app.get("/api/prs", response_model=List[PRDetailsResponse])
async def get_all_prs(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get all pull requests with their reviews"""
    prs = db.query(PRDetails).order_by(PRDetails.created_at.desc()).offset(skip).limit(limit).all()
    return prs

@app.get("/api/prs/{pr_id}", response_model=PRDetailsResponse)
async def get_pr_by_id(pr_id: int, db: Session = Depends(get_db)):
    """Get single PR by ID"""
    pr = db.query(PRDetails).filter(PRDetails.id == pr_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")
    return pr

@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get review statistics"""
    total_reviews = db.query(Review).count()
    completed_reviews = db.query(Review).filter(Review.status == "completed").count()
    failed_reviews = db.query(Review).filter(Review.status == "failed").count()
    
    avg_score = db.query(func.avg(Review.overall_score)).filter(Review.overall_score.isnot(None)).scalar()
    
    return {
        "total_reviews": total_reviews,
        "completed_reviews": completed_reviews,
        "failed_reviews": failed_reviews,
        "average_score": float(avg_score) if avg_score else 0,
        "success_rate": (completed_reviews / total_reviews * 100) if total_reviews > 0 else 0
    }

# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )
