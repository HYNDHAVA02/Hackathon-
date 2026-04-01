# 📋 Implementation Plan: Project-Wide Improvement

> Creation Date: 2026-03-31
> Requirement: Comprehensively evaluate the current state of the AI Spend Anomaly Detector and produce a prioritized improvement roadmap.

---

## Task Type
- [x] Full Stack (Parallel Frontend + Backend)

---

## Technical Solution

Based on analysis from Codex (Backend Security/Architecture/Performance) and Gemini (UX/Detection Algorithms/Extensible Architecture), implementation will be staged from P0 to P2.

**No Tech Stack Changes**: Streamlit + SQLite + AWS Bedrock + Python.

---

## Implementation Steps

### 🔴 Phase A — P0: Data Integrity & Security (Priority Fixes)

#### A1. Fix SQL Injection Risk in `insert_anomaly()`
**File:** `utils/database.py:78-82`
**Issue:** Column names are dynamically concatenated from dict keys without whitelist filtering.
**Solution:**
```python
ANOMALY_COLUMNS = frozenset({
    "period","provider","model","team","metric",
    "actual_value","expected_value","z_score","severity",
    "root_cause","recommendation"
})

def insert_anomaly(record: dict):
    safe = {k: v for k, v in record.items() if k in ANOMALY_COLUMNS}
    cols = ", ".join(safe.keys())
    placeholders = ", ".join(f":{k}" for k in safe.keys())
    with get_connection() as conn:
        conn.execute(f"INSERT INTO anomalies ({cols}) VALUES ({placeholders})", safe)
```

#### A2. Add Anomaly Deduplication (Prevent duplicate records from repeated runs)
**File:** `utils/database.py` — `init_db()` + `insert_anomaly()`
**Solution:**
```sql
-- Add in init_db()
ALTER TABLE anomalies ADD COLUMN fingerprint TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_anomaly_fingerprint ON anomalies(fingerprint);
```
```python
# Generate fingerprint in recommendation_agent._persist()
import hashlib
fp = hashlib.md5(f"{period}|{provider}|{model}|{team}|{metric}".encode()).hexdigest()
record["fingerprint"] = fp
# Change insert_anomaly to INSERT OR IGNORE (or ON CONFLICT DO UPDATE)
conn.execute("INSERT OR IGNORE INTO anomalies ...")
```

#### A3. Fix Token Aggregation Bug
**File:** `agents/detection_agent.py:62-68`
**Issue:** `total_tokens` only counts `input_tokens`, missing `output_tokens`.
**Solution:**
```python
daily = df.groupby(...).agg(
    total_cost   = ("cost_usd",     "sum"),
    total_tokens = pd.NamedAgg(aggfunc=lambda x: (
        df.loc[x.index, "input_tokens"] + df.loc[x.index, "output_tokens"]
    ).sum()),  # Or create column first: df["total_tokens"] = df["input_tokens"] + df["output_tokens"]
    request_count = ("id", "count"),
)
```
Simpler approach: Add `df["total_tokens"] = df["input_tokens"] + df["output_tokens"]` before `_aggregate_daily`.

---

### 🟠 Phase B — P1: Reliability & Performance

#### B1. Add Retry/Backoff to Bedrock Client
**File:** `utils/bedrock_client.py:38-83`
**Solution:**
```python
import time, random

def call_claude(prompt, system="", max_tokens=1000, model_id=None, max_attempts=3):
    for attempt in range(max_attempts):
        try:
            response = client.invoke_model(...)
            return result["content"][0]["text"]
        except client.exceptions.ThrottlingException as e:
            if attempt == max_attempts - 1:
                raise RuntimeError(f"Bedrock throttled after {max_attempts} attempts") from e
            sleep_time = (2 ** attempt) + random.uniform(0, 1)
            time.sleep(sleep_time)
        except Exception as e:
            raise RuntimeError(f"Bedrock call failed: {e}") from e
```

#### B2. RootCauseAgent — Reduce Redundant DB Queries
**File:** `agents/root_cause_agent.py:35-45`
**Issue:** `analyse()` calls `fetch_spend_df(days=14)` for every single anomaly. N anomalies = N DB queries.
**Solution:** Fetch data once at the top of `analyse()` and pass it to `_build_context()`.
```python
def analyse(self, anomalies):
    df_history = fetch_spend_df(days=14)  # Once
    enriched = []
    for anomaly in anomalies:
        context = self._build_context(anomaly, df_history)  # Reuse
        ...
    return enriched
```

