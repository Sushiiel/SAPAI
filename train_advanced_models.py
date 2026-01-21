import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from sklearn.ensemble import IsolationForest, RandomForestClassifier, GradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, roc_curve
from sklearn.preprocessing import StandardScaler
import joblib
import json
import matplotlib.pyplot as plt
import seaborn as sns

# =========================
# HANA CONNECTION
# =========================
HANA_USER = "DBADMIN"
HANA_PASSWORD = "595162sushiielA@"
HANA_HOST = "8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com"

encoded_password = quote_plus(HANA_PASSWORD)

print("🔗 Connecting to SAP HANA Cloud...")
engine = create_engine(
    f"hana+hdbcli://{HANA_USER}:{encoded_password}@{HANA_HOST}:443"
    "?encrypt=true&sslValidateCertificate=false"
)

# =========================
# LOAD DATA FROM HANA
# =========================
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
print(f"📈 Fraud rate: {df['fraud_label'].sum() / len(df) * 100:.2f}%")

# =========================
# DATA PREPROCESSING
# =========================
X = df.drop("fraud_label", axis=1)
y = df["fraud_label"]

# Split data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Scale features for Neural Network
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

print(f"\n📦 Training set: {X_train.shape[0]} samples")
print(f"📦 Test set: {X_test.shape[0]} samples")

# =========================
# MODEL TRAINING
# =========================
models = {}
results = {}

print("\n" + "="*70)
print("🤖 TRAINING MULTIPLE ML MODELS")
print("="*70)

# 1. Isolation Forest (Anomaly Detection)
print("\n1️⃣ Training Isolation Forest...")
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
models['isolation_forest'] = iso_forest
print("   ✅ Isolation Forest trained")

# 2. XGBoost Classifier
print("\n2️⃣ Training XGBoost Classifier...")
xgb_model = XGBClassifier(
    eval_metric='logloss',
    random_state=42,
    n_estimators=200,
    max_depth=6,
    learning_rate=0.1,
    subsample=0.8,
    colsample_bytree=0.8
)
xgb_model.fit(X_train_with_anomaly, y_train)
y_pred_xgb = xgb_model.predict(X_test_with_anomaly)
y_proba_xgb = xgb_model.predict_proba(X_test_with_anomaly)[:, 1]
models['xgboost'] = xgb_model

results['xgboost'] = {
    'accuracy': (y_pred_xgb == y_test).sum() / len(y_test),
    'roc_auc': roc_auc_score(y_test, y_proba_xgb),
    'predictions': y_pred_xgb,
    'probabilities': y_proba_xgb
}
print(f"   ✅ XGBoost - Accuracy: {results['xgboost']['accuracy']:.4f}, ROC-AUC: {results['xgboost']['roc_auc']:.4f}")

# 3. Random Forest Classifier
print("\n3️⃣ Training Random Forest Classifier...")
rf_model = RandomForestClassifier(
    n_estimators=200,
    max_depth=10,
    random_state=42,
    min_samples_split=5,
    min_samples_leaf=2
)
rf_model.fit(X_train_with_anomaly, y_train)
y_pred_rf = rf_model.predict(X_test_with_anomaly)
y_proba_rf = rf_model.predict_proba(X_test_with_anomaly)[:, 1]
models['random_forest'] = rf_model

results['random_forest'] = {
    'accuracy': (y_pred_rf == y_test).sum() / len(y_test),
    'roc_auc': roc_auc_score(y_test, y_proba_rf),
    'predictions': y_pred_rf,
    'probabilities': y_proba_rf
}
print(f"   ✅ Random Forest - Accuracy: {results['random_forest']['accuracy']:.4f}, ROC-AUC: {results['random_forest']['roc_auc']:.4f}")

# 4. Gradient Boosting Classifier
print("\n4️⃣ Training Gradient Boosting Classifier...")
gb_model = GradientBoostingClassifier(
    n_estimators=200,
    learning_rate=0.1,
    max_depth=5,
    random_state=42
)
gb_model.fit(X_train_with_anomaly, y_train)
y_pred_gb = gb_model.predict(X_test_with_anomaly)
y_proba_gb = gb_model.predict_proba(X_test_with_anomaly)[:, 1]
models['gradient_boosting'] = gb_model

results['gradient_boosting'] = {
    'accuracy': (y_pred_gb == y_test).sum() / len(y_test),
    'roc_auc': roc_auc_score(y_test, y_proba_gb),
    'predictions': y_pred_gb,
    'probabilities': y_proba_gb
}
print(f"   ✅ Gradient Boosting - Accuracy: {results['gradient_boosting']['accuracy']:.4f}, ROC-AUC: {results['gradient_boosting']['roc_auc']:.4f}")

