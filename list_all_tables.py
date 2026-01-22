from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
from app import HANA_CONFIG

def list_dbadmin_tables():
    print("Connecting to SAP HANA Cloud...")
    try:
        encoded_password = quote_plus(HANA_CONFIG['password'])
        engine = create_engine(
            f"hana+hdbcli://{HANA_CONFIG['user']}:{encoded_password}@{HANA_CONFIG['host']}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )
        
        with engine.connect() as conn:
            print("✅ Connection successful!")
            print("\nFetching tables for schema 'DBADMIN'...")
            
            # Query to list all tables in DBADMIN schema
            query = text("SELECT TABLE_NAME FROM SYS.TABLES WHERE SCHEMA_NAME = 'DBADMIN' ORDER BY TABLE_NAME")
            result = conn.execute(query)
            
            tables = [row[0] for row in result]
            
            if tables:
                print(f"\nFound {len(tables)} tables in DBADMIN schema:")
                print("-" * 40)
                for table in tables:
                    print(f"📄 {table}")
                print("-" * 40)
            else:
                print("\n⚠️ No tables found in DBADMIN schema.")
                
    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    list_dbadmin_tables()
