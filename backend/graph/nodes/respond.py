"""respond node: finalise the reply and record it in the conversation history."""
 
from langchain_core.messages import AIMessage

from .agent import ERROR_REPLY
 
 
async def respond_node(state: dict) -> dict:
    text = (state.get("final_text") or "").strip()
    errors = list(state.get("errors", []))
    if not text:
        text = ERROR_REPLY
        errors.append("agent: empty reply")
    return {
        "final_text": text,
        "errors": errors,
        "messages": [AIMessage(text)],
    }
 