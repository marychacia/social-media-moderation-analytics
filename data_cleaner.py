import numpy as np
import pandas as pd

import audit_log

# Known date formats observed across USERS.join_date and POSTS.timestamp
_DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y",
]


def _parse_date(value) -> pd.Timestamp | None:
    if pd.isna(value) or value == "":
        return pd.NaT

    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return pd.to_datetime(s, format=fmt)
        except (ValueError, TypeError):
            continue
    # Last resort: let pandas guess (silenced)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return pd.to_datetime(s, errors="coerce")
        except Exception:  # pragma: no cover - defensive
            return pd.NaT


def clean_users(users: pd.DataFrame) -> pd.DataFrame:
    df = users.copy()
    before = len(df)
    df["join_date"] = df["join_date"].apply(_parse_date)
    # Treat 1970-epoch dates as null (clearly placeholder data)
    epoch_mask = df["join_date"].dt.year == 1970
    df.loc[epoch_mask, "join_date"] = pd.NaT
    df["location"] = df["location"].fillna("unknown")
    df["join_date"] = df["join_date"].astype(str).replace("NaT", "")
    audit_log.log(
        "CLEAN_USERS",
        f"rows={before}, epoch_dates_nulled={int(epoch_mask.sum())}, "
        f"locations_filled={int(users['location'].isna().sum())}",
    )
    return df


def clean_posts(posts: pd.DataFrame) -> pd.DataFrame:
    df = posts.copy()
    before = len(df)
    df["timestamp"] = df["timestamp"].apply(_parse_date)
    # Functional req: rename text_preview -> content_preview
    df = df.rename(columns={"text_preview": "content_preview"})
    # Flag rows marked 'Duplicate post content' and drop them
    dup_mask = df["content_preview"].astype(str).str.strip() == "Duplicate post content"
    df = df.loc[~dup_mask].copy()
    df["content_preview"] = df["content_preview"].fillna("")
    df["topic_id"] = df["topic_id"].fillna("UNKNOWN")
    df["language"] = df["language"].fillna("und")
    # Drop rows that still have no parseable timestamp
    null_ts = df["timestamp"].isna().sum()
    df = df.dropna(subset=["timestamp"]).copy()
    df["timestamp_str"] = df["timestamp"].astype(str)
    audit_log.log(
        "CLEAN_POSTS",
        f"rows_in={before}, rows_out={len(df)}, duplicates_removed={int(dup_mask.sum())}, "
        f"unparseable_timestamps_dropped={int(null_ts)}",
    )
    return df


def clean_interactions(inter: pd.DataFrame) -> pd.DataFrame:
    df = inter.copy()
    before = len(df)
    df["timestamp"] = df["timestamp"].apply(_parse_date)
    null_ts = df["timestamp"].isna().sum()
    df = df.dropna(subset=["timestamp"]).copy()
    # reaction_type is correctly null for non-like interactions; preserve as empty string
    df["reaction_type"] = df["reaction_type"].fillna("")
    df["timestamp_str"] = df["timestamp"].astype(str)
    audit_log.log(
        "CLEAN_INTERACTIONS",
        f"rows_in={before}, rows_out={len(df)}, unparseable_dropped={int(null_ts)}",
    )
    return df


def exclude_bots(users: pd.DataFrame, posts: pd.DataFrame, inter: pd.DataFrame
                 ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Functional req: exclude account_type == 'bot' from all human behaviour analysis."""
    bot_ids = set(users.loc[users["account_type"] == "bot", "user_id"])
    u_out = users[users["account_type"] != "bot"].copy()
    p_out = posts[~posts["user_id"].isin(bot_ids)].copy()
    i_out = inter[~inter["user_id"].isin(bot_ids)].copy()
    audit_log.log(
        "EXCLUDE_BOTS",
        f"bot_users={len(bot_ids)}, "
        f"posts_removed={len(posts)-len(p_out)}, "
        f"interactions_removed={len(inter)-len(i_out)}",
    )
    return u_out, p_out, i_out


def clean_all(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Run full cleaning pipeline."""
    cleaned = {
        "users": clean_users(frames["users"]),
        "posts": clean_posts(frames["posts"]),
        "interactions": clean_interactions(frames["interactions"]),
        "topics": frames["topics"].copy(),  # TOPICS is already clean
    }
    audit_log.log("CLEAN_ALL_COMPLETE")
    return cleaned
