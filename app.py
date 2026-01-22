from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for, make_response
from flask_cors import CORS
import joblib
import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import os
import threading
from functools import wraps
import jwt

from dataset_manager import DatasetValidator, DatasetManager, validate_and_upload_dataset
from dynamic_schema_manager import DynamicSchemaManager, create_custom_table_workflow
from auth_manager import get_user_from_token, verify_firebase_token
from user_schema_manager import UserSchemaManager

app = Flask(__name__, static_folder='static')
CORS(app, supports_credentials=True)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-key-change-in-production')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)

# Configure session
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Create necessary directories
os.makedirs('uploads', exist_ok=True)
os.makedirs('static/uploads', exist_ok=True)

# Firebase Admin SDK is initialized in auth_manager.py

# JWT Token functions
def create_jwt_token(user_id, email):
    """Create a JWT token for the user"""
    payload = {
        'user_id': user_id,
        'email': email,
        'exp': datetime.utcnow() + app.config['JWT_ACCESS_TOKEN_EXPIRES']
    }
    return jwt.encode(payload, app.config['JWT_SECRET_KEY'], algorithm='HS256')

def verify_jwt_token(token):
    """Verify a JWT token"""
    try:
        payload = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# HANA Configuration
HANA_CONFIG = {
    'user': 'DBADMIN',
    'password': '595162sushiielA@',
    'host': '8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com'
}

# User schema manager (initialized after HANA_CONFIG)
user_schema_manager = UserSchemaManager(
    HANA_CONFIG['user'],
    HANA_CONFIG['password'],
    HANA_CONFIG['host']
)
user_schema_manager.connect()

# Training status
training_status = {
    'is_training': False,
    'progress': 0,
    'message': 'No training in progress',
    'last_trained': None
}

def load_or_train_models():
    """Load models if they exist, otherwise train new ones"""
    models = {}
    model_files = {
        'xgboost': 'models/xgboost.pkl',
        'random_forest': 'models/random_forest.pkl',
        'gradient_boosting': 'models/gradient_boosting.pkl',
        'neural_network': 'models/neural_network.pkl',
        'isolation_forest': 'models/isolation_forest.pkl'
    }
    
    # Check if any model is missing or corrupted
    need_retrain = False
    for name, path in model_files.items():
        if not os.path.exists(path):
            print(f"Model {name} not found at {path}")
            need_retrain = True
            break
    
    # If any model is missing or corrupted, retrain all models
    if need_retrain:
        print("Some models are missing or corrupted. Retraining all models...")
        from train_advanced_models import train_and_save_models
        train_and_save_models()
    
    # Load models
    print("Loading models...")
    for name, path in model_files.items():
        try:
            models[name] = joblib.load(path)
            print(f"Loaded {name} model successfully")
        except Exception as e:
            print(f"Error loading {name} model: {e}")
            # For XGBoost, try alternative loading method
            if name == 'xgboost':
                try:
                    import pickle
                    with open(path, 'rb') as f:
                        models[name] = pickle.load(f)
                    print(f"Loaded {name} model with pickle successfully")
                except Exception as e2:
                    print(f"Failed to load {name} with pickle too: {e2}")
            models[name] = None
    
    # Load or create scaler
    scaler_path = 'models/scaler.pkl'
    try:
        if os.path.exists(scaler_path):
            scaler = joblib.load(scaler_path)
            print("Loaded scaler successfully")
        else:
            print("Scaler not found. Initializing a new one.")
            from sklearn.preprocessing import StandardScaler
            scaler = StandardScaler()
            joblib.dump(scaler, scaler_path)
    except Exception as e:
        print(f"Error loading scaler: {e}")
        from sklearn.preprocessing import StandardScaler
        scaler = StandardScaler()
    
    return models, scaler

# Initialize models and scaler
models, scaler = load_or_train_models()

# Load feature info
try:
    with open('models/feature_info.json', 'r') as f:
        feature_info = json.load(f)
except FileNotFoundError:
    # Default feature info if file doesn't exist
    feature_info = {
        'feature_names': ['transaction_amount', 'amount_paid', 'amount_difference', 'underpayment_flag', 'vehicle_speed', 'speed_anomaly_flag'],
        'feature_names_with_anomaly': ['transaction_amount', 'amount_paid', 'amount_difference', 'underpayment_flag', 'vehicle_speed', 'speed_anomaly_flag', 'anomaly_score'],
        'target_column': 'fraud_label',
        'table_name': 'V_TOLL_FRAUD_FEATURES'
    }

# Load model comparison
model_comparison = pd.read_csv('models/model_comparison.csv')
feature_importance = pd.read_csv('models/feature_importance.csv')

print("✅ All models loaded successfully!")

