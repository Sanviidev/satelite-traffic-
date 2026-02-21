import sys
import os
import uvicorn

# Ensure the script's directory is on sys.path so `from main import app` works
sys.path.insert(0, os.path.dirname(__file__))
from main import app

if __name__ == '__main__':
    # Run without the auto-reloader to avoid import string resolution issues
    uvicorn.run(app, host='127.0.0.1', port=8000)
