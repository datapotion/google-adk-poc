"""A tool that remembers how the customer wants to be contacted. See docs/step-04-sessions-memory.md."""

from google.adk.tools import ToolContext

CONTACT_METHODS = ("email", "phone", "sms")
CONTACT_METHOD_KEY = "user:contact_method"  # "user:" = kept for this customer, across all sessions


def save_contact_method(method: str, tool_context: ToolContext) -> dict:
    """Saves how the customer prefers to be contacted.

    Use this only when the customer states a preference.

    Args:
        method: One of "email", "phone" or "sms".
    """
    method = method.strip().lower()
    if method not in CONTACT_METHODS:
        return {
            "status": "error",
            "error_code": "INVALID_METHOD",
            "message": f"Ask the customer to choose one of: {', '.join(CONTACT_METHODS)}.",
        }
    tool_context.state[CONTACT_METHOD_KEY] = method
    return {"status": "success", "contact_method": method}
