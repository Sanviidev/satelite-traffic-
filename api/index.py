# Vercel serverless function entry point
import sys
import os
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

# Import the FastAPI app
from main import app

# Export for Vercel (ASGI application)
# Vercel will handle this as an ASGI app
