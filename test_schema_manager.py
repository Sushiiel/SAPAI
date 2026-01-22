import pandas as pd
from dynamic_schema_manager import DynamicSchemaManager

# Create test data
test_data = {
    'name': ['Alice', 'Bob', 'Charlie'],
    'age': [30, 25, 35],
    'salary': [75000.50, 65000.75, 85000.25],
    'is_active': [True, True, False]
}

df = pd.DataFrame(test_data)

print("Test DataFrame:")
print(df)
print("\n" + "="*50 + "\n")

# Test schema analysis (no HANA connection needed)
try:
    manager = DynamicSchemaManager('user', 'pass', 'host')
    schema_info = manager.analyze_dataset(df)
    
    print("Schema Analysis Success!")
    print(f"Rows: {schema_info['row_count']}")
    print(f"Columns: {schema_info['column_count']}")
    print("\nColumn Details:")
    for col in schema_info['columns']:
        print(f"  - {col['original_name']}: {col['sql_type']}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
