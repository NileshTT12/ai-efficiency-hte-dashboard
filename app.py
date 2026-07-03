"""
AI Efficiency - HTE Dashboard
Deployed on Streamlit Community Cloud.

Data sources (in priority order):
1. Google Sheet (live data from form responses) — if configured
2. Local CSV in repo (data.csv) — fallback / historical data

New entries: https://forms.office.com/r/6dgGGgysZ6
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

# ─── Config ──────────────────────────────────────────────────────────────────
# Google Sheet public CSV export URL (set in Streamlit secrets or here)
GSHEET_CSV_URL = st.secrets.get("GSHEET_CSV_URL", "") if hasattr(st, "secrets") else ""
LOCAL_CSV = Path(__file__).parent / "data.csv"
FORM_URL = "https://forms.office.com/r/6dgGGgysZ6"

st.set_page_config(
    page_title="AI Efficiency - HTE Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main .block-container { padding-top: 1.5rem; }
    div[data-testid="stMetric"] {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 10px 15px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }
    div[data-testid="stMetric"] label { font-size: 0.85rem !important; }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] { font-size: 1.8rem !important; }
</style>
""", unsafe_allow_html=True)


# ─── Data Loading ────────────────────────────────────────────────────────────
@st.cache_data(ttl=300)  # Refresh every 5 minutes
def load_data():
    """Load data from Google Sheet (if configured) or local CSV."""
    frames = []

    # Try Google Sheet first (live data)
    if GSHEET_CSV_URL:
        try:
            gsheet_df = pd.read_csv(GSHEET_CSV_URL)
            frames.append(gsheet_df)
        except Exception:
            pass

    # Always load local CSV (historical data)
    if LOCAL_CSV.exists():
        local_df = pd.read_csv(LOCAL_CSV)
        frames.append(local_df)

    if not frames:
        st.error("No data source available.")
        st.stop()

    df = pd.concat(frames, ignore_index=True)

    # Deduplicate (in case same data is in both sources)
    dedup_cols = ["HTE Name", "Account Name", "Task Type", "AI Tool Used",
                  "Estimated Manual Time (Mins)", "Total Time Spent (Mins)"]
    existing_cols = [c for c in dedup_cols if c in df.columns]
    df = df.drop_duplicates(subset=existing_cols, keep="last")

    # Rename if needed
    if "Comments " in df.columns:
        df = df.rename(columns={"Comments ": "Comments"})

    # Drop empty rows
    df = df.dropna(subset=["HTE Name"])

    # Type conversions
    df["Week Starting"] = pd.to_datetime(df["Week Starting"], errors="coerce")
    for col in ["Estimated Manual Time (Mins)", "Total Time Spent (Mins)",
                "Estimated Time Saved (Mins)", "Efficiency Gain (%)"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Calculate time saved if missing
    mask = df["Estimated Time Saved (Mins)"].isna()
    df.loc[mask, "Estimated Time Saved (Mins)"] = (
        df.loc[mask, "Estimated Manual Time (Mins)"] - df.loc[mask, "Total Time Spent (Mins)"]
    )

    # Normalize efficiency: values > 1 are percentages, <= 1 are fractions
    df["Efficiency (Normalized)"] = df["Efficiency Gain (%)"].apply(
        lambda x: x / 100 if pd.notna(x) and x > 1 else x
    )

    df["Account Name"] = df["Account Name"].fillna("Unknown")
    df["AI Tool Used"] = df["AI Tool Used"].fillna("Unknown")

    return df


# ─── Load Data ───────────────────────────────────────────────────────────────
try:
    df = load_data()
except Exception as e:
    st.error(f"❌ Error loading data: {e}")
    st.stop()

# ─── Sidebar ─────────────────────────────────────────────────────────────────
st.sidebar.title("🎛️ Filters")
st.sidebar.markdown("---")

all_htes = sorted(df["HTE Name"].unique())
selected_htes = st.sidebar.multiselect("👤 HTE Members", all_htes, default=all_htes)

all_tools = sorted(df["AI Tool Used"].unique())
selected_tools = st.sidebar.multiselect("🛠️ AI Tools", all_tools, default=all_tools)

all_tasks = sorted(df["Task Type"].unique())
selected_tasks = st.sidebar.multiselect("📋 Task Types", all_tasks, default=all_tasks)

all_accounts = sorted(df["Account Name"].unique())
selected_accounts = st.sidebar.multiselect("🏢 Accounts", all_accounts, default=all_accounts)

# Apply filters
mask = (
    df["HTE Name"].isin(selected_htes)
    & df["AI Tool Used"].isin(selected_tools)
    & df["Task Type"].isin(selected_tasks)
    & df["Account Name"].isin(selected_accounts)
)
filtered = df[mask]

st.sidebar.markdown("---")
st.sidebar.caption(f"📊 Showing {len(filtered)} of {len(df)} entries")
if st.sidebar.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.markdown("---")
st.sidebar.markdown(f"[📝 Submit New Entry]({FORM_URL})")

# ─── Header ──────────────────────────────────────────────────────────────────
st.title("🤖 AI Efficiency - HTE Dashboard")
st.caption("Real-time insights from AI tool usage across the HTE team")
st.markdown("---")

# ─── KPI Cards ───────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)

total_time_saved = filtered["Estimated Time Saved (Mins)"].sum()
avg_efficiency = (
    filtered["Efficiency (Normalized)"].mean() * 100 if len(filtered) > 0 else 0
)
positive_entries = (filtered["Estimated Time Saved (Mins)"] > 0).sum()
negative_entries = (filtered["Estimated Time Saved (Mins)"] < 0).sum()

with col1:
    st.metric("⏱️ Total Time Saved", f"{total_time_saved:.0f} mins",
              f"{total_time_saved/60:.1f} hrs")
with col2:
    st.metric("📈 Avg Efficiency", f"{avg_efficiency:.1f}%")
with col3:
    st.metric("📝 Total Entries", f"{len(filtered)}", f"{len(all_htes)} members")
with col4:
    st.metric("✅ Positive Outcomes", f"{positive_entries}",
              f"{positive_entries/len(filtered)*100:.0f}%" if len(filtered) > 0 else "0%")
with col5:
    neg_time = filtered[filtered["Estimated Time Saved (Mins)"] < 0][
        "Estimated Time Saved (Mins)"].sum()
    st.metric("⚠️ Negative Outcomes", f"{negative_entries}", f"{neg_time:.0f} mins lost")

st.markdown("---")

# ─── Row 1: Time Saved by Member + Efficiency by Tool ────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("⏱️ Time Saved by HTE Member")
    member_stats = (
        filtered.groupby("HTE Name")
        .agg(time_saved=("Estimated Time Saved (Mins)", "sum"),
             entries=("HTE Name", "count"),
             avg_eff=("Efficiency (Normalized)", "mean"))
        .reset_index().sort_values("time_saved", ascending=True)
    )
    fig = px.bar(
        member_stats, x="time_saved", y="HTE Name", orientation="h",
        color="time_saved", color_continuous_scale="RdYlGn",
        labels={"time_saved": "Time Saved (mins)", "HTE Name": ""},
        hover_data={"entries": True, "avg_eff": ":.1%"},
    )
    fig.update_layout(height=350, showlegend=False, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("🛠️ Efficiency by AI Tool")
    tool_stats = (
        filtered.groupby("AI Tool Used")
        .agg(avg_efficiency=("Efficiency (Normalized)", "mean"),
             total_saved=("Estimated Time Saved (Mins)", "sum"),
             usage_count=("AI Tool Used", "count"))
        .reset_index().sort_values("avg_efficiency", ascending=False)
    )
    fig = px.bar(
        tool_stats, x="AI Tool Used", y="avg_efficiency",
        color="usage_count", color_continuous_scale="Viridis",
        labels={"avg_efficiency": "Avg Efficiency", "AI Tool Used": "", "usage_count": "Uses"},
        hover_data={"total_saved": True},
    )
    fig.update_layout(height=350, xaxis_tickangle=-45, coloraxis_showscale=True)
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)

# ─── Row 2: Task Type + Account ──────────────────────────────────────────────
col_left2, col_right2 = st.columns(2)

with col_left2:
    st.subheader("📋 Task Type Distribution")
    task_stats = (
        filtered.groupby("Task Type")
        .agg(count=("Task Type", "count"), total_saved=("Estimated Time Saved (Mins)", "sum"))
        .reset_index()
    )
    fig = px.pie(
        task_stats, values="count", names="Task Type", hole=0.4,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(height=380, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with col_right2:
    st.subheader("🏢 Time Saved by Account")
    account_stats = (
        filtered.groupby("Account Name")
        .agg(total_saved=("Estimated Time Saved (Mins)", "sum"),
             entries=("Account Name", "count"))
        .reset_index().sort_values("total_saved", ascending=False)
    )
    fig = px.bar(
        account_stats, x="Account Name", y="total_saved",
        color="total_saved", color_continuous_scale="Tealgrn",
        labels={"total_saved": "Time Saved (mins)", "Account Name": ""},
        hover_data={"entries": True},
    )
    fig.update_layout(height=380, xaxis_tickangle=-45, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

# ─── Row 3: Weekly Trend + Heatmap ──────────────────────────────────────────
st.markdown("---")
col_left3, col_right3 = st.columns(2)

with col_left3:
    st.subheader("📅 Weekly Trend - Time Saved")
    weekly = filtered.dropna(subset=["Week Starting"])
    if not weekly.empty:
        weekly_stats = (
            weekly.groupby("Week Starting")
            .agg(total_saved=("Estimated Time Saved (Mins)", "sum"),
                 entries=("Week Starting", "count"),
                 avg_eff=("Efficiency (Normalized)", "mean"))
            .reset_index().sort_values("Week Starting")
        )
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=weekly_stats["Week Starting"], y=weekly_stats["total_saved"],
            mode="lines+markers", name="Time Saved",
            line=dict(color="#667eea", width=3), marker=dict(size=8),
            fill="tozeroy", fillcolor="rgba(102, 126, 234, 0.1)",
        ))
        fig.update_layout(height=350, xaxis_title="Week",
                          yaxis_title="Time Saved (mins)", hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No date data available for trend chart")

with col_right3:
    st.subheader("🔥 Member × Tool Usage Heatmap")
    heatmap_data = filtered.groupby(["HTE Name", "AI Tool Used"]).size().reset_index(name="count")
    if not heatmap_data.empty:
        pivot = heatmap_data.pivot_table(
            index="HTE Name", columns="AI Tool Used", values="count", fill_value=0
        )
        fig = px.imshow(
            pivot, labels=dict(x="AI Tool", y="HTE Member", color="Usage Count"),
            color_continuous_scale="YlOrRd", aspect="auto",
        )
        fig.update_layout(height=350, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

# ─── Row 4: Member Performance Table ────────────────────────────────────────
st.markdown("---")
st.subheader("👥 Individual Member Performance")

member_detail = (
    filtered.groupby("HTE Name")
    .agg(total_entries=("HTE Name", "count"),
         total_manual_time=("Estimated Manual Time (Mins)", "sum"),
         total_actual_time=("Total Time Spent (Mins)", "sum"),
         total_time_saved=("Estimated Time Saved (Mins)", "sum"),
         avg_efficiency=("Efficiency (Normalized)", "mean"),
         tools_used=("AI Tool Used", "nunique"),
         accounts_served=("Account Name", "nunique"))
    .reset_index()
)
member_detail["avg_efficiency"] = (member_detail["avg_efficiency"] * 100).round(1)
member_detail = member_detail.rename(columns={
    "HTE Name": "Member", "total_entries": "Entries",
    "total_manual_time": "Manual Time (mins)", "total_actual_time": "Actual Time (mins)",
    "total_time_saved": "Time Saved (mins)", "avg_efficiency": "Avg Efficiency (%)",
    "tools_used": "Tools Used", "accounts_served": "Accounts",
}).sort_values("Time Saved (mins)", ascending=False)

st.dataframe(
    member_detail, use_container_width=True, hide_index=True,
    column_config={
        "Avg Efficiency (%)": st.column_config.ProgressColumn(
            "Avg Efficiency (%)", min_value=0, max_value=100, format="%.1f%%"),
        "Time Saved (mins)": st.column_config.NumberColumn(format="%d mins"),
    },
)

# ─── Raw Data Explorer ───────────────────────────────────────────────────────
st.markdown("---")
with st.expander("📄 Raw Data Explorer", expanded=False):
    display_df = filtered.copy()
    display_df["Efficiency Gain (%)"] = (display_df["Efficiency (Normalized)"] * 100).round(1)
    display_cols = [c for c in [
        "Week Starting", "HTE Name", "Account Name", "Task Type",
        "AI Tool Used", "Estimated Manual Time (Mins)",
        "Total Time Spent (Mins)", "Estimated Time Saved (Mins)",
        "Efficiency Gain (%)", "Comments",
    ] if c in display_df.columns]
    st.dataframe(display_df[display_cols], use_container_width=True, hide_index=True)

# ─── Footer ──────────────────────────────────────────────────────────────────
st.markdown("---")
col_f1, col_f2 = st.columns([3, 1])
with col_f1:
    st.caption(
        f"Last loaded: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Auto-refreshes every 5 min"
    )
with col_f2:
    st.markdown(f"[📝 Submit Entry]({FORM_URL})")
