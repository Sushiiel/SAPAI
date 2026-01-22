"""
Hugging Face Space deployment entry point
This file imports the Flask app from app.py for Hugging Face Spaces deployment
"""
import os
import sys

# Import the Flask app from app.py
# We need to import it as a module
sys.path.insert(0, os.path.dirname(__file__))

# Import app from the main app.py file
from app import app

# Hugging Face Spaces uses PORT environment variable
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 7860))
    print(f"🚀 Starting SAP HANA Cloud AI Platform on Hugging Face Space...")
    print(f"📍 Server running on port {port}")
    app.run(host='0.0.0.0', port=port, debug=False)
