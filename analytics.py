from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # Default to non-interactive; Tkinter overrides if needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

import audit_log


# ---------- Basic statistics -------------------------------------------------

def engagement_stats(inter: pd.DataFrame, metric: str = "interaction_type") -> pd.DataFrame:
    """Mean / mode / median for a chosen engagement metric.

    Numeric metrics use mean+median; categorical use mode + counts.
    The GUI exposes counts-per-post and counts-per-user as numeric metrics.
    """
    if metric == "interactions_per_post":
        series = inter.groupby("post_id").size()
        out = pd.DataFrame({
            "metric": [metric],
            "mean": [series.mean()],
            "median": [series.median()],
            "mode": [series.mode().iloc[0] if not series.mode().empty else np.nan],
            "n": [len(series)],
        })
    elif metric == "interactions_per_user":
        series = inter.groupby("user_id").size()
        out = pd.DataFrame({
            "metric": [metric],
            "mean": [series.mean()],
            "median": [series.median()],
            "mode": [series.mode().iloc[0] if not series.mode().empty else np.nan],
            "n": [len(series)],
        })
    elif metric == "interaction_type":
        counts = inter["interaction_type"].value_counts()
        out = pd.DataFrame({
            "metric": ["interaction_type"],
            "mean": [np.nan],
            "median": [np.nan],
            "mode": [counts.idxmax()],
            "n": [len(inter)],
        })
    else:
        raise ValueError(f"Unknown metric: {metric}")
    audit_log.log("STATS", f"metric={metric}")
    return out


# ---------- Merge: report patterns by category & moderation level -----------

def report_patterns(posts: pd.DataFrame, inter: pd.DataFrame, topics: pd.DataFrame
                    ) -> pd.DataFrame:
    reports = inter[inter["interaction_type"] == "report"].copy()
    merged = (
        reports.merge(posts[["post_id", "topic_id"]], on="post_id", how="inner")
        .merge(topics[["topic_id", "category", "moderation_level"]], on="topic_id", how="inner")
    )
    out = (
        merged.groupby(["category", "moderation_level"])
        .size()
        .reset_index(name="report_count")
        .sort_values("report_count", ascending=False)
    )
    audit_log.log("MERGE_REPORT_PATTERNS", f"rows={len(out)}")
    return out


# ---------- Reshape: pivot posts by hour vs topic ---------------------------

def pivot_hour_by_topic(posts: pd.DataFrame, topics: pd.DataFrame) -> pd.DataFrame:
    df = posts.copy()
    df["hour"] = pd.to_datetime(df["timestamp"], errors="coerce").dt.hour
    df = df.merge(topics[["topic_id", "topic_name"]], on="topic_id", how="left")
    df["topic_name"] = df["topic_name"].fillna("UNKNOWN")
    pivot = df.pivot_table(
        index="hour", columns="topic_name", values="post_id", aggfunc="count", fill_value=0
    )
    audit_log.log("PIVOT_HOUR_TOPIC", f"shape={pivot.shape}")
    return pivot


# ---------- Custom 3-variable categorical analysis --------------------------

def categorical_three_way(users: pd.DataFrame, posts: pd.DataFrame,
                          inter: pd.DataFrame, topics: pd.DataFrame) -> pd.DataFrame:
    """account_type x moderation_level x interaction_type contingency.

    Note: bots are already excluded upstream, so account_type values here are
    {'personal', 'business'}. The table answers: for each user-type viewing
    each moderation tier, what is the distribution of engagement actions?
    """
    df = (
        inter.merge(users[["user_id", "account_type"]], on="user_id", how="inner")
        .merge(posts[["post_id", "topic_id"]], on="post_id", how="inner")
        .merge(topics[["topic_id", "moderation_level"]], on="topic_id", how="inner")
    )
    out = (
        df.groupby(["account_type", "moderation_level", "interaction_type"])
        .size()
        .reset_index(name="count")
    )
    audit_log.log("CATEGORICAL_3WAY", f"rows={len(out)}")
    return out


# ---------- Correlation viz: moderation level vs reports --------------------

def moderation_vs_reports(posts: pd.DataFrame, inter: pd.DataFrame,
                          topics: pd.DataFrame) -> tuple[pd.DataFrame, plt.Figure]:
    """Computes per-topic report counts AND report rates; plots both.

    Report rate = reports / posts for that topic (defensible normalisation;
    raw counts inflate frequent topics).
    """
    post_counts = posts.groupby("topic_id").size().rename("post_count")
    reports = inter[inter["interaction_type"] == "report"]
    rep_counts = (
        reports.merge(posts[["post_id", "topic_id"]], on="post_id", how="inner")
        .groupby("topic_id").size().rename("report_count")
    )
    summary = (
        topics.set_index("topic_id")[["topic_name", "moderation_level"]]
        .join(post_counts).join(rep_counts).fillna(0).reset_index()
    )
    summary["report_count"] = summary["report_count"].astype(int)
    summary["post_count"] = summary["post_count"].astype(int)
    summary["report_rate"] = np.where(
        summary["post_count"] > 0,
        summary["report_count"] / summary["post_count"], 0.0
    )
    order = ["low", "medium", "high"]
    summary["moderation_level"] = pd.Categorical(
        summary["moderation_level"], categories=order, ordered=True
    )

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    sns.boxplot(data=summary, x="moderation_level", y="report_count",
                ax=axes[0], hue="moderation_level", palette="rocket_r", legend=False)
    axes[0].set_title("Report count by moderation level")
    axes[0].set_ylabel("reports")
    axes[0].set_xlabel("moderation level")

    sns.boxplot(data=summary, x="moderation_level", y="report_rate",
                ax=axes[1], hue="moderation_level", palette="rocket_r", legend=False)
    axes[1].set_title("Report rate (reports / posts) by moderation level")
    axes[1].set_ylabel("reports per post")
    axes[1].set_xlabel("moderation level")
    fig.tight_layout()
    audit_log.log("CORR_MOD_REPORTS", f"topics={len(summary)}")
    return summary, fig


def heatmap_three_way(three_way: pd.DataFrame) -> plt.Figure:
    """Render the three-way categorical as a heatmap (interaction_type rows,
    account_type x moderation_level columns)."""
    pv = three_way.pivot_table(
        index="interaction_type",
        columns=["account_type", "moderation_level"],
        values="count", fill_value=0,
    ).astype(int)
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.heatmap(pv, annot=True, fmt="d", cmap="YlGnBu", ax=ax)
    ax.set_title("Interactions by account type x moderation level")
    fig.tight_layout()
    return fig