# 5. Neural Network (MLP)
print("\n5️⃣ Training Neural Network (MLP)...")
X_train_scaled_with_anomaly = np.column_stack([X_train_scaled, X_train_with_anomaly['anomaly_score']])
X_test_scaled_with_anomaly = np.column_stack([X_test_scaled, X_test_with_anomaly['anomaly_score']])

nn_model = MLPClassifier(
    hidden_layer_sizes=(128, 64, 32),
    activation='relu',
    solver='adam',
    max_iter=500,
    random_state=42,
    early_stopping=True,
    validation_fraction=0.1
)
nn_model.fit(X_train_scaled_with_anomaly, y_train)
y_pred_nn = nn_model.predict(X_test_scaled_with_anomaly)
y_proba_nn = nn_model.predict_proba(X_test_scaled_with_anomaly)[:, 1]
models['neural_network'] = nn_model

results['neural_network'] = {
    'accuracy': (y_pred_nn == y_test).sum() / len(y_test),
    'roc_auc': roc_auc_score(y_test, y_proba_nn),
    'predictions': y_pred_nn,
    'probabilities': y_proba_nn
}
print(f"   ✅ Neural Network - Accuracy: {results['neural_network']['accuracy']:.4f}, ROC-AUC: {results['neural_network']['roc_auc']:.4f}")

# =========================
# ENSEMBLE MODEL (Voting)
# =========================
print("\n6️⃣ Creating Ensemble Model (Weighted Voting)...")
ensemble_proba = (
    0.3 * y_proba_xgb +
    0.25 * y_proba_rf +
    0.2 * y_proba_gb +
    0.25 * y_proba_nn
)
ensemble_pred = (ensemble_proba > 0.5).astype(int)

results['ensemble'] = {
    'accuracy': (ensemble_pred == y_test).sum() / len(y_test),
    'roc_auc': roc_auc_score(y_test, ensemble_proba),
    'predictions': ensemble_pred,
    'probabilities': ensemble_proba
}
print(f"   ✅ Ensemble - Accuracy: {results['ensemble']['accuracy']:.4f}, ROC-AUC: {results['ensemble']['roc_auc']:.4f}")

# =========================
# SAVE MODELS
# =========================
print("\n" + "="*70)
print("💾 SAVING MODELS")
print("="*70)

joblib.dump(models['isolation_forest'], 'models/isolation_forest.pkl')
joblib.dump(models['xgboost'], 'models/xgboost_model.pkl')
joblib.dump(models['random_forest'], 'models/random_forest.pkl')
joblib.dump(models['gradient_boosting'], 'models/gradient_boosting.pkl')
joblib.dump(models['neural_network'], 'models/neural_network.pkl')
joblib.dump(scaler, 'models/scaler.pkl')

# Save feature names
feature_info = {
    'feature_names': list(X_train.columns),
    'feature_names_with_anomaly': list(X_train_with_anomaly.columns)
}
with open('models/feature_info.json', 'w') as f:
    json.dump(feature_info, f)

print("✅ All models saved successfully!")

# =========================
# MODEL COMPARISON
# =========================
print("\n" + "="*70)
print("📊 MODEL COMPARISON")
print("="*70)

comparison_df = pd.DataFrame({
    'Model': ['XGBoost', 'Random Forest', 'Gradient Boosting', 'Neural Network', 'Ensemble'],
    'Accuracy': [
        results['xgboost']['accuracy'],
        results['random_forest']['accuracy'],
        results['gradient_boosting']['accuracy'],
        results['neural_network']['accuracy'],
        results['ensemble']['accuracy']
    ],
    'ROC-AUC': [
        results['xgboost']['roc_auc'],
        results['random_forest']['roc_auc'],
        results['gradient_boosting']['roc_auc'],
        results['neural_network']['roc_auc'],
        results['ensemble']['roc_auc']
    ]
})

print(comparison_df.to_string(index=False))

# Save comparison
comparison_df.to_csv('models/model_comparison.csv', index=False)

# =========================
# FEATURE IMPORTANCE
# =========================
print("\n" + "="*70)
print("🎯 FEATURE IMPORTANCE (XGBoost)")
print("="*70)

feature_importance = pd.DataFrame({
    'Feature': X_train_with_anomaly.columns,
    'Importance': models['xgboost'].feature_importances_
}).sort_values('Importance', ascending=False)

print(feature_importance.to_string(index=False))
feature_importance.to_csv('models/feature_importance.csv', index=False)

print("\n✅ Training complete! All models and metrics saved.")
