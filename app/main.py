"""FastAPI application with webhook endpoint for LangFlow agent."""

import hashlib
import hmac
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Header, Request, Depends
from pydantic import BaseModel, Field

from app.config import get_settings, Settings
from app.agent import get_agent, LangFlowAgent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    settings = get_settings()
    print(f"Starting {settings.app_name} v{settings.app_version}")
    yield
    # Shutdown
    print("Shutting down...")


app = FastAPI(
    title="LangFlow Webhook Agent",
    description="A webhook-accessible LangFlow agent API",
    version="0.1.0",
    lifespan=lifespan,
)


# Request/Response Models
class WebhookRequest(BaseModel):
    """Incoming webhook request payload."""

    message: str = Field(..., description="The message to process")
    session_id: str | None = Field(None, description="Optional session ID for conversation continuity")
    use_langflow: bool = Field(True, description="Whether to use LangFlow (True) or direct LangChain (False)")
    metadata: dict[str, Any] | None = Field(None, description="Optional metadata")


class WebhookResponse(BaseModel):
    """Webhook response payload."""

    success: bool
    output: str | None = None
    data: dict[str, Any] | None = None
    error: str | None = None
    timestamp: str


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    app_name: str
    version: str
    timestamp: str


def verify_webhook_signature(
    payload: bytes,
    signature: str | None,
    secret: str,
) -> bool:
    """Verify webhook signature for security.

    Args:
        payload: The raw request body
        signature: The signature from the request header
        secret: The webhook secret

    Returns:
        True if signature is valid, False otherwise
    """
    if not secret:
        return True  # No secret configured, skip verification

    if not signature:
        return False

    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(f"sha256={expected}", signature)


@app.get("/", response_model=HealthResponse)
async def root(settings: Settings = Depends(get_settings)):
    """Root endpoint with basic info."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.utcnow().isoformat(),
    )


@app.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)):
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.utcnow().isoformat(),
    )


@app.post("/webhook", response_model=WebhookResponse)
async def webhook_endpoint(
    request: Request,
    payload: WebhookRequest,
    x_webhook_signature: str | None = Header(None),
    settings: Settings = Depends(get_settings),
    agent: LangFlowAgent = Depends(get_agent),
):
    """Main webhook endpoint for processing messages.

    This endpoint receives messages and processes them through either:
    - LangFlow (if configured and use_langflow=True)
    - Direct LangChain agent (fallback)

    Security:
    - Optional webhook signature verification via X-Webhook-Signature header
    - Set WEBHOOK_SECRET environment variable to enable signature verification
    """
    # Verify webhook signature if secret is configured
    if settings.webhook_secret:
        body = await request.body()
        if not verify_webhook_signature(body, x_webhook_signature, settings.webhook_secret):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        result = await agent.process(
            message=payload.message,
            session_id=payload.session_id,
            use_langflow=payload.use_langflow,
        )

        # Extract output based on response structure
        if isinstance(result, dict):
            output = result.get("output") or result.get("outputs", {}).get("text", "")
        else:
            output = str(result)

        return WebhookResponse(
            success=True,
            output=output,
            data=result if isinstance(result, dict) else {"raw": result},
            timestamp=datetime.utcnow().isoformat(),
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        return WebhookResponse(
            success=False,
            error=str(e),
            timestamp=datetime.utcnow().isoformat(),
        )


@app.post("/webhook/langflow", response_model=WebhookResponse)
async def langflow_webhook(
    request: Request,
    payload: WebhookRequest,
    x_webhook_signature: str | None = Header(None),
    settings: Settings = Depends(get_settings),
    agent: LangFlowAgent = Depends(get_agent),
):
    """Dedicated LangFlow webhook endpoint.

    Forces processing through LangFlow regardless of use_langflow flag.
    """
    if settings.webhook_secret:
        body = await request.body()
        if not verify_webhook_signature(body, x_webhook_signature, settings.webhook_secret):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        result = await agent.invoke_langflow(
            message=payload.message,
            session_id=payload.session_id,
        )

        output = result.get("output") or result.get("outputs", {}).get("text", "")

        return WebhookResponse(
            success=True,
            output=output,
            data=result,
            timestamp=datetime.utcnow().isoformat(),
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        return WebhookResponse(
            success=False,
            error=str(e),
            timestamp=datetime.utcnow().isoformat(),
        )


@app.post("/webhook/langchain", response_model=WebhookResponse)
async def langchain_webhook(
    request: Request,
    payload: WebhookRequest,
    x_webhook_signature: str | None = Header(None),
    settings: Settings = Depends(get_settings),
    agent: LangFlowAgent = Depends(get_agent),
):
    """Dedicated LangChain webhook endpoint.

    Forces processing through direct LangChain regardless of use_langflow flag.
    """
    if settings.webhook_secret:
        body = await request.body()
        if not verify_webhook_signature(body, x_webhook_signature, settings.webhook_secret):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        result = await agent.invoke_langchain(message=payload.message)

        return WebhookResponse(
            success=True,
            output=result.get("output", ""),
            data=result,
            timestamp=datetime.utcnow().isoformat(),
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        return WebhookResponse(
            success=False,
            error=str(e),
            timestamp=datetime.utcnow().isoformat(),
        )


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
