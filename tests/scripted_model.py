"""A fake model that replays fixed replies, so tests need no API key and always behave the same."""

from google.adk.models import BaseLlm, LlmResponse
from google.genai import types
from pydantic import PrivateAttr


def call_tool(name: str, **args) -> types.Part:
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def say(text: str) -> types.Part:
    return types.Part(text=text)


class ScriptedModel(BaseLlm):
    replies: list[types.Part]
    _requests: list = PrivateAttr(default_factory=list)

    @property
    def requests(self) -> list:
        """The contents sent to the model on each call."""
        return self._requests

    async def generate_content_async(self, llm_request, stream=False):
        reply = self.replies[len(self._requests)]
        self._requests.append([c.model_copy(deep=True) for c in llm_request.contents])
        yield LlmResponse(content=types.Content(role="model", parts=[reply]))
