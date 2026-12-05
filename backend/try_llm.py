"""
backend/try_llm.py
==================
Standalone verification script to test LLM structured generation.

Usage:
    cd backend
    python try_llm.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# 1. Load backend/.env with python-dotenv
backend_dir = Path(__file__).resolve().parent
load_dotenv(backend_dir / ".env", override=False)

# Ensure backend directory is in sys.path so 'app' can be imported cleanly
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import app.llm as llm  # noqa: E402
from app.llm import generate_structured  # noqa: E402


# 2. Define a tiny Pydantic schema with two fields: answer (string) and confidence (high/medium/low)
class PlaybookAnswer(BaseModel):
    answer: str = Field(..., description="In one sentence, what is a product expansion playbook.")
    confidence: Literal["high", "medium", "low"] = Field(
        ..., description="Confidence rating: high, medium, or low"
    )


def main() -> None:
    # Track which provider executes the call to determine provider, model, and cache status
    executed_provider: Optional[str] = None
    original_call = llm._call_provider_with_retry

    def tracked_call(provider: str, prompt: str, system: Optional[str], schema):
        nonlocal executed_provider
        executed_provider = provider
        return original_call(provider, prompt, system, schema)

    prompt = "In one sentence, what is a product expansion playbook?"

    # Intercept provider call to detect live vs cached invocation
    llm._call_provider_with_retry = tracked_call

    try:
        # 3. Call generate_structured from app.llm
        result = generate_structured(prompt, PlaybookAnswer)
    finally:
        # Restore original function
        llm._call_provider_with_retry = original_call

    # Determine cache status, provider, and model
    if executed_provider is None:
        from_cache = True
        provider = llm._get_primary_provider()
    else:
        from_cache = False
        provider = executed_provider

    if provider == "groq":
        model = os.getenv("GROQ_MODEL") or llm._groq_model_cache or "llama3-8b-8192"
    else:
        model = os.getenv("GEMINI_TEXT_MODEL") or llm._gemini_model_cache or "gemini-2.0-flash"

    # 4. Print provider, model, cache status, and validated result
    print("=" * 60)
    print("LLM Structured Generation Result")
    print("=" * 60)
    print(f"Provider:        {provider}")
    print(f"Model:           {model}")
    print(f"From Cache:      {from_cache}")
    print(f"Validated Model: {type(result).__name__}")
    print(f"  Confidence:    {result.confidence}")
    print(f"  Answer:        {result.answer}")
    print("=" * 60)


if __name__ == "__main__":
    main()
