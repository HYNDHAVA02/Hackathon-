[Root](../CLAUDE.md) > **agents**

# agents/ — Agentic Pipeline Module

## Module Responsibility

Houses the four specialised agents that form the anomaly-detection pipeline. Each agent has exactly one public entry-point method and a single, focused responsibility. Agents communicate by passing plain Python dicts; no shared mutable state exists between them.

---

## Agent Inventory

| File | Class | Entry Point | Responsibility |
|------|-------|-------------|----------------|
| `ingestion_agent.py` | `IngestionAgent` | `ingest_csv / ingest_json / ingest_dataframe` | Normalise raw spend data and write to SQLite |
| `detection_agent.py` | `DetectionAgent` | `detect(days)` | Z-score + IQR statistical pass, then LLM confirmation |
| `root_cause_agent.py` | `RootCauseAgent` | `analyse(anomalies)` | Enrich each anomaly dict with `root_cause`, `evidence`, `category` |
| `recommendation_agent.py` | `RecommendationAgent` | `recommend(anomalies)` | Add `recommendation`, `priority`, `estimated_saving`; persist to DB |

---

## Pipeline Flow

```
orchestrator.run_pipeline(days)
    |
    +-- DetectionAgent().detect(days)        -> list[dict]  (confirmed anomalies)
    |
    +-- RootCauseAgent().analyse(anomalies)  -> list[dict]  (+ root_cause fields)
    |
    +-- RecommendationAgent().recommend(...) -> list[dict]  (+ rec fields, persisted)
```

The `IngestionAgent` is called separately (from the Streamlit sidebar or directly) before the pipeline runs.

---

## Agent 1 — IngestionAgent (`ingestion_agent.py`)

**Inputs:** CSV string, JSON array string, or `pd.DataFrame`

**Processing steps:**
1. Rename columns using `COLUMN_ALIASES` map (handles provider-specific column names such as `prompt_tokens` → `input_tokens`, `department` → `team`, etc.)
2. Validate that `{timestamp, provider, model}` are present; parse and normalise timestamps to ISO-8601 UTC.
3. Lowercase and strip `provider` values.
4. Compute `cost_usd` from token counts using `COST_PER_1K_TOKENS` rates in `config.py` when cost is missing or zero.
5. Select canonical output columns: `[timestamp, provider, model, team, use_case, input_tokens, output_tokens, cost_usd, request_id]`.
6. Append to `spend_logs` table via `pandas.DataFrame.to_sql`.

**Output:** Number of rows inserted (int).

**Error conditions:** Raises `ValueError` if required columns are missing after aliasing.

---

## Agent 2 — DetectionAgent (`detection_agent.py`)

**Inputs:** `days` (int) — look-back window

**Pass 1 — Statistical:**
- Aggregates `spend_logs` into daily `(date, provider, model, team)` groups.
- Skips groups with fewer than `MIN_DATA_POINTS` (default 5) rows.
- Flags each of three metrics (`total_cost`, `total_tokens`, `request_count`) using:
  - Z-score > `ZSCORE_THRESHOLD` (default 2.5), OR
  - Value > Q3 + `IQR_MULTIPLIER` (default 1.5) * IQR
- Severity mapping: `|z| >= 4` → critical, `>= 3` → high, `>= 2.5` → medium, else low.

**Pass 2 — LLM review:**
- Sends up to 15 candidates to Claude via `call_claude()`.
- Prompt requests a JSON array with `confirmed: true/false` and `confidence`.
- Only `confirmed: true` items are returned.
- Falls back to the full statistical list on any exception.

**Output:** `list[dict]` with keys: `period, provider, model, team, metric, actual_value, expected_value, z_score, severity`.

---

## Agent 3 — RootCauseAgent (`root_cause_agent.py`)

**Inputs:** `list[dict]` of confirmed anomalies from DetectionAgent

**Processing:** For each anomaly:
1. Fetches 14 days of `spend_logs` for the matching `(provider, model, team)` and builds a daily cost summary string.
2. Calls Claude with a FinOps system prompt and the anomaly + historical context.
3. Parses JSON response with keys: `root_cause`, `evidence`, `category`.

**Category vocabulary:** `model_misuse | volume_spike | pricing_change | runaway_job | new_integration | unknown`

**Fallback on error:** Sets `root_cause = "Analysis unavailable."`, `category = "unknown"`.

**Output:** Original anomaly dicts enriched with `root_cause`, `evidence`, `category`.

---

## Agent 4 — RecommendationAgent (`recommendation_agent.py`)

**Inputs:** Enriched anomaly list from RootCauseAgent

**Processing:** For each anomaly:
1. Looks up a category hint from `CATEGORY_HINTS` dict to steer Claude toward relevant recommendations.
2. Calls Claude (max 300 tokens) requesting JSON with `recommendation`, `priority`, `estimated_saving`.
3. Persists the full anomaly record to the `anomalies` table via `utils.database.insert_anomaly`.

**Priority vocabulary:** `immediate | this-week | backlog`

**Fallback on error:** Returns generic "Unable to generate recommendation." with `priority = "backlog"`.

**Output:** Final enriched anomaly list; side-effect: DB insert per anomaly.

---

## Key Dependencies

| Dependency | Source |
|-----------|--------|
| `config.ZSCORE_THRESHOLD`, `IQR_MULTIPLIER`, `MIN_DATA_POINTS` | `config.py` |
| `config.COST_PER_1K_TOKENS` | `config.py` |
| `utils.bedrock_client.call_claude` | `utils/bedrock_client.py` |
| `utils.database.*` | `utils/database.py` |
| `pandas`, `numpy` | `requirements.txt` |

---

## Testing and Quality

No automated tests exist. Recommended unit test targets:

- `IngestionAgent._compute_cost` — verify cost calculation for each model in `COST_PER_1K_TOKENS`.
- `IngestionAgent._rename_columns` — verify all `COLUMN_ALIASES` entries.
- `DetectionAgent._flag_anomalies` — supply a known series with a deliberate outlier and assert it is flagged.
- `DetectionAgent._severity` — boundary value tests at z=2.5, 3.0, 4.0.
- `RootCauseAgent._call_claude` — mock `call_claude` to return malformed JSON; verify fallback dict is returned.

---

## Common Issues / FAQ

**Q: DetectionAgent returns an empty list even though data exists.**
A: Check that there are at least `MIN_DATA_POINTS` (5) rows per `(provider, model, team)` group. Run `generate_spend_logs(days=45)` for sufficient data.

**Q: LLM review pass always falls back to statistical results.**
A: Verify AWS credentials and Bedrock region. Run `aws bedrock list-foundation-models --region us-east-1 --profile eesfinopsnonprod` to confirm access.

**Q: IngestionAgent raises `ValueError: missing required columns`.**
A: Check that your CSV/JSON contains at least `timestamp`, `provider`, and `model` columns (or their known aliases listed in `COLUMN_ALIASES`).

---

## Related Files

- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/agents/ingestion_agent.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/agents/detection_agent.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/agents/root_cause_agent.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/agents/recommendation_agent.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/orchestrator.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/config.py`

---

## Changelog

| Date | Change |
|------|--------|
| 2026-03-31 | Initial CLAUDE.md generated by architect scan |
