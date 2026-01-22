from sqlalchemy import create_engine, text
import pandas as pd
from urllib.parse import quote_plus
from datetime import datetime

# HANA Config
HANA_USER = "DBADMIN"
HANA_PASSWORD = "595162sushiielA@"
HANA_HOST = "8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com"

def init_training_table():
    print("Connecting to HANA...")
    encoded_password = quote_plus(HANA_PASSWORD)
    engine = create_engine(f"hana+hdbcli://{HANA_USER}:{encoded_password}@{HANA_HOST}:443?encrypt=true&sslValidateCertificate=false")
    
    # Create dummy training data
    data = {
        'TRANSACTION_ID': range(1, 101),
        'TIMESTAMP': [datetime.now()] * 100,
        'VEHICLE_ID': [f'V_{i}' for i in range(100)],
        'VEHICLE_TYPE': ['Car'] * 100,
        'TOLL_PLAZA_ID': ['P_1'] * 100,
        'TRANSACTION_AMOUNT': [50.0] * 50 + [50.0] * 50,
        'AMOUNT_PAID': [50.0] * 50 + [20.0] * 50,  # 50 normal, 50 fraud
        'VEHICLE_SPEED': [60.0] * 50 + [120.0] * 50, # 50 normal, 50 fast
        'FRAUD_LABEL': [0] * 50 + [1] * 50  # 50 normal, 50 fraud
    }
    
    df = pd.DataFrame(data)
    
    # Add engineered features that the model expects
    df['AMOUNT_DIFFERENCE'] = df['TRANSACTION_AMOUNT'] - df['AMOUNT_PAID']
    df['UNDERPAYMENT_FLAG'] = (df['AMOUNT_DIFFERENCE'] > 0).astype(int)
    df['SPEED_ANOMALY_FLAG'] = (df['VEHICLE_SPEED'] > 100).astype(int)
    
    data_upload = df.copy()
    data_upload['UPLOAD_TIMESTAMP'] = datetime.now()
    
    print("Creating TOLL_FRAUD_TRAINING_DATA table...")
    try:
        data_upload.to_sql(
            'TOLL_FRAUD_TRAINING_DATA',
            engine,
            schema='DBADMIN',
            if_exists='replace',
            index=False
        )
        print("✅ Success! Table created and initialized with 100 records.")
        print("You can now use the 'Retrain All Models' button.")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    init_training_table()
