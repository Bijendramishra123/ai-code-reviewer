"""Test all imports"""
print("Testing imports...")

try:
    from app.main import app
    print("✅ main.py OK")
except Exception as e:
    print(f"❌ main.py: {e}")

try:
    from app.models import PRDetails, Review
    print("✅ models.py OK")
except Exception as e:
    print(f"❌ models.py: {e}")

try:
    from app.database import SessionLocal
    print("✅ database.py OK")
except Exception as e:
    print(f"❌ database.py: {e}")

try:
    from app.config import settings
    print("✅ config.py OK")
except Exception as e:
    print(f"❌ config.py: {e}")

try:
    from app.github_client import github_client
    print("✅ github_client.py OK")
except Exception as e:
    print(f"❌ github_client.py: {e}")

try:
    from app.celery_app import celery_app
    print("✅ celery_app.py OK")
except Exception as e:
    print(f"❌ celery_app.py: {e}")

try:
    from app.tasks import analyze_pull_request
    print("✅ tasks.py OK")
except Exception as e:
    print(f"❌ tasks.py: {e}")

try:
    from app.webhook_handler import webhook_handler
    print("✅ webhook_handler.py OK")
except Exception as e:
    print(f"❌ webhook_handler.py: {e}")

try:
    from app.code_analyzer import code_analyzer
    print("✅ code_analyzer.py OK")
except Exception as e:
    print(f"❌ code_analyzer.py: {e}")

print("\n✅ All imports tested!")
