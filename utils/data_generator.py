"""
utils/data_generator.py — generates realistic synthetic AI spend data for demo.
Run directly:  python utils/data_generator.py
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

from config import DB_PATH
from utils.database import init_db, get_connection


PROVIDERS = ["openai", "anthropic", "bedrock"]
MODELS = {
    "openai":    ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"],
    "anthropic": ["claude-3-5-sonnet", "claude-3-haiku"],
    "bedrock":   ["amazon.titan-text-express"],
}
TEAMS    = ["data-science", "product", "engineering", "marketing", "support"]
USE_CASES = ["summarisation", "code-assist", "chatbot", "report-gen", "search"]

COST_PER_1K = {
    "gpt-4o":                    0.015,
    "gpt-4o-mini":               0.0006,
    "gpt-3.5-turbo":             0.0015,
    "claude-3-5-sonnet":         0.015,
    "claude-3-haiku":            0.00125,
    "amazon.titan-text-express": 0.0006,
}


def generate_spend_logs(days: int = 45, records_per_day: int = 80, seed: int = 42):
    """
    Generate synthetic spend logs with a deliberate anomaly spike on day-3 ago
    and day-10 ago for demo purposes.
    """
    random.seed(seed)
    np.random.seed(seed)

    init_db()
    rows = []
    base_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    for day_offset in range(days, 0, -1):
        day_dt     = base_dt - timedelta(days=day_offset)
        # Spike anomalies on day 3 and day 10 ago
        multiplier = 1.0
        if day_offset in (3, 10):
            multiplier = random.uniform(3.5, 5.0)

        n = int(records_per_day * multiplier)
        for _ in range(n):
            provider     = random.choice(PROVIDERS)
            model        = random.choice(MODELS[provider])
            team         = random.choice(TEAMS)
            use_case     = random.choice(USE_CASES)
            input_tokens = int(np.random.lognormal(mean=7, sigma=1))
            output_tokens= int(np.random.lognormal(mean=6, sigma=0.8))
            total_tokens = input_tokens + output_tokens
            cost_usd     = round(total_tokens / 1000 * COST_PER_1K.get(model, 0.005), 6)
            ts           = day_dt + timedelta(
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            rows.append({
                "timestamp":     ts.isoformat(),
                "provider":      provider,
                "model":         model,
                "team":          team,
                "use_case":      use_case,
                "input_tokens":  input_tokens,
                "output_tokens": output_tokens,
                "cost_usd":      cost_usd,
                "request_id":    f"req_{random.randint(100000, 999999)}",
            })

    df = pd.DataFrame(rows)
    with get_connection() as conn:
        # Clear existing demo data
        conn.execute("DELETE FROM spend_logs")
        df.to_sql("spend_logs", conn, if_exists="append", index=False)

    print(f"Inserted {len(df)} synthetic spend records ({days} days).")
    return df


if __name__ == "__main__":
    generate_spend_logs()
