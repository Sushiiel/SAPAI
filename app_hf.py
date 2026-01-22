"""
Hugging Face Space deployment entry point
This file wraps the main app.py for Hugging Face Spaces
"""
import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(__file__))

# Import the main app (will import from app.py)
# The app.py file contains the Flask application
exec(open('app.py').read())

# Hugging Face Spaces uses PORT environment variable
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 7860))
    app.run(host='0.0.0.0', port=port, debug=False)
