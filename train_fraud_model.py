import joblib

joblib.dump(iso, "isolation_forest.pkl")
joblib.dump(xgb, "xgboost_model.pkl")

print("Models saved successfully")
