from __future__ import annotations
import json
from pathlib import Path

import pandas as pd

import audit_log


DATA_DIR = Path(__file__).parent / "data"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"


def _read_csv(path: Path) -> pd.DataFrame:
    """POSTS.csv has non-UTF-8 bytes so use latin-1 encoding."""
    try:
        return pd.read_csv(path, encoding="utf-8")
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="latin-1")


def load_csvs(folder: str | Path) -> dict[str, pd.DataFrame]:
    folder = Path(folder)
    frames = {
        "users": _read_csv(folder / "USERS.csv"),
        "posts": _read_csv(folder / "POSTS.csv"),
        "interactions": _read_csv(folder / "INTERACTIONS.csv"),
        "topics": _read_csv(folder / "TOPICS.csv"),
    }
    audit_log.log(
        "LOAD_CSV",
        ", ".join(f"{k}={len(v)}" for k, v in frames.items()),
    )
    return frames


def to_nested(frames: dict[str, pd.DataFrame]) -> dict:
    """Convert flat DataFrames into the nested JSON-ready dict."""
    users, posts, inter, topics = (
        frames["users"], frames["posts"], frames["interactions"], frames["topics"]
    )

    topics_d = {r["topic_id"]: r.to_dict() for _, r in topics.iterrows()}

    # Group interactions by post for O(n) nesting
    interactions_by_post: dict[str, list[dict]] = {}
    for _, r in inter.iterrows():
        interactions_by_post.setdefault(r["post_id"], []).append(r.to_dict())

    user_ids = set(users["user_id"])
    post_ids = set(posts["post_id"])

    posts_by_user: dict[str, list[dict]] = {}
    orphan_posts = []
    for _, r in posts.iterrows():
        rec = r.to_dict()
        rec["interactions"] = interactions_by_post.get(rec["post_id"], [])
        if rec["user_id"] in user_ids:
            posts_by_user.setdefault(rec["user_id"], []).append(rec)
        else:
            orphan_posts.append(rec)

    orphan_interactions = [
        ix for pid, lst in interactions_by_post.items()
        if pid not in post_ids
        for ix in lst
    ]

    users_d = {}
    for _, r in users.iterrows():
        rec = r.to_dict()
        rec["posts"] = posts_by_user.get(rec["user_id"], [])
        users_d[rec["user_id"]] = rec

    nested = {
        "topics": topics_d,
        "users": users_d,
        "orphans": {"posts": orphan_posts, "interactions": orphan_interactions},
    }
    audit_log.log(
        "NEST",
        f"topics={len(topics_d)}, users={len(users_d)}, "
        f"orphan_posts={len(orphan_posts)}, orphan_inter={len(orphan_interactions)}",
    )
    return nested


def to_frames(nested: dict) -> dict[str, pd.DataFrame]:
    """Reverse: nested dict back into flat DataFrames for analysis."""
    topics = pd.DataFrame(nested["topics"].values())
    users_rows, posts_rows, inter_rows = [], [], []
    for u in nested["users"].values():
        u_copy = {k: v for k, v in u.items() if k != "posts"}
        users_rows.append(u_copy)
        for p in u.get("posts", []):
            p_copy = {k: v for k, v in p.items() if k != "interactions"}
            posts_rows.append(p_copy)
            inter_rows.extend(p.get("interactions", []))

    return {
        "topics": topics,
        "users": pd.DataFrame(users_rows),
        "posts": pd.DataFrame(posts_rows),
        "interactions": pd.DataFrame(inter_rows),
    }


def save_snapshot(nested: dict, path: Path = SNAPSHOT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(json.dumps(nested, indent=2, default=str), encoding="utf-8")
    audit_log.log("SAVE_SNAPSHOT", str(path))
    return path


def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    audit_log.log("LOAD_SNAPSHOT", str(path))
    return data


def has_snapshot(path: Path = SNAPSHOT_PATH) -> bool:
    return path.exists()