#### B3. Fix Streamlit Double Data Fetch + Add Caching
**File:** `app.py:72, 164`
**Solution:**
```python
@st.cache_data(ttl=60)
def load_spend(days: int) -> pd.DataFrame:
    return fetch_spend_df(days=days)

@st.cache_data(ttl=60)
def load_anomalies(limit: int = 200) -> pd.DataFrame:
    return fetch_anomalies_df(limit=limit)

# At the top of app.py, after init_db:
df = load_spend(days_window)      # Shared df across all tabs
adf = load_anomalies()
```

#### B4. Move `init_db()` Out of Module Top Level
**File:** `app.py:26`
**Solution:** Wrap with `st.cache_resource` so it only runs once.
```python
@st.cache_resource
def _ensure_db():
    init_db()
    return True

_ensure_db()
```

#### B5. Fix Opaque LLM Candidate Truncation
**File:** `agents/detection_agent.py:154-162`
**Issue:** Candidates exceeding 15 are truncated without notifying the caller.
**Solution:**
```python
def _build_summary(self, candidates, daily):
    capped = candidates[:15]
    if len(candidates) > 15:
        logger.warning(f"LLM review capped at 15/{len(candidates)} candidates")
    ...
    # Map back to original confirmed list using capped indices
```

---

### 🟡 Phase C — P1: Product Correctness

#### C1. Align `orchestrator.py` Pipeline Labels
**File:** `orchestrator.py:43-58`
**Issue:** Comments say "1/3" but should be explicitly labeled as Detect/RootCause/Recommend.
**Solution:** Update log messages to label steps as `[1/3] DetectionAgent`, `[2/3] RootCauseAgent`, `[3/3] RecommendationAgent`. (Aligns with execution; IngestionAgent documented separately).

#### C2. Add Date Filtering to `fetch_anomalies_df`
**File:** `utils/database.py:68-75`
**Solution:**
```python
def fetch_anomalies_df(limit: int = 100, days: int = None) -> pd.DataFrame:
    where = "WHERE detected_at >= datetime('now', :offset)" if days else ""
    params = {"limit": limit}
    if days:
        params["offset"] = f"-{days} days"
    query = f"SELECT * FROM anomalies {where} ORDER BY detected_at DESC LIMIT :limit"
    ...
```

#### C3. Add Confirmation Prompt to Data Generator
**File:** `app.py:43-46`
**Solution:**
```python
if st.button("🎲 Generate synthetic data", use_container_width=True):
    st.warning("⚠️ This will DELETE all existing spend logs. Continue?")
    col1, col2 = st.columns(2)
    if col1.button("Yes, reset data"):
        generate_spend_logs(days=45)
        st.success("Demo data loaded!")
    if col2.button("Cancel"):
        st.rerun()
```
Or simply use `st.session_state` as a confirmation flag.

---

### 🔵 Phase D — P2: Infrastructure & Code Hygiene

#### D1. Create `.gitignore`
```gitignore
.venv/
__pycache__/
*.pyc
data/spend.db
.env
*.egg-info/
dist/
```

#### D2. Create `.env.example`
```env
# AWS Bedrock
BEDROCK_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-haiku-20240307-v1:0
AWS_PROFILE=your-profile-name

# Database
DB_PATH=data/spend.db

# (Optional) Direct Anthropic API — not needed for Bedrock
ANTHROPIC_API_KEY=
```

#### D3. Remove Unused `langchain` Dependency
**File:** `requirements.txt:7`
Delete line: `langchain>=0.2.0`

#### D4. Fix Hardcoded `AWS_PROFILE` in `config.py`
**File:** `config.py:18`
```python
AWS_PROFILE = os.getenv("AWS_PROFILE", "")  # Set to empty string to let boto3 use default profile
```

---

### ⚪ Phase E — P2: UX Enhancement

#### E1. Change Sidebar Bedrock Status to Real Detection
**File:** `app.py:36`
**Solution:**
```python
@st.cache_resource
def check_bedrock_connection():
    try:
        from utils.bedrock_client import get_bedrock_client
        get_bedrock_client()
        return True, None
    except Exception as e:
        return False, str(e)

ok, err = check_bedrock_connection()
if ok:
    st.success("✅ Connected to Amazon Bedrock")
else:
    st.error(f"❌ Bedrock unavailable: {err}")
```

#### E2. Add Summary Stats to Anomaly Tab
**File:** `app.py:127-135`
**Solution:** Display 4 metrics before filters:
```python
for sev in ["critical","high","medium","low"]:
    count = len(adf[adf["severity"] == sev])
    cols[i].metric(sev.capitalize(), count)
```

