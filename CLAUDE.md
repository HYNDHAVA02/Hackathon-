# AI Spend Anomaly Detector — Root CLAUDE.md

## Project Vision

An agentic AI FinOps platform that monitors, analyses, and optimises AI infrastructure costs in real time. Enterprises adopting generative AI face unpredictable "AI Spend Leakage" driven by token surges, inefficient model selection, and runaway agentic loops. This project addresses that by running a specialised multi-agent pipeline — combining statistical detection with LLM reasoning — and presenting findings in a Streamlit dashboard with a natural language chat interface.

Built as a FinOps Hackathon project; powered by Amazon Bedrock (Claude via IAM credentials, no API key needed locally).

---

## Architecture Overview

```
Raw spend data (CSV / JSON / synthetic generator)
        |
        v
[agents/ingestion_agent.py]   -- normalise columns, compute cost, persist to SQLite
        |
        v
[agents/detection_agent.py]   -- Pass 1: Z-score + IQR stats
                               -- Pass 2: Claude LLM confirmation (reduces false positives)
        |
        v
[agents/root_cause_agent.py]  -- Claude 3 Haiku explains WHY the anomaly occurred
        |
        v
[agents/recommendation_agent.py] -- Claude generates prioritised fix + estimated saving
        |                          -- persists full anomaly record to SQLite
        v
[app.py — Streamlit Dashboard]
  Tab 1: Overview        (KPI cards, daily spend area chart, team pie, model bar)
  Tab 2: Anomalies       (severity-ranked list with root cause & recommendation)
  Tab 3: Trends          (daily token usage, cost per 1K tokens)
  Tab 4: Ask the Agent   (FinOps chat backed by call_claude + live DB context)
```

---

## Module Structure

```mermaid
graph TD
    A["(root) files_aws_anthropic"] --> B["agents"];
    A --> C["utils"];
    A --> D["data"];

    B --> B1["ingestion_agent.py"];
    B --> B2["detection_agent.py"];
    B --> B3["root_cause_agent.py"];
    B --> B4["recommendation_agent.py"];

    C --> C1["bedrock_client.py"];
    C --> C2["database.py"];
    C --> C3["data_generator.py"];

    D --> D1["spend.db (SQLite)"];

    click B "./agents/CLAUDE.md" "View agents module docs"
    click C "./utils/CLAUDE.md" "View utils module docs"
```

---

## Module Index

| Module | Path | Language | Responsibility |
|--------|------|----------|----------------|
| Agents | `agents/` | Python | Four-agent pipeline: ingestion, detection, root cause, recommendation |
| Utils | `utils/` | Python | Bedrock client wrapper, SQLite helpers, synthetic data generator |
| Data | `data/` | SQLite | Persistent store for spend logs and anomaly records |
| Dashboard | `app.py` | Python/Streamlit | Four-tab interactive UI |
| Orchestrator | `orchestrator.py` | Python | Wires agents 2-4 into a single callable pipeline |
| Config | `config.py` | Python | All thresholds, model IDs, cost rates, DB path |

---

## Running and Development

### Prerequisites

- Python 3.10+
- AWS CLI configured with a profile that has Bedrock `InvokeModel` permissions
- `.env` file (copy from `.env.example`; only `AWS_PROFILE` and `BEDROCK_REGION` are required for Bedrock)

### Install

```bash
pip install -r requirements.txt
```