# Authentication decorator
def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_user_from_token(request)
        if not user:
            # Check if token is in localStorage (for frontend)
            # For API routes, require Authorization header
            if request.path.startswith('/api/'):
                return jsonify({
                    'success': False,
                    'error': 'Authentication required',
                    'redirect': '/login'
                }), 401
            return redirect('/login')
        
        # Add user info to request context
        request.user = user
        request.user_schema = user_schema_manager.get_user_schema(user['uid'])
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    # Frontend handles authentication check via Firebase
    # Backend just renders the template
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            # Get the ID token from the request
            id_token = request.json.get('token')
            if not id_token:
                return jsonify({'error': 'No token provided'}), 400
            
            # Verify the ID token
            decoded_token = verify_firebase_token(id_token)
            if not decoded_token:
                return jsonify({'error': 'Invalid token'}), 401
            
            # Create a session for the user
            session['token'] = id_token
            session['user_id'] = decoded_token.get('uid')
            session['email'] = decoded_token.get('email')
            
            # Create a JWT token for API authentication
            jwt_token = create_jwt_token(decoded_token['uid'], decoded_token.get('email', ''))
            
            response = make_response(jsonify({
                'message': 'Login successful',
                'user': {
                    'uid': decoded_token.get('uid'),
                    'email': decoded_token.get('email'),
                    'email_verified': decoded_token.get('email_verified', False)
                }
            }))
            
            # Set HTTP-only cookie for JWT
            response.set_cookie(
                'token', 
                jwt_token,
                httponly=True,
                secure=app.config['SESSION_COOKIE_SECURE'],
                samesite='Lax',
                max_age=3600  # 1 hour
            )
            
            return response
            
        except Exception as e:
            print(f"Login error: {e}")
            return jsonify({'error': 'Login failed'}), 500
    
    # GET request - render login page
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Log out the current user"""
    session.clear()
    response = make_response(redirect(url_for('login')))
    response.delete_cookie('token')
    return response

@app.route('/api/register-user', methods=['POST'])
def register_user():
    """Register a new user and create their schema"""
    try:
        user = get_user_from_token(request)
        if not user:
            return jsonify({
                'success': False,
                'error': 'Invalid authentication token'
            }), 401
        
        data = request.json
        uid = data.get('uid') or user['uid']
        email = data.get('email') or user['email']
        
        # Create user schema
        success, schema_name, message = user_schema_manager.create_user_schema(uid, email)
        
        if success:
            # Grant permissions
            user_schema_manager.grant_schema_permissions(schema_name, HANA_CONFIG['user'])
            
            return jsonify({
                'success': True,
                'message': message,
                'schema_name': schema_name,
                'uid': uid
            })
        else:
            return jsonify({
                'success': False,
                'error': message
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/verify-token', methods=['POST'])
def verify_token():
    """Verify Firebase token and return user info"""
    try:
        data = request.json
        id_token = data.get('token')
        
        if not id_token:
            return jsonify({
                'success': False,
                'error': 'No token provided'
            }), 400
        
        decoded_token = verify_firebase_token(id_token)
        
        if decoded_token:
            schema_name = user_schema_manager.get_user_schema(decoded_token['uid'])
            
            return jsonify({
                'success': True,
                'user': {
                    'uid': decoded_token['uid'],
                    'email': decoded_token.get('email'),
                    'email_verified': decoded_token.get('email_verified', False),
                    'schema_name': schema_name
                }
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Invalid token'
            }), 401
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        
        # Get feature names from the trained model (excluding anomaly_score)
        feature_names = feature_info.get('feature_names', [])
        
        # Create DataFrame with only the features the model expects
        input_dict = {}
        for feature in feature_names:
            if feature in data:
                input_dict[feature] = data[feature]
            else:
                # If feature is missing, try to use 0 or calculate if it's a derived feature
                input_dict[feature] = 0.0
        
        input_df = pd.DataFrame([input_dict])
        
        # Ensure columns are in the correct order
        input_df = input_df[feature_names]
        
        # Add anomaly score
        anomaly_score = models['isolation_forest'].decision_function(input_df)[0]
        input_df['anomaly_score'] = anomaly_score
        
        # Scale for neural network
        input_scaled = models['scaler'].transform(input_df.drop('anomaly_score', axis=1))
        input_scaled_with_anomaly = np.column_stack([input_scaled, anomaly_score])
        
        # Get predictions from all models
        predictions = {}
        
        # XGBoost
        xgb_pred = models['xgboost'].predict(input_df)[0]
        xgb_proba = models['xgboost'].predict_proba(input_df)[0][1]
        predictions['xgboost'] = {
            'prediction': int(xgb_pred),
            'probability': float(xgb_proba),
            'confidence': float(max(models['xgboost'].predict_proba(input_df)[0]))
        }
        
        # Random Forest
        rf_pred = models['random_forest'].predict(input_df)[0]
        rf_proba = models['random_forest'].predict_proba(input_df)[0][1]
        predictions['random_forest'] = {
            'prediction': int(rf_pred),
            'probability': float(rf_proba),
            'confidence': float(max(models['random_forest'].predict_proba(input_df)[0]))
        }
        
        # Gradient Boosting
        gb_pred = models['gradient_boosting'].predict(input_df)[0]
        gb_proba = models['gradient_boosting'].predict_proba(input_df)[0][1]
        predictions['gradient_boosting'] = {
            'prediction': int(gb_pred),
            'probability': float(gb_proba),
            'confidence': float(max(models['gradient_boosting'].predict_proba(input_df)[0]))
        }
        
        # Neural Network
        nn_pred = models['neural_network'].predict(input_scaled_with_anomaly)[0]
        nn_proba = models['neural_network'].predict_proba(input_scaled_with_anomaly)[0][1]
        predictions['neural_network'] = {
            'prediction': int(nn_pred),
            'probability': float(nn_proba),
            'confidence': float(max(models['neural_network'].predict_proba(input_scaled_with_anomaly)[0]))
        }
        
        # Ensemble
        ensemble_proba = (
            0.3 * xgb_proba +
            0.25 * rf_proba +
            0.2 * gb_proba +
            0.25 * nn_proba
        )
        ensemble_pred = 1 if ensemble_proba > 0.5 else 0
        predictions['ensemble'] = {
            'prediction': int(ensemble_pred),
            'probability': float(ensemble_proba),
            'confidence': float(max(ensemble_proba, 1 - ensemble_proba))
        }
        
        # Risk assessment
        risk_level = 'LOW'
        if ensemble_proba > 0.8:
            risk_level = 'CRITICAL'
        elif ensemble_proba > 0.6:
            risk_level = 'HIGH'
        elif ensemble_proba > 0.4:
            risk_level = 'MEDIUM'
        
        return jsonify({
            'success': True,
            'predictions': predictions,
            'anomaly_score': float(anomaly_score),
            'risk_level': risk_level,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

@app.route('/api/batch-predict', methods=['POST'])
def batch_predict():
    try:
        data = request.json
        transactions = data['transactions']
        
        results = []
        for transaction in transactions:
            # Create DataFrame
            input_df = pd.DataFrame([{
                'transaction_amount': float(transaction['transaction_amount']),
                'amount_paid': float(transaction['amount_paid']),
                'amount_difference': float(transaction['amount_difference']),
                'underpayment_flag': int(transaction['underpayment_flag']),
                'vehicle_speed': float(transaction['vehicle_speed']),
                'speed_anomaly_flag': int(transaction['speed_anomaly_flag'])
            }])
            
            # Add anomaly score
            anomaly_score = models['isolation_forest'].decision_function(input_df)[0]
            input_df['anomaly_score'] = anomaly_score
            
            # Ensemble prediction
            xgb_proba = models['xgboost'].predict_proba(input_df)[0][1]
            rf_proba = models['random_forest'].predict_proba(input_df)[0][1]
            gb_proba = models['gradient_boosting'].predict_proba(input_df)[0][1]
            
            input_scaled = models['scaler'].transform(input_df.drop('anomaly_score', axis=1))
            input_scaled_with_anomaly = np.column_stack([input_scaled, anomaly_score])
            nn_proba = models['neural_network'].predict_proba(input_scaled_with_anomaly)[0][1]
            
            ensemble_proba = (0.3 * xgb_proba + 0.25 * rf_proba + 0.2 * gb_proba + 0.25 * nn_proba)
            ensemble_pred = 1 if ensemble_proba > 0.5 else 0
            
            results.append({
                'transaction_id': transaction.get('id', len(results) + 1),
                'prediction': int(ensemble_pred),
                'probability': float(ensemble_proba),
                'is_fraud': bool(ensemble_pred)
            })
        
        return jsonify({
            'success': True,
            'results': results,
            'total_processed': len(results),
            'fraud_detected': sum(1 for r in results if r['is_fraud'])
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

@app.route('/api/model-stats', methods=['GET'])
@require_auth
def model_stats():
    """Get model statistics including SHAP feature importance for explainable AI"""
    try:
        # Calculate SHAP values for explainable AI
        shap_importance = None
        
        try:
            import shap
            import numpy as np
            
            # Get feature names
            feature_names = feature_info.get('feature_names', [])
            
            if models.get('xgboost') and hasattr(models['xgboost'], 'feature_importances_'):
                # Create SHAP explainer
                explainer = shap.TreeExplainer(models['xgboost'])
                
                # Create sample data (use zeros as baseline)
                sample_data = pd.DataFrame([[0.0] * len(feature_names)], columns=feature_names)
                
                # Calculate SHAP values
                shap_values = explainer.shap_values(sample_data)
                
                # Handle list output (binary classification)
                if isinstance(shap_values, list):
                    shap_values = shap_values[1]  # Get positive class
                
                # Get absolute values for importance
                if len(shap_values.shape) > 1:
                    importance_values = np.abs(shap_values[0])
                else:
                    importance_values = np.abs(shap_values)
                
                # Create feature importance DataFrame
                shap_importance = pd.DataFrame({
                    'Feature': feature_names,
                    'Importance': importance_values,
                    'Type': 'SHAP'
                }).to_dict('records')
        except Exception as e:
            print(f"SHAP calculation error: {e}")
            # Fallback to feature importance CSV
            shap_importance = feature_importance.to_dict('records')
        
        return jsonify({
            'success': True,
            'model_comparison': model_comparison.to_dict('records'),
            'feature_importance': shap_importance or feature_importance.to_dict('records'),
            'explainable_ai': True
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/model-features', methods=['GET'])
@require_auth
def get_model_features():
    """Get the feature names for the current model"""
    try:
        # Get feature names (excluding anomaly_score as it's calculated)
        feature_names = feature_info.get('feature_names', [])
        
        return jsonify({
            'success': True,
            'features': feature_names,
            'target_column': feature_info.get('target_column', 'fraud_label'),
            'table_name': feature_info.get('table_name', 'V_TOLL_FRAUD_FEATURES')
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/upload-dataset', methods=['POST'])
def upload_dataset():
    """Upload and validate dataset, then insert into HANA database"""
    try:
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        if not file.filename.endswith('.csv'):
            return jsonify({
                'success': False,
                'error': 'Only CSV files are allowed'
            }), 400
        
        # Save file temporarily
        filename = f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Validate and upload
        result = validate_and_upload_dataset(
            filepath,
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host']
        )
        
        # Clean up temporary file
        if os.path.exists(filepath):
            os.remove(filepath)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 400
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/validate-dataset', methods=['POST'])
def validate_dataset():
    """Validate dataset without uploading"""
    try:
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        # Read CSV
        df = pd.read_csv(file)
        
        # Validate
        validator = DatasetValidator()
        is_valid, errors, warnings = validator.validate(df)
        
        # Get preview
        preview = df.head(10).to_dict('records')
        
        return jsonify({
            'success': True,
            'is_valid': is_valid,
            'errors': errors,
            'warnings': warnings,
            'row_count': len(df),
            'column_count': len(df.columns),
            'columns': list(df.columns),
            'preview': preview,
            'data_types': {col: str(dtype) for col, dtype in df.dtypes.items()}
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

@app.route('/api/retrain-models', methods=['POST'])
def retrain_models():
    """Trigger model retraining in background"""
    global training_status
    
    if training_status['is_training']:
        return jsonify({
            'success': False,
            'error': 'Training already in progress'
        }), 400
    
    # Start training in background thread
    thread = threading.Thread(target=train_models_background)
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Model retraining started in background',
        'status': training_status
    })

@app.route('/api/training-status', methods=['GET'])
def get_training_status():
    """Get current training status"""
    return jsonify({
        'success': True,
        'status': training_status
    })

@app.route('/api/dataset-stats', methods=['GET'])
def get_dataset_stats():
    """Get statistics about uploaded datasets"""
    try:
        manager = DatasetManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host']
        )
        manager.connect()
        stats = manager.get_dataset_stats()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/download-template', methods=['GET'])
def download_template():
    """Download CSV template for dataset upload"""
    template_data = {
        'transaction_amount': [100, 200, 50],
        'amount_paid': [100, 150, 50],
        'vehicle_speed': [80, 120, 60],
        'fraud_label': [0, 1, 0]
    }
    
    df = pd.DataFrame(template_data)
    template_path = os.path.join(app.config['UPLOAD_FOLDER'], 'template.csv')
    df.to_csv(template_path, index=False)
    
    return send_file(template_path, as_attachment=True, download_name='fraud_dataset_template.csv')

def train_models_background():
    """Background task to retrain all models"""
    global training_status, models, model_comparison, feature_importance
    
    try:
        training_status['is_training'] = True
        training_status['progress'] = 0
        training_status['message'] = 'Loading data from HANA...'
        
        # Import training modules
        from train_advanced_models import (
            create_engine, quote_plus, IsolationForest, XGBClassifier,
            RandomForestClassifier, GradientBoostingClassifier, MLPClassifier,
            train_test_split, StandardScaler, roc_auc_score
        )
        
        # Connect to HANA
        encoded_password = quote_plus(HANA_CONFIG['password'])
        engine = create_engine(
            f"hana+hdbcli://{HANA_CONFIG['user']}:{encoded_password}@{HANA_CONFIG['host']}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )
        
        
        training_status['progress'] = 10
        training_status['message'] = 'Fetching training data...'
        
        # Load data from V_TOLL_FRAUD_FEATURES view
        query = """
        SELECT
            TRANSACTION_AMOUNT,
            AMOUNT_PAID,
            AMOUNT_DIFFERENCE,
            UNDERPAYMENT_FLAG,
            VEHICLE_SPEED,
            SPEED_ANOMALY_FLAG,
            FRAUD_LABEL
        FROM DBADMIN.V_TOLL_FRAUD_FEATURES
        """
        
        print(f"DEBUG: Executing query to fetch training data: {query}")
        df = pd.read_sql(query, engine)
        print(f"DEBUG: Fetched {len(df)} records for training")
        
        training_status['progress'] = 20
        training_status['message'] = f'Preparing {len(df)} records for training...'
        
        # Prepare data
        X = df.drop("fraud_label", axis=1)
        y = df["fraud_label"]
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        print(f"DEBUG: Split data into {len(X_train)} train and {len(X_test)} test samples")
        
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        training_status['progress'] = 30
        training_status['message'] = 'Training Isolation Forest...'
        
        # Train models
        iso_forest = IsolationForest(
            contamination=df['fraud_label'].sum() / len(df),
            random_state=42,
            n_estimators=200
        )
        iso_forest.fit(X_train)
        
        X_train_with_anomaly = X_train.copy()
        X_test_with_anomaly = X_test.copy()
        X_train_with_anomaly['anomaly_score'] = iso_forest.decision_function(X_train)
        X_test_with_anomaly['anomaly_score'] = iso_forest.decision_function(X_test)
        
        training_status['progress'] = 45
        training_status['message'] = 'Training XGBoost...'
        
        xgb_model = XGBClassifier(
            eval_metric='logloss',
            random_state=42,
            n_estimators=200,
            max_depth=6,
            learning_rate=0.1
        )
        xgb_model.fit(X_train_with_anomaly, y_train)
        
        training_status['progress'] = 60
        training_status['message'] = 'Training Random Forest...'
        
        rf_model = RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            random_state=42
        )
        rf_model.fit(X_train_with_anomaly, y_train)
        
        training_status['progress'] = 75
        training_status['message'] = 'Training Gradient Boosting...'
        
        gb_model = GradientBoostingClassifier(
            n_estimators=200,
            learning_rate=0.1,
            max_depth=5,
            random_state=42
        )
        gb_model.fit(X_train_with_anomaly, y_train)
        
        training_status['progress'] = 90
        training_status['message'] = 'Training Neural Network...'
        
        X_train_scaled_with_anomaly = np.column_stack([X_train_scaled, X_train_with_anomaly['anomaly_score']])
        X_test_scaled_with_anomaly = np.column_stack([X_test_scaled, X_test_with_anomaly['anomaly_score']])
        
        nn_model = MLPClassifier(
            hidden_layer_sizes=(128, 64, 32),
            activation='relu',
            solver='adam',
            max_iter=500,
            random_state=42
        )
        nn_model.fit(X_train_scaled_with_anomaly, y_train)
        
        training_status['progress'] = 95
        training_status['message'] = 'Saving models...'
        
        # Save models
        joblib.dump(iso_forest, 'models/isolation_forest.pkl')
        joblib.dump(xgb_model, 'models/xgboost_model.pkl')
        joblib.dump(rf_model, 'models/random_forest.pkl')
        joblib.dump(gb_model, 'models/gradient_boosting.pkl')
        joblib.dump(nn_model, 'models/neural_network.pkl')
        joblib.dump(scaler, 'models/scaler.pkl')
        
        # Reload models in memory
        models['isolation_forest'] = iso_forest
        models['xgboost'] = xgb_model
        models['random_forest'] = rf_model
        models['gradient_boosting'] = gb_model
        models['neural_network'] = nn_model
        models['scaler'] = scaler
        
        # Reload feature_info in memory
        global feature_info
        with open('models/feature_info.json', 'r') as f:
            feature_info = json.load(f)
        
        training_status['progress'] = 100
        training_status['message'] = 'Training completed successfully!'
        training_status['last_trained'] = datetime.now().isoformat()
        
    except Exception as e:
        training_status['message'] = f'Training failed: {str(e)}'
    
    finally:
        training_status['is_training'] = False

def train_models_from_table_background(table_name, target_column, schema_name='DBADMIN'):
    """Background task to train models from a custom table"""
    global training_status, models, model_comparison, feature_importance
    
    try:
        training_status['is_training'] = True
        training_status['progress'] = 0
        training_status['message'] = f'Loading data from table {table_name}...'
        
        # Import training modules
        from sqlalchemy import create_engine, text
        from urllib.parse import quote_plus
        from sklearn.ensemble import IsolationForest, RandomForestClassifier, GradientBoostingClassifier
        from sklearn.neural_network import MLPClassifier
        from xgboost import XGBClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.preprocessing import StandardScaler
        
        # Connect to HANA
        encoded_password = quote_plus(HANA_CONFIG['password'])
        engine = create_engine(
            f"hana+hdbcli://{HANA_CONFIG['user']}:{encoded_password}@{HANA_CONFIG['host']}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )
        
        training_status['progress'] = 10
        training_status['message'] = 'Fetching data from HANA table...'
        
        # Load data from custom table (using user schema)
        query = text(f'SELECT * FROM "{schema_name}"."{table_name}"')
        df = pd.read_sql(query, engine)
        print(f"DEBUG: Fetched {len(df)} records from {table_name}")
        
        # Normalize column names to lowercase for easier handling
        df.columns = df.columns.str.lower()
        target_column = target_column.lower()
        
        # Check if target column exists
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found in table")
        
        # Remove metadata columns if they exist
        columns_to_drop = ['upload_timestamp', 'data_source', 'row_id']
        df = df.drop(columns=[col for col in columns_to_drop if col in df.columns], errors='ignore')
        
        training_status['progress'] = 20
        training_status['message'] = f'Preparing {len(df)} records for training...'
        
        # Prepare data - drop target column and any non-numeric columns
        # Keep only numeric columns for training
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        
        if target_column not in numeric_cols:
            # If target is not numeric, try to convert it
            df[target_column] = pd.to_numeric(df[target_column], errors='coerce')
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        
        if target_column not in numeric_cols:
            raise ValueError(f"Target column '{target_column}' must be numeric or convertible to numeric")
        
        # Remove target from features
        feature_cols = [col for col in numeric_cols if col != target_column]
        
        if len(feature_cols) == 0:
            raise ValueError("No numeric feature columns found for training")
        
        X = df[feature_cols]
        y = df[target_column].copy()
        
        # Handle missing values
        X = X.fillna(X.mean())
        y = y.fillna(y.mode()[0] if len(y.mode()) > 0 else 0)
        
        # Convert target to binary (0/1) for classification
        # Check if target is already binary
        unique_values = sorted(y.unique())
        
        if len(unique_values) == 2:
            # Already binary, but ensure it's 0 and 1
            if set(unique_values) != {0, 1}:
                # Map to 0 and 1
                y = y.map({unique_values[0]: 0, unique_values[1]: 1})
                training_status['message'] = f'Converted target from {unique_values} to binary (0/1)'
        elif len(unique_values) > 2:
            # Multiple values - use median threshold
            median = y.median()
            y = (y > median).astype(int)
            training_status['message'] = f'Converted target to binary using median threshold: {median:.2f}'
        else:
            # Only one unique value - add some variation
            raise ValueError(f"Target column '{target_column}' has only one unique value. Need at least 2 different values for classification.")
        
        # Ensure target is integer type with values 0 and 1 only
        y = y.astype(int)
        y = y.clip(0, 1)  # Ensure values are between 0 and 1
        
        # Verify target is binary
        if not set(y.unique()).issubset({0, 1}):
            raise ValueError(f"Target column '{target_column}' could not be converted to binary (0/1) format")
        
        print(f"DEBUG: Target column '{target_column}' converted to binary. Unique values: {sorted(y.unique())}")
        print(f"DEBUG: Target distribution - Class 0: {(y == 0).sum()}, Class 1: {(y == 1).sum()}")
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        print(f"DEBUG: Split data into {len(X_train)} train and {len(X_test)} test samples")
        
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        training_status['progress'] = 30
        training_status['message'] = 'Training Isolation Forest...'
        
        # Calculate contamination for isolation forest
        contamination = y.sum() / len(y) if y.sum() > 0 else 0.1
        contamination = min(max(contamination, 0.01), 0.5)  # Clamp between 1% and 50%
        
        iso_forest = IsolationForest(
            contamination=contamination,
            random_state=42,
            n_estimators=200
        )
        iso_forest.fit(X_train)
        
        X_train_with_anomaly = X_train.copy()
        X_test_with_anomaly = X_test.copy()
        X_train_with_anomaly['anomaly_score'] = iso_forest.decision_function(X_train)
        X_test_with_anomaly['anomaly_score'] = iso_forest.decision_function(X_test)
        
        # Ensure y_train is binary (0/1) for all models
        y_train_binary = y_train.astype(int).clip(0, 1)
        
        # Check target distribution
        class_distribution = y_train_binary.value_counts().to_dict()
        print(f"DEBUG: Training models - Class distribution: {class_distribution}")
        
        training_status['progress'] = 45
        training_status['message'] = 'Training XGBoost...'
        
        # Calculate base_score for XGBoost (should be between 0 and 1)
        positive_class_ratio = y_train_binary.mean()
        base_score = max(0.01, min(0.99, positive_class_ratio))  # Clamp between 0.01 and 0.99
        
        xgb_model = XGBClassifier(
            eval_metric='logloss',
            random_state=42,
            n_estimators=200,
            max_depth=6,
            learning_rate=0.1,
            base_score=base_score,  # Set base_score explicitly
            use_label_encoder=False
        )
        
        try:
            xgb_model.fit(X_train_with_anomaly, y_train_binary)
        except Exception as e:
            # If still fails, try with different parameters
            print(f"DEBUG: XGBoost fit failed with error: {e}")
            print(f"DEBUG: Retrying with adjusted parameters...")
            xgb_model = XGBClassifier(
                eval_metric='logloss',
                random_state=42,
                n_estimators=100,
                max_depth=4,
                learning_rate=0.05,
                base_score=0.5,  # Default base_score
                use_label_encoder=False
            )
            xgb_model.fit(X_train_with_anomaly, y_train_binary)
        
        training_status['progress'] = 60
        training_status['message'] = 'Training Random Forest...'
        
        rf_model = RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            random_state=42
        )
        rf_model.fit(X_train_with_anomaly, y_train_binary)
        
        training_status['progress'] = 75
        training_status['message'] = 'Training Gradient Boosting...'
        
        gb_model = GradientBoostingClassifier(
            n_estimators=200,
            learning_rate=0.1,
            max_depth=5,
            random_state=42
        )
        gb_model.fit(X_train_with_anomaly, y_train_binary)
        
        training_status['progress'] = 90
        training_status['message'] = 'Training Neural Network...'
        
        X_train_scaled_with_anomaly = np.column_stack([X_train_scaled, X_train_with_anomaly['anomaly_score']])
        X_test_scaled_with_anomaly = np.column_stack([X_test_scaled, X_test_with_anomaly['anomaly_score']])
        
        nn_model = MLPClassifier(
            hidden_layer_sizes=(128, 64, 32),
            activation='relu',
            solver='adam',
            max_iter=500,
            random_state=42
        )
        nn_model.fit(X_train_scaled_with_anomaly, y_train_binary)
        
        training_status['progress'] = 95
        training_status['message'] = 'Saving models...'
        
        # Save models
        joblib.dump(iso_forest, 'models/isolation_forest.pkl')
        joblib.dump(xgb_model, 'models/xgboost_model.pkl')
        joblib.dump(rf_model, 'models/random_forest.pkl')
        joblib.dump(gb_model, 'models/gradient_boosting.pkl')
        joblib.dump(nn_model, 'models/neural_network.pkl')
        joblib.dump(scaler, 'models/scaler.pkl')
        
        # Save feature info
        global feature_info
        feature_info = {
            'feature_names': list(X_train.columns),
            'feature_names_with_anomaly': list(X_train_with_anomaly.columns),
            'target_column': target_column,
            'table_name': table_name
        }
        with open('models/feature_info.json', 'w') as f:
            json.dump(feature_info, f)
        
        # Reload models in memory
        models['isolation_forest'] = iso_forest
        models['xgboost'] = xgb_model
        models['random_forest'] = rf_model
        models['gradient_boosting'] = gb_model
        models['neural_network'] = nn_model
        models['scaler'] = scaler
        
        # Reload feature_info in memory
        with open('models/feature_info.json', 'r') as f:
            feature_info = json.load(f)
        
        training_status['progress'] = 100
        training_status['message'] = f'Training completed successfully from {table_name}!'
        training_status['last_trained'] = datetime.now().isoformat()
        
    except Exception as e:
        import traceback
        error_msg = str(e)
        traceback.print_exc()
        
        # Provide user-friendly error messages
        if 'base_score' in error_msg.lower() or 'logistic loss' in error_msg.lower():
            training_status['message'] = f'Training failed: Target column must be binary (0/1). Please select a column with only 2 unique values.'
        elif 'only one unique value' in error_msg.lower():
            training_status['message'] = f'Training failed: Target column has only one value. Please select a different column.'
        elif 'could not be converted to binary' in error_msg.lower():
            training_status['message'] = f'Training failed: Could not convert target column to binary format. Please select a numeric column.'
        else:
            training_status['message'] = f'Training failed: {error_msg[:200]}'  # Limit error message length
    
    finally:
        training_status['is_training'] = False

@app.route('/api/analyze-custom-dataset', methods=['POST'])
@require_auth
def analyze_custom_dataset():
    """Analyze any CSV file and return schema information"""
    try:
        # Check content length first
        content_length = request.content_length
        if content_length and content_length > app.config['MAX_CONTENT_LENGTH']:
            return jsonify({
                'success': False,
                'error': f'File too large. Maximum size is {app.config["MAX_CONTENT_LENGTH"] // (1024*1024)}MB. Your file is {content_length // (1024*1024)}MB.'
            }), 413
        
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        if not file.filename:
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        if not file.filename.endswith('.csv'):
            return jsonify({
                'success': False,
                'error': 'Only CSV files are allowed'
            }), 400
        
        # Read CSV with chunking for large files
        try:
            df = pd.read_csv(file, low_memory=False)
        except pd.errors.EmptyDataError:
            return jsonify({
                'success': False,
                'error': 'The CSV file is empty'
            }), 400
        except Exception as read_error:
            return jsonify({
                'success': False,
                'error': f'Failed to read CSV file: {str(read_error)}'
            }), 400
        
        # Analyze schema (using user schema)
        user_schema = request.user_schema
        manager = DynamicSchemaManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        
        schema_info = manager.analyze_dataset(df)
        
        # Suggest table name based on filename
        suggested_table_name = manager.sanitize_table_name(
            'CUSTOM_' + file.filename.replace('.csv', '')
        )
        
        return jsonify({
            'success': True,
            'schema_info': schema_info,
            'suggested_table_name': suggested_table_name
        })
        
    except Exception as e:
        error_msg = str(e)
        
        # Check for specific error types
        if 'ClientDisconnected' in error_msg or 'Bad Request' in error_msg:
            return jsonify({
                'success': False,
                'error': 'File upload was interrupted. The file might be too large or the upload timed out. Try with a smaller file (< 50MB) or split your data into multiple files.'
            }), 400
        
        print(f"Error in analyze_custom_dataset: {error_msg}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': error_msg
        }), 400

@app.route('/api/create-custom-table', methods=['POST'])
@require_auth
def create_custom_table():
    """Create custom table and upload data"""
    try:
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        table_name = request.form.get('table_name', 'CUSTOM_TABLE')
        
        # Get user schema
        user_schema = request.user_schema
        
        # Save file temporarily
        filename = f"custom_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        print(f"DEBUG: Application received file '{file.filename}' saved to '{filepath}'")
        print(f"DEBUG: Initiating custom table creation for table '{table_name}' in schema '{user_schema}'")
        
        # Create table and upload data (using user schema)
        result = create_custom_table_workflow(
            filepath,
            table_name,
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        
        # Clean up temporary file
        if os.path.exists(filepath):
            os.remove(filepath)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 400
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/list-custom-tables', methods=['GET'])
@require_auth
def list_custom_tables():
    """List all custom uploaded tables"""
    try:
        user_schema = request.user_schema
        manager = DynamicSchemaManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        manager.connect()
        
        tables = manager.list_custom_tables()
        
        return jsonify({
            'success': True,
            'tables': tables
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/get-table-info/<table_name>', methods=['GET'])
@require_auth
def get_table_info(table_name):
    """Get information about a specific table"""
    try:
        user_schema = request.user_schema
        manager = DynamicSchemaManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        manager.connect()
        
        info = manager.get_table_info(table_name)
        
        return jsonify({
            'success': True,
            'table_info': info
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/get-table-columns/<table_name>', methods=['GET'])
@require_auth
def get_table_columns(table_name):
    """Get list of columns for a table"""
    try:
        user_schema = request.user_schema
        manager = DynamicSchemaManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        manager.connect()
        
        columns = manager.get_table_columns(table_name)
        
        return jsonify({
            'success': True,
            'columns': columns
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/delete-table/<table_name>', methods=['DELETE'])
@require_auth
def delete_table(table_name):
    """Delete a table from user's schema"""
    try:
        user_schema = request.user_schema
        manager = DynamicSchemaManager(
            HANA_CONFIG['user'],
            HANA_CONFIG['password'],
            HANA_CONFIG['host'],
            schema_name=user_schema
        )
        manager.connect()
        
        success, message, deleted_table = manager.delete_table(table_name)
        
        if success:
            return jsonify({
                'success': True,
                'message': message,
                'table_name': deleted_table
            })
        else:
            return jsonify({
                'success': False,
                'error': message
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/train-from-table', methods=['POST'])
@require_auth
def train_from_table():
    """Train models from a custom table"""
    global training_status
    
    if training_status['is_training']:
        return jsonify({
            'success': False,
            'error': 'Training already in progress'
        }), 400
    
    data = request.json
    table_name = data.get('table_name')
    target_column = data.get('target_column')
    
    if not table_name or not target_column:
        return jsonify({
            'success': False,
            'error': 'Table name and target column are required'
        }), 400
    
    # Get user schema
    user_schema = request.user_schema
    
    # Start training in background thread
    thread = threading.Thread(target=train_models_from_table_background, args=(table_name, target_column, user_schema))
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Model training started in background',
        'status': training_status
    })

if __name__ == '__main__':
    print("🚀 Starting SAP HANA Cloud AI Platform...")
    print("📍 Server running on: http://localhost:8080")
    print("🔐 Login page: http://localhost:8080/login")
    app.run(host='127.0.0.1', port=8080, debug=True, use_reloader=False)
