import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import joblib

# =========================
# GENERATE SAMPLE DATA
# =========================
print("Generating sample toll transaction data...")

np.random.seed(42)
n_samples = 1000

# Generate normal transactions
normal_transactions = pd.DataFrame({
    'TRANSACTION_AMOUNT': np.random.normal(50, 15, n_samples),
    'AMOUNT_PAID': np.random.normal(50, 15, n_samples),
    'VEHICLE_SPEED': np.random.normal(80, 20, n_samples),
})

# Add calculated fields
normal_transactions['AMOUNT_DIFFERENCE'] = (
    normal_transactions['TRANSACTION_AMOUNT'] - normal_transactions['AMOUNT_PAID']
)
normal_transactions['UNDERPAYMENT_FLAG'] = (
    normal_transactions['AMOUNT_DIFFERENCE'] > 5
).astype(int)
normal_transactions['SPEED_ANOMALY_FLAG'] = (
    (normal_transactions['VEHICLE_SPEED'] > 120) | 
    (normal_transactions['VEHICLE_SPEED'] < 40)
).astype(int)
normal_transactions['FRAUD_LABEL'] = 0

# Generate fraudulent transactions (10% of data)
n_fraud = 100
fraud_transactions = pd.DataFrame({
    'TRANSACTION_AMOUNT': np.random.normal(60, 20, n_fraud),
    'AMOUNT_PAID': np.random.normal(30, 15, n_fraud),  # Underpayment
    'VEHICLE_SPEED': np.random.choice([150, 160, 20, 15], n_fraud),  # Speed anomalies
})

fraud_transactions['AMOUNT_DIFFERENCE'] = (
    fraud_transactions['TRANSACTION_AMOUNT'] - fraud_transactions['AMOUNT_PAID']
)
fraud_transactions['UNDERPAYMENT_FLAG'] = 1
fraud_transactions['SPEED_ANOMALY_FLAG'] = 1
fraud_transactions['FRAUD_LABEL'] = 1

# Combine datasets
df = pd.concat([normal_transactions, fraud_transactions], ignore_index=True)
df = df.sample(frac=1, random_state=42).reset_index(drop=True)  # Shuffle

print(f"Data generated: {df.shape}")
print(f"Fraud cases: {df['FRAUD_LABEL'].sum()} ({df['FRAUD_LABEL'].sum()/len(df)*100:.1f}%)")
print("\nSample data:")
print(df.head(10))

# =========================
# SPLIT FEATURES / TARGET
# =========================
X = df.drop("FRAUD_LABEL", axis=1)
y = df["FRAUD_LABEL"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print(f"\nTraining set: {X_train.shape}")
print(f"Test set: {X_test.shape}")

# =========================
# ISOLATION FOREST
# =========================
print("\n" + "="*50)
print("Training Isolation Forest (Anomaly Detection)...")
print("="*50)

iso = IsolationForest(
    contamination=0.1,  # Expect 10% anomalies
    random_state=42,
    n_estimators=100
)
iso.fit(X_train)

# Add anomaly score (-1 for anomaly, 1 for normal)
X_train_copy = X_train.copy()
X_test_copy = X_test.copy()

X_train_copy["anomaly"] = iso.predict(X_train)
X_test_copy["anomaly"] = iso.predict(X_test)

print(f"Anomalies detected in training: {(X_train_copy['anomaly'] == -1).sum()}")
print(f"Anomalies detected in test: {(X_test_copy['anomaly'] == -1).sum()}")

# =========================
# XGBOOST CLASSIFIER
# =========================
print("\n" + "="*50)
print("Training XGBoost Classifier...")
print("="*50)

xgb = XGBClassifier(
    eval_metric="logloss",
    random_state=42,
    n_estimators=100,
    max_depth=5,
    learning_rate=0.1
)
xgb.fit(X_train_copy, y_train)

# =========================
# EVALUATION
# =========================
y_pred = xgb.predict(X_test_copy)

print("\n" + "="*50)
print("MODEL EVALUATION")
print("="*50)
print("\nClassification Report:")
print(classification_report(y_test, y_pred, target_names=['Normal', 'Fraud']))

print("\nConfusion Matrix:")
cm = confusion_matrix(y_test, y_pred)
print(cm)
print(f"\nTrue Negatives: {cm[0][0]}")
print(f"False Positives: {cm[0][1]}")
print(f"False Negatives: {cm[1][0]}")
print(f"True Positives: {cm[1][1]}")

# Calculate accuracy
accuracy = (cm[0][0] + cm[1][1]) / cm.sum()
print(f"\nOverall Accuracy: {accuracy*100:.2f}%")

# =========================
# FEATURE IMPORTANCE
# =========================
print("\n" + "="*50)
print("FEATURE IMPORTANCE")
print("="*50)

feature_importance = pd.DataFrame({
    'feature': X_train_copy.columns,
    'importance': xgb.feature_importances_
}).sort_values('importance', ascending=False)

print(feature_importance)

# =========================
# SAVE MODELS
# =========================
print("\n" + "="*50)
print("Saving Models...")
print("="*50)

joblib.dump(iso, "isolation_forest.pkl")
joblib.dump(xgb, "xgboost_model.pkl")

print("✅ Models saved successfully:")
print("   - isolation_forest.pkl")
print("   - xgboost_model.pkl")

# =========================
# TEST PREDICTION
# =========================
print("\n" + "="*50)
print("TESTING PREDICTION ON NEW DATA")
print("="*50)

# Create a suspicious transaction (must match training feature order)
test_transaction = pd.DataFrame({
    'TRANSACTION_AMOUNT': [100.0],
    'AMOUNT_PAID': [40.0],  # Significant underpayment
    'AMOUNT_DIFFERENCE': [60.0],
    'UNDERPAYMENT_FLAG': [1],
    'VEHICLE_SPEED': [150.0],  # Excessive speed
    'SPEED_ANOMALY_FLAG': [1],
})

# Reorder to match training data
test_transaction = test_transaction[X_train.columns]

# Add anomaly score
test_transaction['anomaly'] = iso.predict(test_transaction)

# Predict
prediction = xgb.predict(test_transaction)
probability = xgb.predict_proba(test_transaction)

print("\nTest Transaction:")
print(test_transaction.drop('anomaly', axis=1))
print(f"\nAnomaly Score: {test_transaction['anomaly'].values[0]}")
print(f"Fraud Prediction: {'🚨 FRAUD' if prediction[0] == 1 else '✅ NORMAL'}")
print(f"Fraud Probability: {probability[0][1]*100:.2f}%")
