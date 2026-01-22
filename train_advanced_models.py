import os
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from sklearn.ensemble import IsolationForest, RandomForestClassifier, GradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.preprocessing import StandardScaler
import joblib
import json

# Ensure models directory exists
os.makedirs('models', exist_ok=True)

def load_data():
    """Load data from HANA database or generate sample data if connection fails"""
    # HANA Connection
    HANA_USER = "DBADMIN"
    HANA_PASSWORD = "595162sushiielA@"
    HANA_HOST = "8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com"

    try:
        encoded_password = quote_plus(HANA_PASSWORD)
        print("🔗 Connecting to SAP HANA Cloud...")
        engine = create_engine(
            f"hana+hdbcli://{HANA_USER}:{encoded_password}@{HANA_HOST}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )

        # Load data from HANA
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

        print("📊 Loading data from HANA...")
        df = pd.read_sql(query, engine)
        print(f"✅ Data loaded: {df.shape[0]} rows, {df.shape[1]} columns")
        print(f"📈 Fraud rate: {df['FRAUD_LABEL'].sum() / len(df) * 100:.2f}%")
        
        return df
        
    except Exception as e:
        print(f"❌ Error loading data from HANA: {e}")
        # Return sample data if HANA connection fails
        print("⚠️ Using sample data instead")
        return generate_sample_data()

def generate_sample_data(n_samples=1000):
    """Generate sample data for testing when HANA is not available"""
    print("🔄 Generating sample data...")
    np.random.seed(42)
    
    # Generate normal transactions (95% of data)
    n_normal = int(n_samples * 0.95)
    normal_data = {
        'TRANSACTION_AMOUNT': np.random.normal(100, 20, n_normal),
        'AMOUNT_PAID': np.random.normal(100, 20, n_normal),
        'VEHICLE_SPEED': np.random.normal(60, 10, n_normal),
        'FRAUD_LABEL': 0
    }
    
    # Generate fraudulent transactions (5% of data)
    n_fraud = n_samples - n_normal
    fraud_data = {
        'TRANSACTION_AMOUNT': np.random.normal(150, 30, n_fraud),  # Higher amounts for fraud
        'AMOUNT_PAID': np.random.normal(50, 15, n_fraud),  # Lower payments for fraud
        'VEHICLE_SPEED': np.random.normal(90, 20, n_fraud),  # Higher speed for fraud
        'FRAUD_LABEL': 1
    }
    
    # Combine and add derived features
    df = pd.concat([
        pd.DataFrame(normal_data),
        pd.DataFrame(fraud_data)
    ], ignore_index=True)
    
    # Add derived features
    df['AMOUNT_DIFFERENCE'] = df['TRANSACTION_AMOUNT'] - df['AMOUNT_PAID']
    df['UNDERPAYMENT_FLAG'] = (df['AMOUNT_DIFFERENCE'] > 0).astype(int)
    df['SPEED_ANOMALY_FLAG'] = (df['VEHICLE_SPEED'] > 80).astype(int)
    
    print(f"✅ Generated {len(df)} samples with {df['FRAUD_LABEL'].sum()} fraud cases "
          f"({df['FRAUD_LABEL'].mean()*100:.2f}% fraud rate)")
    
    return df

def train_and_save_models():
    """Train and save all models"""
    # Load data
    print("\n🚀 Starting model training...")
    df = load_data()
    
    # Prepare features and target
    feature_columns = [
        'TRANSACTION_AMOUNT', 'AMOUNT_PAID', 'AMOUNT_DIFFERENCE',
        'UNDERPAYMENT_FLAG', 'VEHICLE_SPEED', 'SPEED_ANOMALY_FLAG'
    ]
    
    X = df[feature_columns]
    y = df['FRAUD_LABEL']
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Scale features
    print("🔧 Scaling features...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Save the scaler
    joblib.dump(scaler, 'models/scaler.pkl')
    print("✅ Scaler saved")
    
    # Save feature info
    feature_info = {
        'feature_names': feature_columns,
        'feature_names_with_anomaly': feature_columns + ['anomaly_score']
    }
    with open('models/feature_info.json', 'w') as f:
        json.dump(feature_info, f)
    
    # Initialize models
    models = {
        'xgboost': XGBClassifier(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.1,
            random_state=42,
            scale_pos_weight=10,  # Handle class imbalance
            eval_metric='logloss',
            use_label_encoder=False
        ),
        'random_forest': RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            class_weight='balanced',
            min_samples_split=5,
            min_samples_leaf=2
        ),
        'gradient_boosting': GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=5,
            random_state=42
        ),
        'neural_network': MLPClassifier(
            hidden_layer_sizes=(100, 50),
            max_iter=1000,
            random_state=42,
            early_stopping=True,
            validation_fraction=0.1,
            activation='relu',
            solver='adam'
        ),
        'isolation_forest': IsolationForest(
            n_estimators=100,
            contamination=0.1,
            random_state=42
        )
    }
    
    # Train and save each model
    results = {}
    for name, model in models.items():
        print(f"\n🏋️ Training {name}...")
        
        if name == 'isolation_forest':
            # Isolation Forest is trained differently (unsupervised)
            model.fit(X_train_scaled)
            
            # For evaluation, we'll use decision function (anomaly scores)
            y_scores = -model.score_samples(X_test_scaled)  # Lower score = more anomalous
            
            # Convert to binary predictions (1 for anomalies, 0 for normal)
            threshold = np.percentile(y_scores, 95)  # Top 5% are anomalies
            y_pred = (y_scores > threshold).astype(int)
            
            # Store results
            results[name] = {
                'model': model,
                'threshold': threshold,
                'scores': y_scores,
                'predictions': y_pred
            }
            
            # For supervised metrics, we'll use the true labels if available
            if y_test is not None:
                results[name]['roc_auc'] = roc_auc_score(y_test, y_scores)
                
            print(f"✅ {name} trained - Threshold: {threshold:.4f}")
            
        else:
            # Supervised models
            model.fit(X_train_scaled, y_train)
            
            # Make predictions
            y_pred = model.predict(X_test_scaled)
            y_proba = model.predict_proba(X_test_scaled)[:, 1]
            
            # Store results
            results[name] = {
                'model': model,
                'accuracy': (y_pred == y_test).mean(),
                'roc_auc': roc_auc_score(y_test, y_proba),
                'classification_report': classification_report(y_test, y_pred, output_dict=True),
                'predictions': y_pred,
                'probabilities': y_proba
            }
            
            print(f"✅ {name} trained - "
                  f"Accuracy: {results[name]['accuracy']:.4f}, "
                  f"AUC: {results[name]['roc_auc']:.4f}")
        
        # Save the model
        model_path = f'models/{name}.pkl' if name != 'isolation_forest' else 'models/isolation_forest.pkl'
        joblib.dump(model, model_path)
        print(f"💾 Saved {name} model to {model_path}")
    
    print("\n🎉 All models trained and saved successfully!")
    return results

if __name__ == "__main__":
    train_and_save_models()
