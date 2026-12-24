# Step 1 notes

## Predictions (write these before running)
1. Usually 2 model calls and 3 events: tool call, tool result, final text.
2. The agent (`support_agent`), not the user or the tool.
3. Up, because the whole history is sent again, now with the tool call and its result.
4. Return an error, so the model can ask the customer for the correct ID. An exception would stop the turn.

## What surprised me


## Break-it results
1. Still gets the results as with old doc str
2. I saw an exception stack trace
3. It did not claim the refund, my instruction stopped it.

## Decision: what I chose, what I rejected, why


## Interview answers
1. ~~agent calls the tools via model by understanding the question using instrauctions~~

   ADK sends the model the instruction, the conversation and the tool descriptions. The model returns a structured tool request. ADK runs my function, adds the result to the session and calls the model again. This repeats until the model replies in text.

2. ~~agent is llm agent , The Runner class is used to run agents. and session is for a user when they interact with a agent and when chat closes session is gone~~

   The agent is configuration: model, instruction and tools. The runner runs the loop for each user message. The session stores one conversation's events and state. Closing the chat doesn't delete it: `InMemoryRunner` loses sessions when the process stops, while a database session service keeps them.

3. ~~tool was registered via MCP and got called?~~

   The model never ran anything. It returned a function name and arguments, and ADK ran my Python function. That gap is where I add validation, limits and approvals. There is no MCP here: the function is passed in `tools=[lookup_order]`.

4. Put a hard limit in code, not only in the prompt. In ADK, set RunConfig(max_llm_calls=10); the default is 500, and going over it raises LlmCallsLimitExceededError, which I catch to give a polite reply or hand over to a person. I also add a timeout and a token budget, detect the same tool being called with the same arguments, and return tool errors that tell the model what to do next, because vague errors cause repeated calls.
5. Return an error for expected problems the model or customer can act on, such as order not found or a refund over the limit. Include a code and a next step. Raise an exception for bugs and broken setup, such as a missing field or bad credentials, so it gets logged and fixed. Catch it at the edge of the app so the customer sees a polite message and never a stack trace. For temporary failures such as a timeout, retry a few times in code first, then return an error.
