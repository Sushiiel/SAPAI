import pandas as pd
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
import json
from datetime import datetime

class DatasetValidator:
    """Validates dataset schema and data types before upload"""
    
    REQUIRED_SCHEMA = {
        'transaction_amount': ['int64', 'float64', 'int32', 'float32'],
        'amount_paid': ['int64', 'float64', 'int32', 'float32'],
        'vehicle_speed': ['int64', 'float64', 'int32', 'float32'],
        'fraud_label': ['int64', 'int32', 'bool']
    }
    
    def __init__(self):
        self.errors = []
        self.warnings = []
    
    def validate_schema(self, df):
        """Validate that all required columns are present (case-insensitive)"""
        # Normalize dataframe columns to lowercase
        df.columns = df.columns.str.lower()
        
        missing_columns = set(self.REQUIRED_SCHEMA.keys()) - set(df.columns)
        
        if missing_columns:
            self.errors.append(f"Missing required columns: {', '.join(missing_columns)}")
            return False
        
        return True
    
    def validate_data_types(self, df):
        """Validate data types of each column"""
        for column, allowed_types in self.REQUIRED_SCHEMA.items():
            if column in df.columns:
                actual_type = str(df[column].dtype)
                if actual_type not in allowed_types:
                    self.errors.append(
                        f"Column '{column}' has invalid type '{actual_type}'. "
                        f"Expected one of: {', '.join(allowed_types)}"
                    )
        
        return len(self.errors) == 0
    
    def validate_data_ranges(self, df):
        """Validate data is within acceptable ranges"""
        # Transaction amount should be non-negative
        if (df['transaction_amount'] < 0).any():
            self.errors.append("transaction_amount contains negative values")
        
        # Amount paid should be non-negative
        if (df['amount_paid'] < 0).any():
            self.errors.append("amount_paid contains negative values")
        
        # Vehicle speed should be reasonable (0-300 km/h)
        if (df['vehicle_speed'] < 0).any() or (df['vehicle_speed'] > 300).any():
            self.errors.append("vehicle_speed contains unrealistic values (should be 0-300 km/h)")
        
        # Fraud label should be 0 or 1
        if not df['fraud_label'].isin([0, 1]).all():
            self.errors.append("fraud_label should only contain 0 or 1")
        
        return len(self.errors) == 0
    
    def validate_missing_values(self, df):
        """Check for missing values"""
        missing = df[list(self.REQUIRED_SCHEMA.keys())].isnull().sum()
        
        if missing.any():
            for col, count in missing[missing > 0].items():
                self.warnings.append(f"Column '{col}' has {count} missing values")
        
        return True
    
    def validate_duplicates(self, df):
        """Check for duplicate rows"""
        duplicates = df.duplicated().sum()
        if duplicates > 0:
            self.warnings.append(f"Dataset contains {duplicates} duplicate rows")
        
        return True
    
    def validate(self, df):
        """Run all validations"""
        self.errors = []
        self.warnings = []
        
        validations = [
            self.validate_schema(df),
            self.validate_data_types(df),
            self.validate_data_ranges(df),
            self.validate_missing_values(df),
            self.validate_duplicates(df)
        ]
        
        return all(validations), self.errors, self.warnings


class DatasetManager:
    """Manages dataset uploads to HANA database"""
    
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
    
    def prepare_data(self, df):
        """Prepare and enrich dataset with calculated fields"""
        # Create a copy to avoid modifying original
        df_prepared = df.copy()
        
        # Calculate derived fields
        df_prepared['amount_difference'] = (
            df_prepared['transaction_amount'] - df_prepared['amount_paid']
        )
        
        df_prepared['underpayment_flag'] = (
            df_prepared['amount_difference'] > 5
        ).astype(int)
        
        df_prepared['speed_anomaly_flag'] = (
            (df_prepared['vehicle_speed'] > 120) | 
            (df_prepared['vehicle_speed'] < 40)
        ).astype(int)
        
        # Add metadata
        df_prepared['upload_timestamp'] = datetime.now()
        df_prepared['data_source'] = 'UI_UPLOAD'
        
        return df_prepared
    
    def upload_to_hana(self, df, table_name='TOLL_FRAUD_TRAINING_DATA'):
        """Upload dataset to HANA database"""
        try:
            # Prepare data
            df_prepared = self.prepare_data(df)
            
            # Upload to HANA
            # Convert columns to uppercase to match HANA table definition
            df_prepared.columns = df_prepared.columns.str.upper()
            
            df_prepared.to_sql(
                table_name,
                self.engine,
                if_exists='append',
                index=False,
                schema='DBADMIN'
            )
            
            return True, len(df_prepared), None
        
        except Exception as e:
            return False, 0, str(e)
    
    def get_dataset_stats(self):
        """Get statistics about uploaded datasets"""
        try:
            query = """
            SELECT 
                COUNT(*) as total_records,
                SUM(CASE WHEN fraud_label = 1 THEN 1 ELSE 0 END) as fraud_count,
                SUM(CASE WHEN fraud_label = 0 THEN 1 ELSE 0 END) as normal_count,
                AVG(transaction_amount) as avg_transaction,
                MAX(upload_timestamp) as last_upload
            FROM DBADMIN.TOLL_FRAUD_TRAINING_DATA
            """
            
            with self.engine.connect() as conn:
                result = conn.execute(text(query))
                row = result.fetchone()
                
                return {
                    'total_records': row[0],
                    'fraud_count': row[1],
                    'normal_count': row[2],
                    'fraud_rate': (row[1] / row[0] * 100) if row[0] > 0 else 0,
                    'avg_transaction': float(row[3]) if row[3] else 0,
                    'last_upload': str(row[4]) if row[4] else None
                }
        
        except Exception as e:
            return {'error': str(e)}


def validate_and_upload_dataset(csv_file, hana_user, hana_password, hana_host):
    """
    Complete workflow: validate CSV, upload to HANA, return results
    
    Returns:
        dict: {
            'success': bool,
            'message': str,
            'errors': list,
            'warnings': list,
            'records_uploaded': int,
            'dataset_stats': dict
        }
    """
    result = {
        'success': False,
        'message': '',
        'errors': [],
        'warnings': [],
        'records_uploaded': 0,
        'dataset_stats': {}
    }
    
    try:
        # Read CSV
        df = pd.read_csv(csv_file)
        
        # Validate
        validator = DatasetValidator()
        is_valid, errors, warnings = validator.validate(df)
        
        result['errors'] = errors
        result['warnings'] = warnings
        
        if not is_valid:
            result['message'] = 'Dataset validation failed'
            return result
        
        # Upload to HANA
        manager = DatasetManager(hana_user, hana_password, hana_host)
        manager.connect()
        
        upload_success, records_uploaded, error = manager.upload_to_hana(df)
        
        if not upload_success:
            result['message'] = f'Upload failed: {error}'
            result['errors'].append(error)
            return result
        
        # Get updated stats
        stats = manager.get_dataset_stats()
        
        result['success'] = True
        result['message'] = f'Successfully uploaded {records_uploaded} records to HANA database'
        result['records_uploaded'] = records_uploaded
        result['dataset_stats'] = stats
        
        return result
    
    except Exception as e:
        result['message'] = f'Error processing dataset: {str(e)}'
        result['errors'].append(str(e))
        return result
