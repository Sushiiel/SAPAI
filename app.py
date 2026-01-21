from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import joblib
import pandas as pd
import numpy as np
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Load models
print("Loading models...")
models = {
    'isolation_forest': joblib.load('models/isolation_forest.pkl'),
    'xgboost': joblib.load('models/xgboost_model.pkl'),
    'random_forest': joblib.load('models/random_forest.pkl'),
    'gradient_boosting': joblib.load('models/gradient_boosting.pkl'),
    'neural_network': joblib.load('models/neural_network.pkl'),
    'scaler': joblib.load('models/scaler.pkl')
}

# Load feature info
with open('models/feature_info.json', 'r') as f:
    feature_info = json.load(f)

# Load model comparison
model_comparison = pd.read_csv('models/model_comparison.csv')
feature_importance = pd.read_csv('models/feature_importance.csv')

print("✅ All models loaded successfully!")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        
        # Create DataFrame
        input_df = pd.DataFrame([{
            'transaction_amount': float(data['transaction_amount']),
            'amount_paid': float(data['amount_paid']),
            'amount_difference': float(data['amount_difference']),
            'underpayment_flag': int(data['underpayment_flag']),
            'vehicle_speed': float(data['vehicle_speed']),
            'speed_anomaly_flag': int(data['speed_anomaly_flag'])
        }])
        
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
def model_stats():
    return jsonify({
        'success': True,
        'model_comparison': model_comparison.to_dict('records'),
        'feature_importance': feature_importance.to_dict('records')
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=7860, debug=False)
