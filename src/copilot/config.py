"""Copilot settings. Model and region can be overridden with environment variables."""

from __future__ import annotations

import os
from pathlib import Path

DB_PATH = Path(os.environ.get("COPILOT_DB_PATH", "data/warehouse.duckdb"))
CATALOG_PATH = Path(os.environ.get("COPILOT_CATALOG_PATH", "data/catalog.json"))

# Claude model on Amazon Bedrock. Override with COPILOT_MODEL_ID if your account has another one enabled.
MODEL_ID = os.environ.get("COPILOT_MODEL_ID", "us.anthropic.claude-opus-4-6-v1")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

MAX_TOKENS = 8000
MAX_RESULT_ROWS = 200  # max rows sent to Claude and shown on screen
MAX_REPAIRS = 2  # how many times Claude may fix a failing query
QUERY_TIMEOUT_SECONDS = 20

# Approximate price (USD per 1M tokens). Used only for the cost estimate.
PRICE_PER_MTOK_INPUT = 5.0
PRICE_PER_MTOK_OUTPUT = 25.0
