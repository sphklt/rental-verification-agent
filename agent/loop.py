import json
import logging
from typing import AsyncGenerator
import anthropic
from agent.prompt import build_system_prompt
from tools.definitions import TOOL_DEFINITIONS
from tools.handlers import execute_tool
from state.store import get_lock, get_history, append_history, clear_session

logger = logging.getLogger(__name__)

MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 1024
MAX_TURNS = 10          # guards against infinite tool-call loops
API_TIMEOUT = 30.0      # seconds before an Anthropic call is abandoned


async def stream_agent(
    application_id: str,
    user_message: str,
    api_key: str,
) -> AsyncGenerator[str, None]:
    client = anthropic.AsyncAnthropic(api_key=api_key, timeout=API_TIMEOUT)

    async with get_lock(application_id):
        append_history(application_id, {"role": "user", "content": user_message})

        terminal = False
        turns = 0

        while turns < MAX_TURNS:
            turns += 1
            logger.info("agent turn %d for application %s", turns, application_id)

            async with client.messages.stream(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=build_system_prompt(application_id),
                tools=TOOL_DEFINITIONS,
                messages=get_history(application_id),
            ) as stream:
                async for text in stream.text_stream:
                    yield _sse("text", text)

                response = await stream.get_final_message()

            append_history(application_id, {"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                break

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    logger.info("tool call: %s for application %s", block.name, application_id)
                    result, is_terminal = execute_tool(block.name, block.input, application_id)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })
                    if is_terminal:
                        terminal = True

            append_history(application_id, {"role": "user", "content": tool_results})
        else:
            logger.error("MAX_TURNS reached for application %s — forcing end", application_id)
            yield _sse("text", "Something went wrong. Please try again or contact support.")

        if terminal:
            clear_session(application_id)
            logger.info("session ended (terminal) for application %s", application_id)

        yield _sse("terminal" if terminal else "done", "")


def _sse(event_type: str, data: str) -> str:
    return f"data: {json.dumps({'type': event_type, 'content': data})}\n\n"
