# High-level Specification: AI Spend Anomaly Detector (FinOps)

## 1. Project Overview
The AI Spend Anomaly Detector is a real-time information processing and intelligence system designed to ingest, monitor, and synthesize AI spend data across enterprise LLM providers. It transforms a flood of raw billing and usage logs into actionable, high-signal information through an autonomous, multi-agent pipeline.

## 2. System Architecture
The platform is built on a modular, orchestrated backend with a centralized data store and an agentic intelligence layer powered by **Amazon Bedrock**.

### Ingestion Tier
- **Ingestion Agent**: Synchronizes spend logs from model providers (e.g., Bedrock, OpenAI) into a local persistence layer (**SQLite** or DuckDB).
- **Data Schema**: Records cost (USD), input/output tokens, request count, modelID, teamID, and provider metadata.

### Agentic Intelligence Tier (Orchestrated Pipeline)
1. **Detection Agent**: 
   - **Responsibility**: Statistical anomaly detection using Z-scores and variance thresholds.
   - **Hybrid Logic**: Combines fast numerical detection with an "LLM Confidence Check" to reduce false positives in high-variance dev environments.
2. **Root Cause Agent**:
   - **Responsibility**: Deep semantic analysis of anomaly periods.
   - **Forensics**: Investigates data patterns (e.g., a specific "team" suddenly increased token consumption on a high-cost model) using **Claude 3.5 Sonnet**.
   - **Outputs**: Detailed analysis of "why" the cost spike occurred.
3. **Recommendation Agent**: 
   - **Responsibility**: Optimization Strategy & Advisory.
   - **Actionable Steps**: Suggests cost-saving measures (e.g., switching to a small-form model for simple summarization, rate-limiting a runaway agent, or budget-based alerting).

### Visualization & Interaction
- **Streamlit Frontend**: Features four core interactive tabs:
  - **Overview**: KPI cards for total spend, token count, and historical daily cost trends.
  - **Anomaly Center**: A severity-ranked list of all detected anomalies with deep-dive root cause explanations.
  - **Trends Analysis**: Detailed token usage and cost-per-1K-token metrics.
  - **FinOps Copilot**: A natural language "Ask the Agent" chat interface to query project spend (e.g., "Which team spent the most on GPT-4o last week?").

## 3. Technical Stack
- **Dashboard**: **Streamlit** (UI Framework).
- **Languages**: Python (Backend/Agents).
- **AI Models**: **Claude 3.5 Sonnet** (via Amazon Bedrock).
- **Data Layer**: **SQLite** (Structured storage for spend and anomaly records).
- **Libraries**: Pandas, Plotly (Visualization), Bedrock Boto3 Client.
