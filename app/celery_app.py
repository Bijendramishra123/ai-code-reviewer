from celery import Celery
from .config import settings
import logging
import ssl

logger = logging.getLogger(__name__)

# Get Redis URL
redis_url = settings.REDIS_URL

# Remove any query parameters for Celery
if '?' in redis_url:
    redis_url = redis_url.split('?')[0]

# SSL configuration for Upstash Redis
ssl_config = {
    'ssl_cert_reqs': ssl.CERT_NONE,
    'ssl_check_hostname': False
}

# Create Celery app
celery_app = Celery(
    "ai_code_reviewer",
    broker=redis_url,
    backend=redis_url,
    include=["app.tasks"]
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,
    task_soft_time_limit=25 * 60,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
    broker_connection_retry_on_startup=True,
    broker_use_ssl=ssl_config,
    redis_backend_use_ssl=ssl_config,
)

logger.info(f"Celery app configured with broker: {redis_url}")
