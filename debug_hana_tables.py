from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
from app import HANA_CONFIG

def check_sys_tables():
    encoded_password = quote_plus(HANA_CONFIG['password'])
    engine = create_engine(
        f"hana+hdbcli://{HANA_CONFIG['user']}:{encoded_password}@{HANA_CONFIG['host']}:443"
        "?encrypt=true&sslValidateCertificate=false"
    )
    
    # Try creating a connection
    try:
        with engine.connect() as conn:
            # Check columns in SYS.TABLES
            print("Checking columns in SYS.TABLES...")
            result = conn.execute(text("SELECT COLUMN_NAME FROM SYS.TABLE_COLUMNS WHERE SCHEMA_NAME = 'SYS' AND TABLE_NAME = 'TABLES'"))
            columns = [row[0] for row in result]
            print("Columns in SYS.TABLES:", columns)
            if 'RECORD_COUNT' in columns:
                print("RECORD_COUNT is present.")
            else:
                print("RECORD_COUNT is MISSING.")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_sys_tables()
