import pytest
import pandas as pd
import sqlite3
from pathlib import Path
from db_handler import save_to_sql

@pytest.fixture
def sample_frames():
    users = pd.DataFrame({'user_id': ['u1'], 'name': ['User 1']})
    posts = pd.DataFrame({'post_id': ['p1'], 'user_id': ['u1'], 'content': ['c1']})
    interactions = pd.DataFrame({'interaction_id': ['i1'], 'post_id': ['p1'], 'type': ['like']})
    topics = pd.DataFrame({'topic_id': ['t1'], 'name': ['Topic 1']})
    return {'users': users, 'posts': posts, 'interactions': interactions, 'topics': topics}

def test_save_to_sql(sample_frames, tmp_path):
    # Override DATA_DIR for test safety
    import db_handler
    original_db_path = db_handler.DB_PATH
    db_handler.DB_PATH = tmp_path / "test.db"
    
    path = save_to_sql(sample_frames)
    assert Path(path).exists()
    
    # Verify content
    conn = sqlite3.connect(path)
    df = pd.read_sql("SELECT * FROM users", conn)
    assert len(df) == 1
    assert df.iloc[0]['user_id'] == 'u1'
    conn.close()
    
    # Restore original path
    db_handler.DB_PATH = original_db_path
