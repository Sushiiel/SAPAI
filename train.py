import pandas as pd
from sqlalchemy import create_engine
from sklearn.ensemble import IsolationForest
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import joblib
from urllib.parse import quote_plus   # ✅ NEW (IMPORTANT)

from urllib.parse import quote_plus
from sqlalchemy import create_engine

HANA_USER = "DBADMIN"
HANA_PASSWORD = "595162sushiielA@"
HANA_HOST = "8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com"

encoded_password = quote_plus(HANA_PASSWORD)

engine = create_engine(
    f"hana+hdbcli://{HANA_USER}:{encoded_password}@{HANA_HOST}:443"
    "?encrypt=true&sslValidateCertificate=false"
)

# =========================
# LOAD DATA FROM HANA VIEW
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

df = pd.read_sql(query, engine)
print("Data loaded:", df.shape)

# =========================
# SPLIT FEATURES / TARGET
# =========================
X = df.drop("FRAUD_LABEL", axis=1)
y = df["FRAUD_LABEL"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# =========================
# ISOLATION FOREST
# =========================
iso = IsolationForest(
    contamination=0.05,
    random_state=42
)
iso.fit(X_train)

# Add anomaly score
X_train["anomaly"] = iso.predict(X_train)
X_test["anomaly"] = iso.predict(X_test)

# =========================
# XGBOOST CLASSIFIER
# =========================
xgb = XGBClassifier(
    eval_metric="logloss",
    random_state=42
)
xgb.fit(X_train, y_train)

# =========================
# EVALUATION
# =========================
y_pred = xgb.predict(X_test)
print("\nMODEL EVALUATION\n")
print(classification_report(y_test, y_pred))

# =========================
# SAVE MODELS
# =========================
joblib.dump(iso, "isolation_forest.pkl")
joblib.dump(xgb, "xgboost_model.pkl")

print("Models saved successfully")
