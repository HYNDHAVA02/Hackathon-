[Root](../CLAUDE.md) > **utils**

# utils/ — Shared Utilities Module

## Module Responsibility

Provides three cross-cutting utility modules used by all agents and the Streamlit dashboard: a Bedrock LLM client wrapper, SQLite database helpers, and a synthetic data generator for demos. No business logic lives here — only I/O and infrastructure plumbing.

---

## File Inventory

| File | Responsibility |
|------|----------------|
| `bedrock_client.py` | Singleton boto3 Bedrock runtime client; `call_claude()` function |
| `database.py` | SQLite schema creation, query helpers, insert helper |
| `data_generator.py` | Generates realistic synthetic spend logs with deliberate anomaly spikes |

---

## bedrock_client.py

### Purpose
Single point of contact for all LLM calls in the project. Wraps the boto3 `bedrock-runtime` `invoke_model` call behind a `call_claude()` function that mirrors the Anthropic SDK's `messages.create()` interface.

### Key function

```python
call_claude(
    prompt: str,
    system: str = "",
    max_tokens: int = 1000,
    model_id: str = None,   # defaults to BEDROCK_MODEL_ID from config.py
) -> str
```

Returns the assistant reply as a plain string. Raises `RuntimeError` on Bedrock failure.

### Bedrock model IDs in use

| Alias | Bedrock Model ID |
|-------|-----------------|
| claude-3-haiku (default) | `anthropic.claude-3-haiku-20240307-v1:0` |
| claude-3-5-sonnet | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| claude-3-opus | `anthropic.claude-3-opus-20240229-v1:0` |

### Client lifecycle
- Uses a module-level `_bedrock_client` singleton (lazy init on first call).
- Session is constructed with `boto3.Session(profile_name=AWS_PROFILE)` — no API key required.

### Request body format
```json
{
  "anthropic_version": "bedrock-2023-05-31",
  "max_tokens": <int>,
  "messages": [{"role": "user", "content": "<prompt>"}],
  "system": "<optional system prompt>"
}
```

---

## database.py

### Purpose
Manages the SQLite database lifecycle and exposes a minimal query surface. All schema definitions live here.

### Functions

| Function | Signature | Description |
|----------|-----------|-------------|
| `get_connection` | `() -> sqlite3.Connection` | Opens (and creates if needed) the SQLite file at `DB_PATH`. Creates the `data/` directory automatically. |
| `init_db` | `() -> None` | Creates `spend_logs` and `anomalies` tables plus three indexes if they do not exist. Safe to call repeatedly (idempotent). |
| `fetch_spend_df` | `(days: int = 30) -> pd.DataFrame` | Returns all `spend_logs` rows within the last N days, ordered by timestamp ASC. |
| `fetch_anomalies_df` | `(limit: int = 100) -> pd.DataFrame` | Returns the most recent N anomaly records, ordered by `detected_at` DESC. |
| `insert_anomaly` | `(record: dict) -> None` | Inserts a single anomaly record; column set is inferred from the dict keys. |

### Schema summary

**spend_logs:** `id, timestamp, provider, model, team, use_case, input_tokens, output_tokens, cost_usd, request_id, created_at`
Indexes on: `timestamp`, `provider`, `team`

**anomalies:** `id, detected_at, period, provider, model, team, metric, actual_value, expected_value, z_score, severity, root_cause, recommendation`

---

## data_generator.py

### Purpose
Generates deterministic synthetic spend logs for demos and pipeline testing. Injects two deliberate anomaly spikes (3x–5x normal volume) on day-3-ago and day-10-ago to guarantee the detection pipeline has something to find.

### Key function

```python
generate_spend_logs(
    days: int = 45,
    records_per_day: int = 80,
    seed: int = 42,
) -> pd.DataFrame
```

- Seeds both `random` and `numpy.random` for reproducibility.
- Clears existing `spend_logs` before inserting (demo reset behaviour).
- Token counts drawn from log-normal distributions (mean=7/σ=1 for input, mean=6/σ=0.8 for output).
- Providers: `openai`, `anthropic`, `bedrock`
- Teams: `data-science`, `product`, `engineering`, `marketing`, `support`
- Use cases: `summarisation`, `code-assist`, `chatbot`, `report-gen`, `search`

### Running standalone

```bash
python utils/data_generator.py
```

Or from the orchestrator:

```bash
python orchestrator.py --seed
```

---

## Key Dependencies

| Dependency | Used by |
|-----------|---------|
| `boto3` | `bedrock_client.py` |
| `sqlite3` (stdlib) | `database.py` |
| `pandas` | `database.py`, `data_generator.py` |
| `numpy` | `data_generator.py` |
| `config.BEDROCK_REGION`, `BEDROCK_MODEL_ID`, `AWS_PROFILE` | `bedrock_client.py` |
| `config.DB_PATH` | `database.py`, `data_generator.py` |

---

## Testing and Quality

No automated tests. Recommended unit test targets:

- `get_connection()` — assert the `data/` directory is created when it does not exist.
- `init_db()` — verify tables and indexes exist after a fresh call on an empty DB.
- `fetch_spend_df()` — assert row count is zero for a range with no data; assert correct filtering when data exists.
- `call_claude()` — mock `boto3.Session` to return a fixture response; verify the plain text is extracted correctly; verify `RuntimeError` is raised on boto3 exception.
- `generate_spend_logs()` — verify spike days (offset 3 and 10) have significantly higher row counts than normal days.

---

## Common Issues / FAQ

**Q: `call_claude` raises `RuntimeError: Bedrock call failed`.**
A: Check `AWS_PROFILE` in `.env` matches an AWS CLI named profile with Bedrock permissions. Verify the model ID is available in your region with `aws bedrock list-foundation-models`.

**Q: `get_connection` raises `OperationalError: unable to open database file`.**
A: The `data/` directory cannot be created (permissions issue). Verify the working directory is the project root when running scripts.

**Q: `generate_spend_logs` deletes my real data.**
A: By design for demo use — it executes `DELETE FROM spend_logs` before inserting. Do not run on a database containing real production data.

---

## Related Files

- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/utils/bedrock_client.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/utils/database.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/utils/data_generator.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/config.py`
- `C:/Users/hyndh/OneDrive/Desktop/files_aws_anthropic/data/spend.db`

---

## Changelog

| Date | Change |
|------|--------|
| 2026-03-31 | Initial CLAUDE.md generated by architect scan |
