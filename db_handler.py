import sqlite3
import pandas as pd
from pathlib import Path
import audit_log

DATA_DIR = Path(__file__).parent / "data"
DB_PATH = DATA_DIR / "snapshot.db"

def save_to_sql(frames: dict[str, pd.DataFrame]) -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    # Use context manager for connection; it automatically commits/closes.
    with sqlite3.connect(DB_PATH) as conn:
        for table_name, df in frames.items():
            # 'replace' ensures that we start fresh for the exported dataset
            df.to_sql(table_name, conn, if_exists="replace", index=False)
            
    audit_log.log("SAVE_SQL", str(DB_PATH))
    return str(DB_PATH)
