import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus

# =========================
# HANA CONNECTION
# =========================
HANA_USER = "DBADMIN"
HANA_PASSWORD = "595162sushiielA@"
HANA_HOST = "8a92d7b9-4135-40e2-87fb-e706dd3e78c1.hna1.prod-us10.hanacloud.ondemand.com"

encoded_password = quote_plus(HANA_PASSWORD)

print("Connecting to SAP HANA Cloud...")
print(f"Host: {HANA_HOST}")
print(f"User: {HANA_USER}")
print("-" * 60)

try:
    engine = create_engine(
        f"hana+hdbcli://{HANA_USER}:{encoded_password}@{HANA_HOST}:443"
        "?encrypt=true&sslValidateCertificate=false"
    )
    
    # Test connection and fetch first 10 rows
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
    LIMIT 10
    """
    
    print("\nExecuting query...")
    df = pd.read_sql(query, engine)
    
    print("\n✅ Connection successful!")
    print(f"\nFirst 10 rows from V_TOLL_FRAUD_FEATURES:\n")
    print("=" * 80)
    print(df.to_string(index=False))
    print("=" * 80)
    
    print(f"\nTotal columns: {len(df.columns)}")
    print(f"Rows fetched: {len(df)}")
    
    # Show data types
    print("\nColumn Data Types:")
    print(df.dtypes)
    
    # Show basic statistics
    print("\nBasic Statistics:")
    print(df.describe())
    
except Exception as e:
    print(f"\n❌ Connection failed!")
    print(f"Error: {str(e)}")
    print("\nPossible solutions:")
    print("1. Ensure your HANA Cloud instance is RUNNING (not stopped)")
    print("2. Add your IP address (136.233.9.107) to the allowed connections")
    print("3. Change allowed connections to 'Allow all IP addresses'")
    print("\nTo fix: Go to SAP BTP Cockpit → HANA Cloud → Manage Configuration → Connections")
