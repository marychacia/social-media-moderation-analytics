import pandas as pd
from db_handler import save_to_sql
import os

# Create dummy dataframes
df1 = pd.DataFrame({'a': [1, 2], 'b': [3, 4]})
frames = {'test_table': df1}

# Call function
path = save_to_sql(frames)
print(f"Database path: {path}")
print(f"File exists: {os.path.exists(path)}")

# Verify content
import sqlite3
conn = sqlite3.connect(path)
df_read = pd.read_sql("SELECT * FROM test_table", conn)
print(df_read)
conn.close()
