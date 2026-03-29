# AI Spend Anomaly Detector

> FinOps Hackathon Project — Agentic AI for LLM cost optimisation

Detects unusual spikes in AI token spend across teams and providers using a
**4-agent agentic pipeline** powered by Claude. Presents findings in a
real-time Streamlit dashboard with a built-in FinOps chat assistant.

---

## Architecture

```
Data sources (CSV / API logs)
        ↓
① Ingestion Agent      — normalise + store in SQLite
        ↓
② Detection Agent      — Z-score + IQR stats → LLM confirmation
        ↓
③ Root Cause Agent     — Claude explains each anomaly
        ↓
④ Recommendation Agent — actionable fixes + priority + saves to DB
        ↓
Streamlit Dashboard    — charts, alerts, chat UI
```

---

## Free tools used

| Tool | Purpose | Free tier |
|---|---|---|
| Anthropic Claude API | LLM backbone for all 3 AI agents | Free tier / $5 credit |
| Streamlit | Dashboard UI | Free (open source) |
| SQLite | Local data store | Built into Python |
| Plotly | Interactive charts | Free (open source) |
| Pandas / NumPy | Statistical detection | Free (open source) |

---

## Quick start

```bash
# 1. Clone and install
pip install -r requirements.txt

# 2. Set your API key
cp .env.example .env
# Edit .env and add your Anthropic API key

# 3. Generate demo data
python orchestrator.py --seed

# 4. Run the pipeline
python orchestrator.py --days 30

# 5. Launch dashboard
streamlit run app.py
```

---

## Project structure

```
ai_anomaly_detector/
├── app.py                          # Streamlit dashboard
├── orchestrator.py                 # Pipeline wiring all 4 agents
├── config.py                       # Thresholds, model names, cost rates
├── requirements.txt
├── .env.example
├── agents/
│   ├── ingestion_agent.py          # Agent 1 — normalise + store data
│   ├── detection_agent.py          # Agent 2 — stats + LLM anomaly check
│   ├── root_cause_agent.py         # Agent 3 — Claude explains anomaly
│   └── recommendation_agent.py     # Agent 4 — fixes + persists to DB
├── utils/
│   ├── database.py                 # SQLite schema + query helpers
│   └── data_generator.py           # Synthetic demo data generator
└── data/
    └── spend.db                    # Auto-created SQLite database
```

---

## How the agentic AI works

Each agent is a focused Claude call with a specific system prompt and context:

**Detection Agent** runs statistical analysis first (Z-score > 2.5 or IQR outlier),
then asks Claude to confirm which flagged items are genuinely anomalous — reducing
false positives.

**Root Cause Agent** receives the anomaly details plus 14 days of historical data
for the affected provider/model/team, and asks Claude to identify the most likely
cause (volume spike, model misuse, runaway job, etc.).

**Recommendation Agent** takes the root cause and generates a specific, prioritised
fix with an estimated cost saving.

---

## Hackathon talking points

- **Agentic design**: each agent has a single responsibility and a focused prompt
- **Statistical + AI hybrid**: not just vibes — grounded in Z-score/IQR maths
- **Extensible**: swap SQLite for Postgres, add Slack alerts, connect real API logs
- **Real FinOps value**: identifies cost spikes before the monthly invoice arrives