### Key environment variables (`.env`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `AWS_PROFILE` | `eesfinopsnonprod` | AWS CLI named profile for Bedrock IAM auth |
| `BEDROCK_REGION` | `us-east-1` | AWS region for Bedrock runtime |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-haiku-20240307-v1:0` | Claude model on Bedrock |
| `DB_PATH` | `data/spend.db` | SQLite file path |
| `ANTHROPIC_API_KEY` | _(empty)_ | Not used with Bedrock; kept for legacy reference |

### Seed demo data

```bash
python orchestrator.py --seed
```

Generates 45 days of synthetic spend with deliberate anomaly spikes on day-3 and day-10 ago.

### Run the detection pipeline (CLI)

```bash
python orchestrator.py --days 30
# or with JSON output:
python orchestrator.py --days 30 --json
```

### Launch dashboard

```bash
streamlit run app.py
```

---

## Anomaly Detection Strategy

Detection uses a **two-pass hybrid** approach:

1. **Statistical pass** — For each `(provider, model, team)` group with >= 5 data points, flags any daily metric (`total_cost`, `total_tokens`, `request_count`) that breaches:
   - Z-score > 2.5 (configurable via `ZSCORE_THRESHOLD`), OR
   - Value > Q3 + 1.5 * IQR (configurable via `IQR_MULTIPLIER`)

2. **LLM confirmation pass** — Sends up to 15 candidates to Claude with a structured prompt; Claude returns a JSON array where `confirmed: true/false`. Falls back to statistical results if the LLM call fails.

Severity thresholds: `|z| >= 4` → critical, `>= 3` → high, `>= 2.5` → medium.

---

## Data Model

**`spend_logs` table**

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | Auto-increment |
| timestamp | TEXT | ISO-8601 UTC |
| provider | TEXT | `openai`, `anthropic`, `bedrock`, `azure_openai`, `cohere` |
| model | TEXT | e.g. `gpt-4o`, `claude-3-haiku` |
| team | TEXT | Organisational team name |
| use_case | TEXT | e.g. `summarisation`, `code-assist` |
| input_tokens | INTEGER | |
| output_tokens | INTEGER | |
| cost_usd | REAL | Computed from token counts when not provided |
| request_id | TEXT | |

**`anomalies` table**

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| detected_at | TEXT | Auto datetime |
| period | TEXT | Date string of the anomalous day |
| provider / model / team / metric | TEXT | Grouping keys |
| actual_value / expected_value | REAL | |
| z_score | REAL | |
| severity | TEXT | `critical`, `high`, `medium`, `low` |
| root_cause | TEXT | Claude-generated explanation |
| recommendation | TEXT | Claude-generated fix |

---

## Test Strategy

No automated test suite is present in this repository. The project relies on:

- **Synthetic data generation** (`utils/data_generator.py`) with a deterministic seed (`seed=42`) and deliberate spike injection on day-3 and day-10 for manual pipeline validation.
- **CLI smoke test**: `python orchestrator.py --seed --days 30 --json` exercises the full pipeline end-to-end.

Recommended additions: `pytest` unit tests for `IngestionAgent._compute_cost`, `DetectionAgent._flag_anomalies`, and `database.py` helpers.

---

## Coding Conventions

- Python 3.10+; type hints on public method signatures.
- Each agent is a class with a single public entry-point method (`ingest_*`, `detect`, `analyse`, `recommend`).
- All LLM calls route through `utils/bedrock_client.call_claude()` — never call Bedrock directly from agents.
- All configuration (thresholds, model IDs, cost rates) lives in `config.py` only.
- Agents log with `logging.getLogger(__name__)`; no `print()` in agent/utils code.
- LLM responses that fail JSON parsing must fall back gracefully (never raise to caller).

---

## AI Usage Guidelines

- The Bedrock client (`utils/bedrock_client.py`) is the single point of contact for all LLM calls. Change model or region by editing `config.py` or `.env` only.
- All agent prompts request **raw JSON only** (`Return ONLY valid JSON, no markdown`). Parsers use `json.loads(text.strip())` with a try/except fallback.
- The chat tab in `app.py` calls `call_claude` directly with a DB-derived context string — keep `max_tokens` at 500 or below to control cost.
- Default model is `claude-3-haiku` (low cost, fast). Swap to `claude-3-5-sonnet` in `.env` for higher reasoning quality on root cause and recommendations.

---

## Changelog

| Date | Change |
|------|--------|
| 2026-03-31 | Initial CLAUDE.md generated by architect scan |
