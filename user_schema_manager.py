import pandas as pd
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
import re

class UserSchemaManager:
    """Manages per-user schemas in HANA database"""
    
    def __init__(self, hana_user, hana_password, hana_host):
        self.hana_user = hana_user
        self.hana_password = hana_password
        self.hana_host = hana_host
        self.engine = None
    
    def connect(self):
        """Establish connection to HANA"""
        encoded_password = quote_plus(self.hana_password)
        self.engine = create_engine(
            f"hana+hdbcli://{self.hana_user}:{encoded_password}@{self.hana_host}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )
        return self.engine
    
    def sanitize_schema_name(self, uid):
        """Create a safe schema name from Firebase UID"""
        # Remove special characters, keep only alphanumeric
        # HANA schema names must start with a letter
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '_', uid)
        # Ensure it starts with a letter
        if safe_name and not safe_name[0].isalpha():
            safe_name = 'U_' + safe_name
        # Limit length (HANA has limits)
        safe_name = safe_name[:30]  # HANA schema name limit
        return safe_name.upper()
    
    def create_user_schema(self, uid, email):
        """Create a new schema for a user"""
        try:
            schema_name = self.sanitize_schema_name(uid)
            
            # Check if schema already exists
            if self.schema_exists(schema_name):
                return True, schema_name, "Schema already exists"
            
            # Create schema
            query = text(f'CREATE SCHEMA "{schema_name}"')
            
            with self.engine.connect() as conn:
                conn.execute(query)
                conn.commit()
            
            # Store user mapping (optional - you could use a table for this)
            # For now, we'll just return the schema name
            
            return True, schema_name, f"Schema {schema_name} created successfully"
            
        except Exception as e:
            return False, None, f"Error creating schema: {str(e)}"
    
    def schema_exists(self, schema_name):
        """Check if schema exists"""
        try:
            query = text("""
                SELECT COUNT(*) as cnt
                FROM SYS.SCHEMAS
                WHERE SCHEMA_NAME = :schema_name
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema_name': schema_name})
                count = result.fetchone()[0]
                return count > 0
        except Exception as e:
            print(f"Error checking schema existence: {e}")
            return False
    
    def get_user_schema(self, uid):
        """Get schema name for a user"""
        return self.sanitize_schema_name(uid)
    
    def grant_schema_permissions(self, schema_name, hana_user):
        """Grant necessary permissions to user on their schema"""
        try:
            queries = [
                text(f'GRANT ALL PRIVILEGES ON SCHEMA "{schema_name}" TO "{hana_user}"'),
                text(f'ALTER USER "{hana_user}" SET DEFAULT SCHEMA "{schema_name}"')
            ]
            
            with self.engine.connect() as conn:
                for query in queries:
                    try:
                        conn.execute(query)
                    except Exception as e:
                        print(f"Warning: Could not grant permission: {e}")
                conn.commit()
            
            return True
        except Exception as e:
            print(f"Error granting permissions: {e}")
            return False
