"""
app.py — Streamlit dashboard for AI Spend Anomaly Detector.

Run:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

from utils.database import init_db, fetch_spend_df, fetch_anomalies_df
from utils.data_generator import generate_spend_logs
from orchestrator import run_pipeline

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title = "AI Spend Anomaly Detector",
    page_icon  = "🔍",
    layout     = "wide",
)

init_db()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🔍 AI Spend Anomaly Detector")
    st.caption("Agentic AI • FinOps Hackathon")
    st.divider()

    st.success("Using Amazon Bedrock (IAM credentials)")

    st.divider()
    days_window = st.slider("Analysis window (days)", 7, 90, 30)

    st.divider()
    st.subheader("Demo data")
    if st.button("🎲 Generate synthetic data", use_container_width=True):
        with st.spinner("Generating 45 days of synthetic spend..."):
            generate_spend_logs(days=45)
        st.success("Demo data loaded!")

    st.divider()
    st.subheader("Run pipeline")
    if st.button("🚀 Detect anomalies", type="primary", use_container_width=True):
        with st.spinner("Running agentic pipeline..."):
            results = run_pipeline(days=days_window)
        if results:
            st.success(f"Found {len(results)} anomaly/anomalies!")
        else:
            st.info("No anomalies detected.")

    st.divider()
    st.caption("Agents used:")
    st.caption("① Ingestion  ② Detection")
    st.caption("③ Root Cause  ④ Recommendation")

# ---------------------------------------------------------------------------
# Main area — tabs
# ---------------------------------------------------------------------------
tab_overview, tab_anomalies, tab_trends, tab_chat = st.tabs([
    "📊 Overview", "🚨 Anomalies", "📈 Trends", "💬 Ask the Agent"
])

# ── Tab 1: Overview ──────────────────────────────────────────────────────────
with tab_overview:
    df = fetch_spend_df(days=days_window)

    if df.empty:
        st.info("No spend data yet. Click **Generate synthetic data** in the sidebar.")
    else:
        # KPI row
        total_cost  = df["cost_usd"].sum()
        total_tok   = (df["input_tokens"] + df["output_tokens"]).sum()
        n_anomalies = len(fetch_anomalies_df(limit=1000))

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total spend",     f"${total_cost:,.2f}")
        k2.metric("Total tokens",    f"{total_tok:,.0f}")
        k3.metric("Requests",        f"{len(df):,}")
        k4.metric("Anomalies found", n_anomalies, delta=None)

        st.divider()

        col_a, col_b = st.columns(2)

        with col_a:
            st.subheader("Daily spend")
            df["date"] = pd.to_datetime(df["timestamp"]).dt.date
            daily = df.groupby(["date", "provider"])["cost_usd"].sum().reset_index()
            fig = px.area(
                daily, x="date", y="cost_usd", color="provider",
                labels={"cost_usd": "Cost (USD)", "date": ""},
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig.update_layout(margin=dict(t=10, b=0), height=280)
            st.plotly_chart(fig, use_container_width=True)

        with col_b:
            st.subheader("Spend by team")
            by_team = df.groupby("team")["cost_usd"].sum().reset_index()
            fig2 = px.pie(
                by_team, values="cost_usd", names="team",
                color_discrete_sequence=px.colors.qualitative.Pastel,
                hole=0.4,
            )
            fig2.update_layout(margin=dict(t=10, b=0), height=280)
            st.plotly_chart(fig2, use_container_width=True)

        st.subheader("Cost by model")
        by_model = df.groupby("model")["cost_usd"].sum().sort_values(ascending=True).reset_index()
        fig3 = px.bar(
            by_model, x="cost_usd", y="model", orientation="h",
            labels={"cost_usd": "Cost (USD)", "model": ""},
            color="cost_usd",
            color_continuous_scale="Blues",
        )
        fig3.update_layout(margin=dict(t=10, b=0), height=300, coloraxis_showscale=False)
        st.plotly_chart(fig3, use_container_width=True)

# ── Tab 2: Anomalies ──────────────────────────────────────────────────────────
with tab_anomalies:
    adf = fetch_anomalies_df(limit=200)

    if adf.empty:
        st.info("No anomalies recorded yet. Run the pipeline from the sidebar.")
    else:
        sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        adf["sev_order"] = adf["severity"].map(sev_order).fillna(4)
        adf = adf.sort_values("sev_order")

        # Severity filter
        sev_filter = st.multiselect(
            "Filter by severity",
            ["critical", "high", "medium", "low"],
            default=["critical", "high", "medium", "low"],
        )
        filtered = adf[adf["severity"].isin(sev_filter)]

        for _, row in filtered.iterrows():
            sev  = row.get("severity", "low")
            icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}.get(sev, "⚪")
            with st.expander(
                f"{icon} {sev.upper()} — {row.get('period', '')} | "
                f"{row.get('provider', '')}/{row.get('model', '')} | "
                f"team: {row.get('team', '')}"
            ):
                c1, c2, c3 = st.columns(3)
                c1.metric("Actual",   f"{row.get('actual_value', 0):.4f}")
                c2.metric("Expected", f"{row.get('expected_value', 0):.4f}")
                c3.metric("Z-score",  f"{row.get('z_score', 0):.2f}")

                st.markdown(f"**Metric:** `{row.get('metric', '')}`")
                st.markdown(f"**Root cause:** {row.get('root_cause', 'N/A')}")
                st.markdown(f"**Recommendation:** {row.get('recommendation', 'N/A')}")

# ── Tab 3: Trends ──────────────────────────────────────────────────────────
with tab_trends:
    df = fetch_spend_df(days=days_window)
    if df.empty:
        st.info("No data yet.")
    else:
        df["date"] = pd.to_datetime(df["timestamp"]).dt.date
        df["total_tokens"] = df["input_tokens"] + df["output_tokens"]

        st.subheader("Daily token usage by provider")
        tok_daily = df.groupby(["date", "provider"])["total_tokens"].sum().reset_index()
        fig4 = px.line(
            tok_daily, x="date", y="total_tokens", color="provider",
            labels={"total_tokens": "Tokens", "date": ""},
            markers=True,
        )
        fig4.update_layout(height=300, margin=dict(t=10, b=0))
        st.plotly_chart(fig4, use_container_width=True)

        st.subheader("Cost per 1K tokens over time")
        df["cost_per_1k"] = (df["cost_usd"] / (df["total_tokens"] / 1000)).replace([float("inf")], 0)
        cpt = df.groupby("date")["cost_per_1k"].mean().reset_index()
        fig5 = px.line(cpt, x="date", y="cost_per_1k", labels={"cost_per_1k": "$/1K tokens", "date": ""})
        fig5.update_layout(height=250, margin=dict(t=10, b=0))
        st.plotly_chart(fig5, use_container_width=True)

# ── Tab 4: Chat with the Agent ─────────────────────────────────────────────
with tab_chat:
    st.subheader("💬 Ask the FinOps Agent")
    st.caption("Ask questions about your AI spend in natural language.")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("e.g. Which team spent the most on GPT-4o last week?"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    from utils.bedrock_client import call_claude

                    # Build context from DB
                    df_ctx  = fetch_spend_df(days=30)
                    adf_ctx = fetch_anomalies_df(limit=10)
                    context = ""
                    if not df_ctx.empty:
                        df_ctx["date"] = pd.to_datetime(df_ctx["timestamp"]).dt.date
                        summary = df_ctx.groupby(["provider", "model", "team"])["cost_usd"].sum().reset_index()
                        context += f"Spend summary (last 30 days):\n{summary.to_string(index=False)}\n\n"
                    if not adf_ctx.empty:
                        context += f"Recent anomalies:\n{adf_ctx[['period','provider','model','team','severity','root_cause']].to_string(index=False)}"

                    answer = call_claude(
                        prompt     = prompt,
                        system     = f"You are an AI FinOps analyst. Use this data context to answer questions:\n{context}",
                        max_tokens = 500,
                    )
                except Exception as e:
                    answer = f"Agent error: {e}. Check your API key in the sidebar."

            st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
