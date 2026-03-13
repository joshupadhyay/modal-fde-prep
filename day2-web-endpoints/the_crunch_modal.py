"""
Day 2 — the-crunch API routes as Modal Web Endpoints

Ports the-crunch's Bun server routes to Modal web endpoints.
Original routes (from src/server.ts):
  - GET  /api/mapbox-token      — returns Mapbox token
  - POST /api/chat/create       — creates a new conversation
  - GET  /api/chat/conversations — lists all conversations
  - GET  /api/chat/conversations/:id — gets messages for a conversation
  - POST /api/chat/send         — streams AI response (Anthropic)

For this exercise, we port the AI chat endpoint (most interesting for GPU comparison)
and a simple CRUD endpoint (to feel the web endpoint DX).

Run locally:
  modal serve the_crunch_modal.py

Deploy:
  modal deploy the_crunch_modal.py
"""

import modal

app = modal.App("the-crunch-modal")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi",
        "anthropic",
        "supabase",
        "python-dotenv",
    )
)

# Store your secrets in Modal dashboard: modal.com/secrets
# Required: ANTHROPIC_API_KEY, SUPABASE_URL, SUPABASE_ANON_KEY, MAPBOX_ACCESS_TOKEN


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("the-crunch-secrets")],  # Create this in Modal dashboard
)
@modal.web_endpoint(method="GET")
def mapbox_token():
    """Simple endpoint — returns Mapbox token. Good for testing web endpoint basics."""
    import os
    token = os.environ.get("MAPBOX_ACCESS_TOKEN")
    if not token:
        return {"error": "MAPBOX_ACCESS_TOKEN not set"}, 500
    return {"token": token}


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("the-crunch-secrets")],
)
@modal.web_endpoint(method="POST")
def chat_send(item: dict):
    """
    Port of /api/chat/send — calls Anthropic API and returns response.

    For the exercise: non-streaming first, then try streaming.
    Input: {"message": "...", "conversationId": "..."}
    """
    import os
    from anthropic import Anthropic

    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    message = item.get("message", "")
    # conversation_id = item.get("conversationId", "")

    # Simple non-streaming version first
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": message}],
    )

    return {
        "role": "assistant",
        "content": response.content[0].text,
    }


# ----- GPU version for comparison -----
# Uncomment and test with different GPU types to compare cold starts and latency

# gpu_image = (
#     modal.Image.debian_slim(python_version="3.11")
#     .pip_install("torch", "transformers")
# )
#
# @app.function(
#     image=gpu_image,
#     gpu="T4",  # Try: "T4", "A10G", "A100"
#     secrets=[modal.Secret.from_name("the-crunch-secrets")],
#     timeout=300,
# )
# @modal.web_endpoint(method="POST")
# def chat_send_gpu(item: dict):
#     """GPU version — for benchmarking cold starts per GPU type."""
#     import time
#     start = time.time()
#     # Your GPU inference code here
#     elapsed = time.time() - start
#     return {"elapsed_ms": round(elapsed * 1000, 1), "gpu": "T4"}
