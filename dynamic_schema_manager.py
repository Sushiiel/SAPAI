import pandas as pd
from sqlalchemy import create_engine, text, Table, Column, MetaData, Integer, Float, String, Boolean, DateTime
from urllib.parse import quote_plus
from datetime import datetime
import re

class DynamicSchemaManager:
    """Manages dynamic table creation for any dataset"""
    
    # SQL type mapping
    PANDAS_TO_SQL_TYPE_MAP = {
        'int64': 'INTEGER',
        'int32': 'INTEGER',
        'float64': 'DOUBLE',
        'float32': 'FLOAT',
        'object': 'NVARCHAR(500)',
        'bool': 'BOOLEAN',
        'datetime64[ns]': 'TIMESTAMP',
        'category': 'NVARCHAR(255)'
    }
    
    def __init__(self, hana_user, hana_password, hana_host, schema_name='DBADMIN'):
        self.hana_user = hana_user
        self.hana_password = hana_password
        self.hana_host = hana_host
        self.schema_name = schema_name.upper()  # User-specific schema (uppercase for HANA)
        self.engine = None
    
    def connect(self):
        """Establish connection to HANA"""
        encoded_password = quote_plus(self.hana_password)
        self.engine = create_engine(
            f"hana+hdbcli://{self.hana_user}:{encoded_password}@{self.hana_host}:443"
            "?encrypt=true&sslValidateCertificate=false"
        )
        return self.engine
    
    def sanitize_table_name(self, name):
        """Sanitize table name to be SQL-safe"""
        # Remove special characters, keep only alphanumeric and underscore
        name = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        # Ensure it starts with a letter
        if not name[0].isalpha():
            name = 'T_' + name
        # Convert to uppercase (HANA convention)
        return name.upper()
    
    def sanitize_column_name(self, name):
        """Sanitize column name to be SQL-safe"""
        # Remove special characters
        name = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        # Ensure it starts with a letter or underscore
        if name and not (name[0].isalpha() or name[0] == '_'):
            name = 'COL_' + name
        return name.upper()
    
    def infer_sql_type(self, dtype, sample_data=None):
        """Infer SQL type from pandas dtype"""
        dtype_str = str(dtype)
        
        # Check for string length if object type
        if dtype_str == 'object' and sample_data is not None:
            max_len = sample_data.astype(str).str.len().max()
            if max_len > 500:
                return f'NVARCHAR({min(max_len + 100, 5000)})'
            return 'NVARCHAR(500)'
        
        return self.PANDAS_TO_SQL_TYPE_MAP.get(dtype_str, 'NVARCHAR(500)')
    
    def analyze_dataset(self, df):
        """Analyze dataset and return schema information"""
        schema_info = {
            'row_count': len(df),
            'column_count': len(df.columns),
            'columns': [],
            'data_types': {},
            'sample_data': df.head(5).to_dict('records'),
            'null_counts': df.isnull().sum().to_dict(),
            'unique_counts': {col: df[col].nunique() for col in df.columns}
        }
        
        for col in df.columns:
            sanitized_col = self.sanitize_column_name(col)
            sql_type = self.infer_sql_type(df[col].dtype, df[col])
            
            schema_info['columns'].append({
                'original_name': col,
                'sanitized_name': sanitized_col,
                'pandas_type': str(df[col].dtype),
                'sql_type': sql_type,
                'null_count': int(df[col].isnull().sum()),
                'unique_count': int(df[col].nunique()),
                'sample_values': df[col].dropna().head(3).tolist()
            })
            
            schema_info['data_types'][col] = str(df[col].dtype)
        
        return schema_info
    
    def table_exists(self, table_name):
        """Check if table already exists"""
        try:
            query = text(f"""
                SELECT COUNT(*) as cnt
                FROM SYS.TABLES
                WHERE SCHEMA_NAME = :schema_name
                AND TABLE_NAME = :table_name
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema_name': self.schema_name, 'table_name': table_name})
                count = result.fetchone()[0]
                return count > 0
        except Exception as e:
            print(f"Error checking table existence: {e}")
            return False
    
    def create_table(self, table_name, schema_info, add_metadata=True):
        """Create table in HANA based on schema info"""
        try:
            # Sanitize table name
            table_name = self.sanitize_table_name(table_name)
            
            # Check if table exists
            if self.table_exists(table_name):
                return False, f"Table {table_name} already exists", table_name
            
            # Build CREATE TABLE statement
            columns_sql = []
            
            for col_info in schema_info['columns']:
                col_name = col_info['sanitized_name']
                col_type = col_info['sql_type']
                columns_sql.append(f'"{col_name}" {col_type}')
            
            # Add metadata columns if requested
            if add_metadata:
                columns_sql.append('"UPLOAD_TIMESTAMP" TIMESTAMP')
                columns_sql.append('"DATA_SOURCE" NVARCHAR(100)')
                columns_sql.append('"ROW_ID" INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY')
            
            create_table_sql = f"""
                CREATE TABLE "{self.schema_name}"."{table_name}" (
                    {', '.join(columns_sql)}
                )
            """
            
            # Execute CREATE TABLE
            with self.engine.connect() as conn:
                conn.execute(text(create_table_sql))
                conn.commit()
            
            return True, f"Table {table_name} created successfully", table_name
            
        except Exception as e:
            return False, f"Error creating table: {str(e)}", None
    
    def insert_data(self, df, table_name, add_metadata=True):
        """Insert data into the created table"""
        try:
            # Sanitize table name
            table_name = self.sanitize_table_name(table_name)
            
            # Prepare dataframe
            df_prepared = df.copy()
            
            # Sanitize column names
            df_prepared.columns = [self.sanitize_column_name(col) for col in df_prepared.columns]
            
            # Add metadata if requested
            if add_metadata:
                df_prepared['UPLOAD_TIMESTAMP'] = datetime.now()
                df_prepared['DATA_SOURCE'] = 'UI_UPLOAD_CUSTOM'
            
            # Insert data
            print(f"DEBUG: Executing to_sql for {table_name} with {len(df_prepared)} records")
            df_prepared.to_sql(
                table_name,
                self.engine,
                if_exists='append',
                index=False,
                schema=self.schema_name
            )
            print("DEBUG: to_sql completed successfully")
            
            return True, len(df_prepared), None
            
        except Exception as e:
            return False, 0, str(e)
    
    def get_table_info(self, table_name):
        """Get information about a table"""
        try:
            table_name = self.sanitize_table_name(table_name)
            
            query = text(f"""
                SELECT 
                    COUNT(*) as row_count,
                    (SELECT COUNT(*) FROM SYS.TABLE_COLUMNS 
                     WHERE SCHEMA_NAME = :schema_name AND TABLE_NAME = :table_name) as column_count
                FROM "{self.schema_name}"."{table_name}"
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema_name': self.schema_name, 'table_name': table_name})
                row = result.fetchone()
                
                return {
                    'row_count': row[0],
                    'column_count': row[1],
                    'table_name': table_name
                }
        except Exception as e:
            return {'error': str(e)}
    
    def get_table_columns(self, table_name):
        """Get list of columns for a table"""
        try:
            table_name = self.sanitize_table_name(table_name)
            
            query = text("""
                SELECT COLUMN_NAME, DATA_TYPE_NAME
                FROM SYS.TABLE_COLUMNS
                WHERE SCHEMA_NAME = :schema_name
                AND TABLE_NAME = :table_name
                ORDER BY POSITION
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema_name': self.schema_name, 'table_name': table_name})
                columns = []
                for row in result:
                    columns.append({
                        'name': row[0],
                        'type': row[1]
                    })
                return columns
        except Exception as e:
            print(f"Error getting table columns: {e}")
            return []
    
    def list_custom_tables(self):
        """List all tables in DBADMIN schema"""
        try:
            # Join SYS.TABLES with SYS.M_CS_TABLES (Column Store) to get record count
            # Use M_RS_TABLES for row store if needed, but we assume column store for analytics
            query = text("""
                SELECT 
                    T.TABLE_NAME,
                    COALESCE(M.RECORD_COUNT, 0) as RECORD_COUNT,
                    T.CREATE_TIME
                FROM SYS.TABLES T
                LEFT JOIN SYS.M_CS_TABLES M 
                    ON T.SCHEMA_NAME = M.SCHEMA_NAME 
                    AND T.TABLE_NAME = M.TABLE_NAME
                WHERE T.SCHEMA_NAME = :schema_name
                ORDER BY T.CREATE_TIME DESC
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema_name': self.schema_name})
                tables = []
                for row in result:
                    tables.append({
                        'table_name': row[0],
                        'row_count': row[1],
                        'created_at': str(row[2]) if row[2] else None
                    })
                return tables
        except Exception as e:
            print(f"Error listing tables: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def delete_table(self, table_name):
        """Delete a table from the schema"""
        try:
            table_name = self.sanitize_table_name(table_name)
            
            # Check if table exists
            if not self.table_exists(table_name):
                return False, f"Table {table_name} does not exist", None
            
            # Drop table
            query = text(f'DROP TABLE "{self.schema_name}"."{table_name}"')
            
            with self.engine.connect() as conn:
                conn.execute(query)
                conn.commit()
            
            return True, f"Table {table_name} deleted successfully", table_name
            
        except Exception as e:
            return False, f"Error deleting table: {str(e)}", None


def create_custom_table_workflow(csv_file, table_name, hana_user, hana_password, hana_host, schema_name='DBADMIN'):
    """
    Complete workflow: analyze CSV, create table, insert data
    
    Args:
        schema_name: User-specific schema name (default: 'DBADMIN')
    
    Returns:
        dict: {
            'success': bool,
            'message': str,
            'table_name': str,
            'schema_info': dict,
            'records_inserted': int
        }
    """
    result = {
        'success': False,
        'message': '',
        'table_name': None,
        'schema_info': None,
        'records_inserted': 0
    }
    
    try:
        # Read CSV
        df = pd.read_csv(csv_file)
        
        # Initialize manager with user schema
        manager = DynamicSchemaManager(hana_user, hana_password, hana_host, schema_name=schema_name)
        manager.connect()
        
        # Analyze dataset
        print(f"DEBUG: Analyzing dataset from {csv_file}")
        schema_info = manager.analyze_dataset(df)
        result['schema_info'] = schema_info
        
        # Create table
        print(f"DEBUG: Creating table {table_name}")
        success, message, created_table_name = manager.create_table(table_name, schema_info)
        
        if not success:
            print(f"DEBUG: Table creation failed: {message}")
            result['message'] = message
            return result
        
        result['table_name'] = created_table_name
        
        # Insert data
        print(f"DEBUG: Inserting data into {created_table_name}")
        insert_success, records_inserted, error = manager.insert_data(df, created_table_name)
        
        if not insert_success:
            result['message'] = f'Table created but data insertion failed: {error}'
            return result
        
        result['success'] = True
        result['message'] = f'Successfully created table {created_table_name} and inserted {records_inserted} records'
        result['records_inserted'] = records_inserted
        
        return result
    
    except Exception as e:
        result['message'] = f'Error: {str(e)}'
        return result
