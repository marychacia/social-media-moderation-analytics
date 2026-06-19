import pytest
import pandas as pd
from pathlib import Path
from data_loader import to_nested, to_frames

@pytest.fixture
def sample_frames():
    users = pd.DataFrame({'user_id': ['u1', 'u2'], 'name': ['User 1', 'User 2']})
    posts = pd.DataFrame({'post_id': ['p1', 'p2'], 'user_id': ['u1', 'u2'], 'content': ['c1', 'c2']})
    interactions = pd.DataFrame({'interaction_id': ['i1'], 'post_id': ['p1'], 'type': ['like']})
    topics = pd.DataFrame({'topic_id': ['t1'], 'name': ['Topic 1']})
    return {'users': users, 'posts': posts, 'interactions': interactions, 'topics': topics}

def test_to_nested_and_back(sample_frames):
    nested = to_nested(sample_frames)
    frames = to_frames(nested)
    
    # Check if frames are reconstructed (order might differ, so we sort)
    assert len(frames['users']) == len(sample_frames['users'])
    assert len(frames['posts']) == len(sample_frames['posts'])
    assert len(frames['interactions']) == len(sample_frames['interactions'])
