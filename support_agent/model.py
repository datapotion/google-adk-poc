"""Chooses how the agent reaches its model. The agent's own code never changes."""

import os

DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


def build_model():
    model_name = os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
    route = os.environ.get("MODEL_ROUTE") or "native"

    if route == "native":
        return model_name  # a plain string means ADK's own Gemini connector

    if route == "openai_compat":
        from google.adk.models.lite_llm import LiteLlm

        return LiteLlm(
            model=f"openai/{model_name}",  # "openai/" = speak the Chat Completions format
            api_base=GEMINI_OPENAI_BASE_URL,
            api_key=os.environ.get("GEMINI_API_KEY"),
        )

    raise ValueError(f"MODEL_ROUTE must be 'native' or 'openai_compat', not {route!r}")