#### E3. Add Data Export Buttons
**File:** `app.py` — bottom of Overview and Anomalies tabs
```python
st.download_button(
    label="⬇️ Export as CSV",
    data=df.to_csv(index=False),
    file_name="spend_export.csv",
    mime="text/csv",
)
```

#### E4. Chat Upgrade: Text-to-SQL (High-value improvement suggested by Gemini)
**Current:** Shoves the entire data summary into the prompt (token waste, poor scalability).
**Solution:** Have Claude generate SQL first, execute it locally on SQLite, and pass the results back to Claude for explanation.
```python
# Two steps: Step 1: Generate SQL
sql_prompt = f"Given schema: {SCHEMA}, user asks: {question}. Return only valid SQLite SQL."
sql = call_claude(sql_prompt, max_tokens=200)

# Step 2: Execute + Explain
rows = execute_sql(sql)
answer = call_claude(f"Query result: {rows}\nAnswer the user's question: {question}")
```

---

### ⚪ Phase F — P2: Testing Foundation

#### F1. Add Core Unit Tests
**Directory:** Create new `tests/`

| Test File | Test Target |
| :--- | :--- |
| `tests/test_ingestion.py` | `_compute_cost`, `_rename_columns`, `_validate` |
| `tests/test_detection.py` | `_flag_anomalies` (known outliers), `_severity` (boundary values) |
| `tests/test_database.py` | `init_db`, `fetch_spend_df`, Anomaly deduplication |
| `tests/test_bedrock_client.py` | Mock boto3, verify retry logic, verify RuntimeError |

Example Pseudo-code (Detection):
```python
def test_flag_anomalies_detects_outlier():
    series = np.array([1.0, 1.1, 0.9, 1.0, 1.05, 10.0])  # 10.0 is outlier
    agent = DetectionAgent()
    grp = pd.DataFrame({"total_cost": series, ...})
    flagged = agent._flag_anomalies(series, grp, "total_cost")
    assert len(flagged) == 1
    assert flagged[0][0]["total_cost"] == 10.0
```

---

## Key Files

| File | Operation | Description |
| :--- | :--- | :--- |
| `utils/database.py:78-82` | Modify | Whitelist column names to prevent SQL injection |
| `utils/database.py:16-53` | Modify | Add fingerprint column and unique index |
| `utils/database.py:68-75` | Modify | Add `days` parameter to `fetch_anomalies_df` |
| `agents/detection_agent.py:62-68` | Modify | Fix `total_tokens` aggregation (add `output_tokens`) |
| `agents/detection_agent.py:154-162` | Modify | Log warning on truncation |
| `agents/root_cause_agent.py:35-45` | Modify | Single DB query reused for all anomalies |
| `agents/recommendation_agent.py:96-113` | Modify | Use fingerprint and `INSERT OR IGNORE` |
| `utils/bedrock_client.py:38-83` | Modify | Add retry/exponential backoff |
| `config.py:18` | Modify | Set `AWS_PROFILE` default to `""` |
| `app.py:26` | Modify | Move `init_db` into `cache_resource` |
| `app.py:72,164` | Modify | Extract cached `load_spend`/`load_anomalies` functions |
| `app.py:36` | Modify | Real-time Bedrock connection check |
| `app.py:43-46` | Modify | Confirmation before data generation |
| `requirements.txt:7` | Delete | Remove `langchain` |
| `.gitignore` | [NEW] | Ignore `.venv`, `data/spend.db`, `__pycache__` |
| `.env.example` | [NEW] | Environment variable template |
| `tests/` | [NEW] | Unit testing directory |

---

## Risks & Mitigation

| Risk | Mitigation |
| :--- | :--- |
| Adding fingerprint breaks existing anomalies table | Use `ALTER TABLE ... ADD COLUMN` or `IF NOT EXISTS` in `init_db` |
| Bedrock retries cause actual calls in test env | Mock all LLM calls using `pytest-mock` monkeypatch |
| `st.cache_data` caches stale data after pipeline run | Call `load_spend.clear()` and `load_anomalies.clear()` after updates |
| Text-to-SQL executes user-injected SQL | Restrict to SELECT-only; use read-only connections |

---

## SESSION_ID (For use with /ccg:execute)
- CODEX_SESSION: 019d44cd-1e95-7f31-9f6d-d7ac575a782d
- GEMINI_SESSION: bf1a0bab-5857-4da5-b3f5-67ddd0b2769e
