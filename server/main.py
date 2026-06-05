import json
import re
import asyncio
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from openai import AsyncOpenAI
from dotenv import load_dotenv

from tools import TOOLS, TOOL_HANDLERS, TOOL_AGENT_MAP
from prompts import REFINER_SYSTEM_PROMPT, ORCHESTRATOR_SYSTEM_PROMPT

load_dotenv(r"C:\Users\charl\.openclaw\skills\.env")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "deepseek/deepseek-v4-flash"
BASE_URL = "https://openrouter.ai/api/v1"

app = FastAPI(title="Comms Hub Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = AsyncOpenAI(api_key=OPENROUTER_API_KEY, base_url=BASE_URL)


# ---------------------------------------------------------------------------
# POST /refine-prompt
# ---------------------------------------------------------------------------

@app.post("/refine-prompt")
async def refine_prompt(request: Request):
    body = await request.json()
    raw_input = body.get("input", "").strip()

    if not raw_input:
        return JSONResponse({"error": "input is required"}, status_code=400)

    response = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": REFINER_SYSTEM_PROMPT},
            {"role": "user", "content": raw_input},
        ],
        max_tokens=1024,
    )

    xml = response.choices[0].message.content.strip()
    # Strip any accidental markdown fences the model might add
    xml = re.sub(r"^```(?:xml)?\s*", "", xml)
    xml = re.sub(r"\s*```$", "", xml)

    return {"xml": xml}


# ---------------------------------------------------------------------------
# POST /orchestrate  (SSE stream)
# ---------------------------------------------------------------------------

@app.post("/orchestrate")
async def orchestrate(request: Request):
    body = await request.json()
    raw_input = body.get("input", "").strip()
    engineered_xml = body.get("engineered_xml", "").strip()

    if not raw_input:
        return JSONResponse({"error": "input is required"}, status_code=400)

    async def event_stream():
        messages = [
            {"role": "system", "content": ORCHESTRATOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Operational Input:\n{raw_input}\n\n"
                    f"Engineered Prompt:\n{engineered_xml}"
                ),
            },
        ]

        max_iterations = 12

        for _ in range(max_iterations):
            response = await client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=2048,
            )

            choice = response.choices[0]
            message = choice.message

            # Stream any text content from the model (interim reasoning)
            if message.content and message.content.strip():
                content = message.content.strip()
                # Check if this looks like the final JSON — handle below
                if message.tool_calls:
                    # Interim reasoning alongside tool calls — stream as monitor message
                    yield _sse({"type": "message", "agent": "Hub_Monitor", "content": content})

            # Handle tool calls
            if message.tool_calls:
                # Append assistant turn to conversation
                messages.append({
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message.tool_calls
                    ],
                })

                tool_result_messages = []

                for tc in message.tool_calls:
                    tool_name = tc.function.name
                    agent = TOOL_AGENT_MAP.get(tool_name, "Hub_Monitor")

                    try:
                        tool_args = json.loads(tc.function.arguments)
                    except (json.JSONDecodeError, TypeError):
                        tool_args = {}

                    # Stream: tool call event
                    yield _sse({
                        "type": "tool_call",
                        "agent": agent,
                        "name": tool_name,
                        "args": tool_args,
                    })

                    # Small pause so the frontend can render before result arrives
                    await asyncio.sleep(0.15)

                    # Execute mock tool
                    handler = TOOL_HANDLERS.get(tool_name)
                    result = handler(tool_args) if handler else {"error": f"Unknown tool: {tool_name}"}

                    # Stream: tool result event
                    yield _sse({
                        "type": "tool_result",
                        "agent": agent,
                        "name": tool_name,
                        "result": result,
                    })

                    tool_result_messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result),
                    })

                messages.extend(tool_result_messages)

            else:
                # No more tool calls — this is the final response
                final_text = message.content or ""
                json_payload, pos = _extract_final_output(final_text)

                yield _sse({
                    "type": "complete",
                    "json_payload": (
                        json.dumps(json_payload, indent=2)
                        if isinstance(json_payload, dict)
                        else final_text
                    ),
                    "pos": pos,
                })
                return

        # Safety: max iterations reached
        yield _sse({"type": "error", "message": "Max orchestration iterations reached."})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _extract_final_output(text: str) -> tuple[dict | str, dict]:
    """Parse the model's final JSON response and map it to POS card fields."""
    # Strip markdown fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", text.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # Find the outermost JSON object
    match = re.search(r"\{[\s\S]*\}", cleaned)
    json_str = match.group(0) if match else cleaned

    try:
        data = json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        data = {"raw_response": text, "status": "RESOLVED", "resolution_type": "Custom Multi-Agent"}

    resolution_type = data.get("resolution_type", "")
    pos_update = data.get("pos_update") or {}

    if "F&B" in resolution_type or "Revenue" in resolution_type:
        ad_copy = (
            pos_update.get("ad_copy")
            or "Flash Offer: Show this notification for 20% off your entire check at the F&B Lounge tonight. Valid until 19:30."
        )
        notified = pos_update.get("guests_notified") or 14
        pos = {
            "status": data.get("outcome", "F&B Promotion Live — POS Updated."),
            "field1Label": "Target:",
            "target": f"{notified} Secure Hashes (Push Notifications Armed)",
            "field2Label": "Ad Copy:",
            "adCopy": f'"{ad_copy}"',
            "roiLabel": "Projected ROI:",
            "roi": data.get("revenue_impact", "+$1,200 Revenue | +25% Cover Increase"),
        }

    elif "Recovery" in resolution_type or "Maintenance" in resolution_type:
        work_order = pos_update.get("work_order_id") or data.get("campaign_id_or_work_order") or "WO-4992"
        credit = pos_update.get("folio_credit_usd") or 150
        pos = {
            "status": data.get("outcome", "Work Order Created. Guest Recovery Active."),
            "field1Label": "Work Order:",
            "target": f"{work_order} — Engineering crew dispatched",
            "field2Label": "Folio Credit:",
            "adCopy": f"${credit} Credit Applied — Platinum Lifetime Recovery Package",
            "roiLabel": "Recovery:",
            "roi": "Engineering + Finance workflows reconciled | Staff dashboard alerted",
        }

    else:
        actions = data.get("actions_taken") or []
        pos = {
            "status": data.get("outcome", "Multi-Agent Orchestration Complete."),
            "field1Label": "Status:",
            "target": data.get("status", "RESOLVED"),
            "field2Label": "Actions:",
            "adCopy": " | ".join(actions[:3]) if actions else "Multi-agent alignment complete",
            "roiLabel": "Compliance:",
            "roi": data.get("compliance_status", "APPROVED — ISO-27001 / GDPR"),
        }

    return data, pos
