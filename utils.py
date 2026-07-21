"""
Utility functions: logging, file management, JSON parsing helpers.
"""

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path

# ── Logger Setup ─────────────────────────────────────────────────────────────

def get_logger(name: str = "agent") -> logging.Logger:
    """Create a formatted logger instance."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "\n%(asctime)s │ %(levelname)-8s │ %(message)s",
            datefmt="%H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


logger = get_logger()


# ── File Helpers ─────────────────────────────────────────────────────────────

def get_output_dir() -> Path:
    """Return and create the output directory for generated documents."""
    output_dir = Path(__file__).parent / "generated_docs"
    output_dir.mkdir(exist_ok=True)
    return output_dir


def generate_filename(title: str) -> str:
    """Generate a clean filename from a document title."""
    # Remove special characters, replace spaces with underscores
    clean = re.sub(r'[^\w\s-]', '', title.lower())
    clean = re.sub(r'[\s]+', '_', clean.strip())
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{clean}_{timestamp}.docx"


# ── JSON Parsing ─────────────────────────────────────────────────────────────

def safe_parse_json(text: str) -> dict | None:
    """
    Attempt to extract and parse JSON from LLM output.
    Handles common issues like markdown code fences and trailing text.
    """
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code fences
    patterns = [
        r'```json\s*\n?(.*?)\n?\s*```',
        r'```\s*\n?(.*?)\n?\s*```',
        r'\{.*\}'
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                candidate = match.group(1) if match.lastindex else match.group(0)
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue

    return None
