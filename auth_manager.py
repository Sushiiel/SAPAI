import firebase_admin
from firebase_admin import credentials, auth
import os
import json

# Initialize Firebase Admin SDK
try:
    # Check if Firebase app is already initialized
    firebase_admin.get_app()
except ValueError:
    try:
        # Path to your service account JSON file
        # Try multiple possible locations
        service_account_path = None
        possible_paths = [
            os.path.join(os.path.dirname(__file__), 'firebase-service-account.json'),
            os.path.join(os.path.dirname(__file__), 'sap-project-33b0c-firebase-adminsdk-fbsvc-f7bd026de2.json'),
            '/Users/mymac/Desktop/Fradulent ML/sap-project-33b0c-firebase-adminsdk-fbsvc-f7bd026de2.json'
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                service_account_path = path
                break
        
        if os.path.exists(service_account_path):
            # Initialize with service account file
            cred = credentials.Certificate(service_account_path)
            firebase_admin.initialize_app(cred, {
                'storageBucket': 'sap-project-33b0c.appspot.com'  # Your Firebase Storage bucket
            })
            print("✅ Firebase Admin SDK initialized with service account")
        else:
            # Fallback to environment variable if file not found
            if os.environ.get('FIREBASE_SERVICE_ACCOUNT'):
                cred_dict = json.loads(os.environ.get('FIREBASE_SERVICE_ACCOUNT'))
                cred = credentials.Certificate(cred_dict)
                firebase_admin.initialize_app(cred)
                print("✅ Firebase Admin SDK initialized with environment variable")
            else:
                # For development only - not recommended for production
                print("⚠️  WARNING: Firebase Admin not properly initialized. Using limited functionality.")
                firebase_admin.initialize_app()
    except Exception as e:
        print(f"❌ Firebase Admin initialization error: {e}")
        print("❌ Authentication and Firebase features may not work correctly")

def verify_firebase_token(id_token):
    """Verify Firebase ID token and return decoded token"""
    try:
        decoded_token = auth.verify_id_token(id_token)
        return decoded_token
    except Exception as e:
        print(f"Token verification error: {e}")
        return None

def get_user_from_token(request):
    """Extract and verify user from request Authorization header"""
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return None
    
    id_token = auth_header.split('Bearer ')[1]
    decoded_token = verify_firebase_token(id_token)
    
    if decoded_token:
        return {
            'uid': decoded_token['uid'],
            'email': decoded_token.get('email'),
            'email_verified': decoded_token.get('email_verified', False)
        }
    return None
