# AI Agent Architecture Plan

## Executive Summary

Transform the current single-LLM webhook agent into a **multi-LLM, multi-service AI Agent platform** with intelligent routing, MCP-based tool integration, and real-time streaming. The frontend communicates via **webhooks (REST + SSE)**, while the agent connects to external services via **MCP servers**.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (Your App)                        │
│                                                                     │
│   Chat UI  |  Media Tools  |  Calendar View  |  Email View         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                    REST / SSE (Webhooks)
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                      API GATEWAY LAYER                              │
│                                                                     │
│   FastAPI Application                                               │
│   ├── POST /v1/chat              (main chat endpoint)               │
│   ├── POST /v1/chat/stream       (SSE streaming endpoint)          │
│   ├── POST /v1/tasks             (async long-running tasks)        │
│   ├── GET  /v1/tasks/{id}        (task status polling)             │
│   ├── POST /v1/media/generate    (image/video generation)          │
│   ├── POST /v1/media/edit        (image/video editing)             │
│   ├── GET  /v1/health            (health check)                    │
│   └── WebSocket /v1/ws           (optional bidirectional)          │
│                                                                     │
│   Auth: API Key + HMAC signature verification                       │
│   Rate Limiting: per-user token bucket                              │
│   Request Validation: Pydantic v2 models                           │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                      ORCHESTRATOR LAYER                             │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                   Intent Classifier                         │   │
│   │   Analyzes user request → determines required capabilities  │   │
│   │   Maps intent to: tools needed, LLM best suited, priority   │   │
│   └──────────────────────┬──────────────────────────────────────┘   │
│                          │                                          │
│   ┌──────────────────────▼──────────────────────────────────────┐   │
│   │                   LLM Router                                │   │
│   │                                                             │   │
│   │   Routes to the best LLM based on task type:               │   │
│   │                                                             │   │
│   │   ┌─────────────┐ ┌──────────────┐ ┌────────────────────┐  │   │
│   │   │ OpenAI      │ │ Anthropic    │ │ Google Gemini      │  │   │
│   │   │ gpt-4o      │ │ claude-4     │ │ gemini-2.0-pro     │  │   │
│   │   │ gpt-4o-mini │ │ claude-4s    │ │ gemini-2.0-flash   │  │   │
│   │   │ o3          │ │ haiku        │ │                    │  │   │
│   │   └─────────────┘ └──────────────┘ └────────────────────┘  │   │
│   │                                                             │   │
│   │   ┌──────────────┐ ┌──────────────┐ ┌───────────────────┐  │   │
│   │   │ Mistral      │ │ Groq         │ │ Local/Ollama      │  │   │
│   │   │ large/medium │ │ (fast inf.)  │ │ (privacy tasks)   │  │   │
│   │   └──────────────┘ └──────────────┘ └───────────────────┘  │   │
│   │                                                             │   │
│   │   Routing Strategy:                                        │   │
│   │   - Coding/reasoning → Claude 4 / o3                      │   │
│   │   - Fast chat/triage → GPT-4o-mini / Gemini Flash / Groq  │   │
│   │   - Creative writing → Claude 4 / GPT-4o                  │   │
│   │   - Image understanding → GPT-4o / Gemini Pro             │   │
│   │   - Cost-sensitive bulk → Haiku / GPT-4o-mini             │   │
│   │   - Privacy-sensitive → Local Ollama                       │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                   Agent Executor                            │   │
│   │   LangGraph-based agent loop with:                         │   │
│   │   - Multi-step planning and execution                      │   │
│   │   - Tool call dispatch to MCP servers                      │   │
│   │   - Memory management (short-term + long-term)             │   │
│   │   - Error recovery and retry logic                         │   │
│   │   - Parallel tool execution when independent               │   │
│   └──────────────────────┬──────────────────────────────────────┘   │
│                          │                                          │
└──────────────────────────┼──────────────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │          MCP Protocol            │
          │   (Tool Discovery + Execution)   │
          └────────┬───────┬───────┬────────┘
                   │       │       │
    ┌──────────────┼───────┼───────┼──────────────────────────┐
    │              │       │       │                           │
    ▼              ▼       ▼       ▼                           ▼
┌────────┐  ┌─────────┐ ┌──────┐ ┌──────────────┐  ┌──────────────┐
│ Search │  │ Google  │ │ MS   │ │    Media     │  │   Custom     │
│ Server │  │Workspace│ │Graph │ │  Generation  │  │   Tools      │
│        │  │ Server  │ │Server│ │   Server     │  │   Server     │
│-Web    │  │         │ │      │ │              │  │              │
│-News   │  │-Gmail   │ │-Email│ │-DALL-E 3     │  │-Calculator   │
│-Weather│  │-Calendar│ │-Cal  │ │-Stable Diff  │  │-Code exec    │
│-Finance│  │-Drive   │ │-Teams│ │-Midjourney   │  │-File ops     │
│-Images │  │-Docs    │ │-Todo │ │-Runway ML    │  │-Database     │
│        │  │-Sheets  │ │-OneDr│ │-FFmpeg       │  │-Scraping     │
└────────┘  └─────────┘ └──────┘ └──────────────┘  └──────────────┘
```

---

## Why Webhooks + MCP (Not Either/Or)

| Layer | Protocol | Reason |
|-------|----------|--------|
| **Frontend → Agent** | **REST Webhooks + SSE** | Universal compatibility. Any frontend (React, mobile, etc.) can call REST. SSE gives you streaming without WebSocket complexity. |
| **Agent → Tools/Services** | **MCP (Model Context Protocol)** | Purpose-built for LLM tool use. Standardized tool discovery, schema validation, and execution. Add new services by deploying a new MCP server -- zero changes to the agent core. |

**Key benefit of MCP internally:** Each integration (Google, Microsoft, Search, Media) is an isolated MCP server. They can be developed, tested, deployed, and scaled independently. The agent discovers available tools at startup via MCP's `tools/list` protocol.

---

## Proposed Directory Structure

```
ClaudeTest/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app, routes, middleware
│   ├── config.py                  # Settings (expanded for multi-LLM + MCP)
│   │
│   ├── api/                       # API layer
│   │   ├── __init__.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py            # /v1/chat and /v1/chat/stream
│   │   │   ├── tasks.py           # /v1/tasks (async jobs)
│   │   │   ├── media.py           # /v1/media/generate, /v1/media/edit
│   │   │   └── health.py          # /v1/health
│   │   ├── middleware/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py            # API key + HMAC verification
│   │   │   └── rate_limit.py      # Token bucket rate limiter
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── requests.py        # Pydantic request models
│   │       └── responses.py       # Pydantic response models
│   │
│   ├── orchestrator/              # Brain of the agent
│   │   ├── __init__.py
│   │   ├── intent.py              # Intent classification
│   │   ├── router.py              # LLM routing logic
│   │   ├── executor.py            # LangGraph agent executor
│   │   └── memory.py              # Conversation + long-term memory
│   │
│   ├── llm/                       # LLM provider abstractions
│   │   ├── __init__.py
│   │   ├── base.py                # Abstract LLM interface
│   │   ├── openai_provider.py     # OpenAI (GPT-4o, o3, DALL-E)
│   │   ├── anthropic_provider.py  # Anthropic (Claude 4, Sonnet, Haiku)
│   │   ├── google_provider.py     # Google (Gemini 2.0 Pro/Flash)
│   │   ├── groq_provider.py       # Groq (fast inference)
│   │   ├── mistral_provider.py    # Mistral
│   │   └── ollama_provider.py     # Local models via Ollama
│   │
│   ├── mcp/                       # MCP client and server management
│   │   ├── __init__.py
│   │   ├── client.py              # MCP client (connects to MCP servers)
│   │   ├── registry.py            # Tool registry (discovers + caches tools)
│   │   └── servers/               # MCP server implementations
│   │       ├── __init__.py
│   │       ├── search/            # Web search MCP server
│   │       │   ├── __init__.py
│   │       │   ├── server.py      # MCP server definition
│   │       │   ├── web.py         # General web search (SerpAPI/Brave)
│   │       │   ├── news.py        # News search (NewsAPI/GNews)
│   │       │   ├── weather.py     # Weather (OpenWeatherMap)
│   │       │   └── finance.py     # Finance (Alpha Vantage/yfinance)
│   │       │
│   │       ├── google_workspace/  # Google Workspace MCP server
│   │       │   ├── __init__.py
│   │       │   ├── server.py      # MCP server definition
│   │       │   ├── gmail.py       # Gmail read/send/search
│   │       │   ├── calendar.py    # Calendar CRUD + scheduling
│   │       │   ├── drive.py       # Drive file operations
│   │       │   └── auth.py        # OAuth2 token management
│   │       │
│   │       ├── microsoft/         # Microsoft Graph MCP server
│   │       │   ├── __init__.py
│   │       │   ├── server.py      # MCP server definition
│   │       │   ├── outlook.py     # Email read/send/search
│   │       │   ├── calendar.py    # Calendar CRUD + scheduling
│   │       │   ├── teams.py       # Teams messaging (optional)
│   │       │   └── auth.py        # MSAL OAuth2 token management
│   │       │
│   │       └── media/             # Media generation MCP server
│   │           ├── __init__.py
│   │           ├── server.py      # MCP server definition
│   │           ├── image_gen.py   # Image generation (DALL-E 3, Stable Diffusion)
│   │           ├── image_edit.py  # Image editing (inpainting, upscaling)
│   │           ├── video_gen.py   # Video generation (Runway ML, Sora)
│   │           └── video_edit.py  # Video editing (FFmpeg-based)
│   │
│   └── storage/                   # Persistence layer
│       ├── __init__.py
│       ├── redis_client.py        # Redis for sessions, cache, rate limits
│       ├── s3_client.py           # S3/R2 for media file storage
│       └── database.py            # PostgreSQL for conversation history
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_api/
│   ├── test_orchestrator/
│   ├── test_llm/
│   └── test_mcp/
│
├── docker-compose.yml             # Local dev: app + Redis + Postgres
├── Dockerfile                     # Production container
├── requirements.txt               # Python dependencies
├── .env.example                   # All required env vars
├── render.yaml                    # Render deployment
├── Procfile                       # Heroku deployment
└── PLAN.md                        # This file
```

---

## Component Details

### 1. API Gateway Layer (FastAPI)

**What changes from current code:** The current flat `main.py` gets refactored into versioned route modules. The webhook endpoints evolve into a proper chat API with streaming support.

#### Endpoints

| Method | Path | Purpose | Response |
|--------|------|---------|----------|
| `POST` | `/v1/chat` | Synchronous chat | JSON with agent response |
| `POST` | `/v1/chat/stream` | Streaming chat | SSE event stream |
| `POST` | `/v1/tasks` | Start async task (media gen, bulk ops) | Task ID |
| `GET` | `/v1/tasks/{id}` | Poll task status | Status + result |
| `POST` | `/v1/media/generate` | Generate image/video | Task ID (async) |
| `POST` | `/v1/media/edit` | Edit image/video | Task ID (async) |
| `GET` | `/v1/health` | Health check | Status |
| `WS` | `/v1/ws` | WebSocket (optional) | Bidirectional |

#### Streaming Architecture (SSE)

```python
# Frontend calls POST /v1/chat/stream
# Server responds with Server-Sent Events:

event: status
data: {"type": "thinking", "message": "Analyzing your request..."}

event: tool_call
data: {"tool": "google_calendar.list_events", "args": {"date": "2026-02-10"}}

event: tool_result
data: {"tool": "google_calendar.list_events", "result": [...]}

event: token
data: {"content": "You have "}

event: token
data: {"content": "3 meetings "}

event: token
data: {"content": "tomorrow."}

event: done
data: {"usage": {"prompt_tokens": 150, "completion_tokens": 45, "model": "claude-4-sonnet"}}
```

This gives the frontend real-time visibility into what the agent is doing -- thinking, calling tools, generating text.

---

### 2. Orchestrator Layer

#### 2a. Intent Classifier (`orchestrator/intent.py`)

A lightweight, fast classifier that runs *before* the main LLM call. Uses a small model (Haiku / GPT-4o-mini) to analyze the request and produce a structured intent:

```python
@dataclass
class Intent:
    category: str          # "search", "email", "calendar", "media", "chat", "code", "analysis"
    subcategory: str       # "web_search", "send_email", "create_event", "generate_image", etc.
    required_tools: list[str]  # ["google_calendar.create_event", "gmail.send"]
    complexity: str        # "simple", "moderate", "complex"
    recommended_llm: str   # "claude-4-sonnet", "gpt-4o-mini", etc.
    needs_streaming: bool  # True for chat, False for background tasks
    priority: str          # "low", "normal", "high", "urgent"
```

**Why a separate classifier?** It keeps the main LLM call focused on execution. The classifier is cheap and fast (~100ms with a small model), and it enables intelligent routing before committing to an expensive model.

#### 2b. LLM Router (`orchestrator/router.py`)

Routes to the optimal LLM based on intent + configuration:

```python
ROUTING_TABLE = {
    # Task type              → Primary LLM           → Fallback
    "code_generation":        ("claude-4-sonnet",      "gpt-4o"),
    "code_review":            ("claude-4-sonnet",      "gpt-4o"),
    "reasoning":              ("claude-4-opus",        "o3"),
    "fast_chat":              ("gpt-4o-mini",          "gemini-2.0-flash"),
    "creative_writing":       ("claude-4-sonnet",      "gpt-4o"),
    "data_analysis":          ("claude-4-sonnet",      "gpt-4o"),
    "summarization":          ("gemini-2.0-flash",     "gpt-4o-mini"),
    "translation":            ("gpt-4o",               "gemini-2.0-pro"),
    "image_understanding":    ("gpt-4o",               "gemini-2.0-pro"),
    "simple_tool_use":        ("gpt-4o-mini",          "haiku"),
    "complex_tool_use":       ("claude-4-sonnet",      "gpt-4o"),
    "privacy_sensitive":      ("ollama/llama3",        "claude-4-sonnet"),
}
```

The router also handles:
- **Fallback:** If primary LLM is down or rate-limited, switch to fallback
- **Cost tracking:** Log token usage per model per user
- **A/B testing:** Optionally route a percentage of traffic to test new models
- **User override:** Allow the frontend to specify a preferred model

#### 2c. Agent Executor (`orchestrator/executor.py`)

Built on **LangGraph** (not plain LangChain AgentExecutor) for better control over the agent loop:

```
User Message
     │
     ▼
┌─────────┐     ┌──────────┐     ┌──────────┐
│  Plan    │────▶│ Execute  │────▶│ Evaluate │
│  Step    │     │  Tools   │     │  Result  │
└─────────┘     └──────────┘     └──────────┘
     ▲                                 │
     │          ┌──────────┐           │
     └──────────│ Need more│◀──────────┘
                │  steps?  │
                └──────────┘
                     │ No
                     ▼
               ┌──────────┐
               │ Respond  │
               └──────────┘
```

Key features:
- **Multi-step planning:** Breaks complex requests into steps
- **Parallel tool execution:** Runs independent tool calls concurrently
- **Error recovery:** Retries failed tool calls with exponential backoff
- **Token budget:** Stops and summarizes if approaching context limits
- **Conversation memory:** Short-term (Redis) + long-term (PostgreSQL)

---

### 3. LLM Provider Layer (`llm/`)

A unified interface so the orchestrator doesn't care which LLM it's talking to:

```python
class BaseLLMProvider(ABC):
    """Abstract base for all LLM providers."""

    @abstractmethod
    async def chat(self, messages: list[Message], tools: list[Tool] = None,
                   stream: bool = False, **kwargs) -> LLMResponse:
        """Send a chat completion request."""
        ...

    @abstractmethod
    async def chat_stream(self, messages: list[Message], tools: list[Tool] = None,
                          **kwargs) -> AsyncIterator[LLMChunk]:
        """Stream a chat completion request."""
        ...

    @abstractmethod
    def get_model_info(self) -> ModelInfo:
        """Return model capabilities, limits, pricing."""
        ...
```

Each provider (OpenAI, Anthropic, Google, Groq, Mistral, Ollama) implements this interface. The router picks one and passes it to the executor.

#### Provider Configuration

```python
# In config.py (expanded)
class LLMConfig(BaseModel):
    openai_api_key: str = ""
    openai_models: list[str] = ["gpt-4o", "gpt-4o-mini", "o3"]

    anthropic_api_key: str = ""
    anthropic_models: list[str] = ["claude-4-sonnet", "claude-4-opus", "claude-4-haiku"]

    google_api_key: str = ""
    google_models: list[str] = ["gemini-2.0-pro", "gemini-2.0-flash"]

    groq_api_key: str = ""
    groq_models: list[str] = ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"]

    mistral_api_key: str = ""
    mistral_models: list[str] = ["mistral-large-latest", "mistral-medium-latest"]

    ollama_base_url: str = "http://localhost:11434"
    ollama_models: list[str] = ["llama3", "codellama"]
```

---

### 4. MCP Integration Layer (`mcp/`)

#### How MCP Works in This Architecture

```
Agent Executor
     │
     │ "I need to search the web and check the user's calendar"
     │
     ▼
MCP Client (app/mcp/client.py)
     │
     ├──── stdio ────▶ Search MCP Server (separate process)
     │                   ├── web_search(query)
     │                   ├── news_search(query, category)
     │                   ├── weather(location)
     │                   └── stock_price(symbol)
     │
     ├──── stdio ────▶ Google Workspace MCP Server
     │                   ├── gmail.search(query)
     │                   ├── gmail.send(to, subject, body)
     │                   ├── calendar.list_events(date_range)
     │                   └── calendar.create_event(...)
     │
     ├──── stdio ────▶ Microsoft MCP Server
     │                   ├── outlook.search(query)
     │                   ├── outlook.send(to, subject, body)
     │                   ├── calendar.list_events(date_range)
     │                   └── calendar.create_event(...)
     │
     └──── stdio ────▶ Media MCP Server
                         ├── image.generate(prompt, style)
                         ├── image.edit(image_url, instructions)
                         ├── video.generate(prompt, duration)
                         └── video.edit(video_url, instructions)
```

#### MCP Tool Registry (`mcp/registry.py`)

At startup, the MCP client connects to all configured MCP servers and calls `tools/list` on each. The registry builds a unified tool catalog:

```python
class ToolRegistry:
    """Discovers and manages tools from all MCP servers."""

    async def discover_all(self) -> dict[str, Tool]:
        """Connect to all MCP servers, list tools, build catalog."""
        # Returns something like:
        # {
        #   "search.web_search": Tool(name="web_search", server="search", schema=...),
        #   "search.news_search": Tool(name="news_search", server="search", schema=...),
        #   "google.gmail_send": Tool(name="gmail_send", server="google_workspace", schema=...),
        #   "microsoft.outlook_send": Tool(name="outlook_send", server="microsoft", schema=...),
        #   "media.image_generate": Tool(name="image_generate", server="media", schema=...),
        #   ...
        # }

    async def execute_tool(self, tool_name: str, arguments: dict) -> Any:
        """Route tool call to correct MCP server and return result."""
        ...
```

The LLM sees these tools and can call them directly. MCP handles serialization, validation, and execution.

---

### 5. MCP Server Details

#### 5a. Search MCP Server

| Tool | Description | Backing API |
|------|-------------|-------------|
| `web_search` | General web search | Brave Search API or SerpAPI |
| `news_search` | News articles by topic/date | NewsAPI or GNews |
| `weather_current` | Current weather for a location | OpenWeatherMap |
| `weather_forecast` | Multi-day forecast | OpenWeatherMap |
| `stock_quote` | Current stock price + change | Alpha Vantage or yfinance |
| `stock_history` | Historical price data | Alpha Vantage or yfinance |
| `currency_convert` | Currency conversion | exchangerate-api |
| `image_search` | Search for images | Brave Search / Google CSE |

#### 5b. Google Workspace MCP Server

| Tool | Description | Google API |
|------|-------------|------------|
| `gmail_search` | Search emails | Gmail API |
| `gmail_read` | Read email by ID | Gmail API |
| `gmail_send` | Send email | Gmail API |
| `gmail_reply` | Reply to thread | Gmail API |
| `gmail_draft` | Create draft | Gmail API |
| `calendar_list_events` | List events in date range | Calendar API |
| `calendar_create_event` | Create new event | Calendar API |
| `calendar_update_event` | Update existing event | Calendar API |
| `calendar_delete_event` | Delete event | Calendar API |
| `drive_search` | Search files | Drive API |
| `drive_read` | Read file content | Drive API |
| `drive_upload` | Upload file | Drive API |

**Auth:** OAuth2 with refresh tokens. The MCP server handles token refresh transparently. Users authorize once via a consent flow, tokens are stored encrypted in the database.

#### 5c. Microsoft Graph MCP Server

| Tool | Description | Graph API |
|------|-------------|-----------|
| `outlook_search` | Search emails | /me/messages |
| `outlook_read` | Read email | /me/messages/{id} |
| `outlook_send` | Send email | /me/sendMail |
| `outlook_reply` | Reply to email | /me/messages/{id}/reply |
| `calendar_list_events` | List events | /me/calendarView |
| `calendar_create_event` | Create event | /me/events |
| `calendar_update_event` | Update event | /me/events/{id} |
| `todo_list` | List tasks | /me/todo/lists |
| `todo_create` | Create task | /me/todo/lists/{id}/tasks |
| `onedrive_search` | Search files | /me/drive/search |

**Auth:** MSAL (Microsoft Authentication Library) OAuth2 with PKCE. Same pattern as Google -- authorize once, refresh automatically.

#### 5d. Media Generation MCP Server

| Tool | Description | Backing Service |
|------|-------------|-----------------|
| `image_generate` | Generate image from text prompt | OpenAI DALL-E 3 or Stable Diffusion XL API |
| `image_edit` | Edit image (inpaint, outpaint, restyle) | OpenAI DALL-E edit or Stability AI |
| `image_upscale` | Upscale image resolution | Stability AI upscale |
| `image_remove_bg` | Remove background | remove.bg API or rembg |
| `video_generate` | Generate video from text/image | Runway ML Gen-3 or OpenAI Sora |
| `video_edit` | Trim, merge, add text overlays | FFmpeg (local) |
| `video_to_gif` | Convert video clip to GIF | FFmpeg (local) |

**Media files:** Stored in S3-compatible storage (AWS S3 or Cloudflare R2). The MCP server returns URLs to the generated/edited media.

---

### 6. Storage Layer

| Store | Purpose | Data |
|-------|---------|------|
| **Redis** | Session state, rate limiting, tool result cache | Conversation context (TTL: 24h), rate limit counters, cached search results (TTL: 15min) |
| **PostgreSQL** | Persistent data | Conversation history, user preferences, OAuth tokens (encrypted), usage/billing logs |
| **S3/R2** | File storage | Generated images, edited videos, uploaded documents |

---

## Implementation Phases

### Phase 1: Core Refactor + Multi-LLM (Week 1-2)

**Goal:** Refactor current code into modular architecture, add multi-LLM support.

- [ ] Restructure `app/` into the proposed directory layout
- [ ] Implement `BaseLLMProvider` interface
- [ ] Implement OpenAI provider (already partially exists)
- [ ] Implement Anthropic provider
- [ ] Implement Google Gemini provider
- [ ] Build the LLM Router with basic routing table
- [ ] Build simple Intent Classifier (keyword-based initially, LLM-based later)
- [ ] Refactor `main.py` into versioned route modules (`/v1/chat`)
- [ ] Add SSE streaming endpoint (`/v1/chat/stream`)
- [ ] Add Redis for session management
- [ ] Write tests for LLM providers and router

**Deliverable:** Multi-LLM chat API with streaming. No external tools yet.

### Phase 2: MCP Framework + Search (Week 3-4)

**Goal:** Implement MCP client infrastructure and the first MCP server (Search).

- [ ] Implement MCP client (`mcp/client.py`)
- [ ] Implement Tool Registry (`mcp/registry.py`)
- [ ] Build Search MCP Server with web search (Brave Search API)
- [ ] Add news search tool (NewsAPI)
- [ ] Add weather tool (OpenWeatherMap)
- [ ] Add finance tools (Alpha Vantage / yfinance)
- [ ] Replace LangChain AgentExecutor with LangGraph-based executor
- [ ] Integrate MCP tools into the agent loop
- [ ] Add parallel tool execution support
- [ ] Write tests for MCP client and search server

**Deliverable:** Agent can search the web, get news, weather, and stock data.

### Phase 3: Google Workspace Integration (Week 5-6)

**Goal:** Full Google Workspace access via MCP.

- [ ] Build Google Workspace MCP Server
- [ ] Implement OAuth2 consent flow + token storage
- [ ] Implement Gmail tools (search, read, send, reply, draft)
- [ ] Implement Calendar tools (list, create, update, delete)
- [ ] Implement Drive tools (search, read, upload)
- [ ] Add encrypted token storage in PostgreSQL
- [ ] Write tests with mocked Google API responses

**Deliverable:** Agent can read/send emails, manage calendar, access Drive.

### Phase 4: Microsoft Integration (Week 7-8)

**Goal:** Full Microsoft 365 access via MCP.

- [ ] Build Microsoft Graph MCP Server
- [ ] Implement MSAL OAuth2 flow + token storage
- [ ] Implement Outlook email tools
- [ ] Implement Calendar tools
- [ ] Implement To-Do / Tasks tools
- [ ] Implement OneDrive tools
- [ ] Handle cross-platform calendar conflicts (Google + Microsoft)
- [ ] Write tests with mocked Graph API responses

**Deliverable:** Agent can manage Microsoft email, calendar, and files.

### Phase 5: Media Generation + Editing (Week 9-10)

**Goal:** Image and video creation/editing capabilities.

- [ ] Build Media MCP Server
- [ ] Implement image generation (DALL-E 3 integration)
- [ ] Implement image editing (inpainting, style transfer)
- [ ] Implement image upscaling and background removal
- [ ] Set up S3/R2 for media file storage
- [ ] Implement async task system for long-running media jobs (`/v1/tasks`)
- [ ] Implement video generation (Runway ML or similar)
- [ ] Implement video editing (FFmpeg wrapper)
- [ ] Write tests for media pipeline

**Deliverable:** Agent can generate/edit images and videos.

### Phase 6: Polish + Production Hardening (Week 11-12)

**Goal:** Production-ready deployment.

- [ ] Add comprehensive error handling across all MCP servers
- [ ] Implement circuit breakers for external API calls
- [ ] Add structured logging (JSON) with correlation IDs
- [ ] Add OpenTelemetry tracing across the full request lifecycle
- [ ] Implement proper rate limiting (per-user, per-endpoint)
- [ ] Add cost tracking and usage analytics dashboard data
- [ ] Security audit: input sanitization, OAuth token encryption, API key rotation
- [ ] Load testing with realistic workloads
- [ ] Write deployment documentation
- [ ] Update Docker and Render/Railway configs for production

**Deliverable:** Production-ready, monitored, and observable system.

---

## Key Technical Decisions

### 1. LangGraph over LangChain AgentExecutor
LangGraph gives explicit control over the agent loop (plan → execute → evaluate → loop or respond). Plain AgentExecutor is a black box. LangGraph lets us add parallel tool execution, budget limits, and custom recovery logic.

### 2. MCP over Custom REST Integrations
Each new service integration is a standalone MCP server with a standard interface. Adding a new integration (e.g., Slack, Notion) means writing a new MCP server -- zero changes to the agent core. This is the plugin architecture.

### 3. SSE over WebSocket for Streaming
SSE is simpler, works over standard HTTP, is supported everywhere, and is sufficient for server-to-client streaming. WebSocket is available as an option for bidirectional communication if needed later.

### 4. Redis + PostgreSQL (Not Just One)
Redis for fast ephemeral data (sessions, cache, rate limits). PostgreSQL for durable data (history, tokens, usage). Each store is used for what it's best at.

### 5. Async Task System for Media
Image/video generation can take 10-60+ seconds. These run as background tasks with polling via `/v1/tasks/{id}`. The frontend shows a progress indicator instead of blocking.

---

## Environment Variables (Complete)

```env
# App
APP_NAME=AI-Agent-Platform
APP_VERSION=1.0.0
DEBUG=false
HOST=0.0.0.0
PORT=8000

# Security
API_KEY=your-api-key
WEBHOOK_SECRET=your-webhook-secret

# LLM Providers
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GOOGLE_API_KEY=AI...
GROQ_API_KEY=gsk_...
MISTRAL_API_KEY=...
OLLAMA_BASE_URL=http://localhost:11434

# Search APIs
BRAVE_SEARCH_API_KEY=...
NEWS_API_KEY=...
OPENWEATHERMAP_API_KEY=...
ALPHA_VANTAGE_API_KEY=...

# Google Workspace
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=...

# Microsoft
MICROSOFT_CLIENT_ID=...
MICROSOFT_CLIENT_SECRET=...
MICROSOFT_TENANT_ID=...
MICROSOFT_REDIRECT_URI=...

# Media
STABILITY_API_KEY=...
RUNWAY_API_KEY=...
REMOVE_BG_API_KEY=...

# Storage
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql://user:pass@localhost:5432/agent
S3_BUCKET=agent-media
S3_ENDPOINT=...
S3_ACCESS_KEY=...
S3_SECRET_KEY=...

# LangFlow (legacy, optional)
LANGFLOW_API_URL=
LANGFLOW_API_KEY=
LANGFLOW_FLOW_ID=
```

---

## Request Flow Example

**User says:** "Check my calendar for tomorrow and if I'm free at 2pm, schedule a meeting with John about the Q1 report. Also search for the latest Q1 earnings data for AAPL."

```
1. Frontend → POST /v1/chat/stream
   Body: { "message": "Check my calendar...", "session_id": "abc123" }

2. Intent Classifier (Haiku, ~100ms):
   → category: "multi_task"
   → required_tools: ["google.calendar_list_events", "google.calendar_create_event", "search.stock_quote"]
   → complexity: "moderate"
   → recommended_llm: "claude-4-sonnet"

3. LLM Router → selects Claude 4 Sonnet

4. Agent Executor (LangGraph):
   Step 1: Plan
     → "I need to: (a) check calendar, (b) search AAPL earnings, (c) possibly create event"
     → (a) and (b) are independent → run in parallel

   Step 2: Execute tools in parallel
     → MCP Client → Google Workspace Server → calendar_list_events(date="2026-02-10")
     → MCP Client → Search Server → web_search(query="AAPL Q1 2026 earnings")

   Step 3: Evaluate results
     → Calendar shows 2pm is free
     → Got AAPL earnings data
     → Need one more step: create the meeting

   Step 4: Execute
     → MCP Client → Google Workspace Server → calendar_create_event(
         title="Q1 Report Discussion with John",
         start="2026-02-10T14:00:00",
         duration=60,
         attendees=["john@company.com"]
       )

   Step 5: Respond to user (streamed via SSE)
     → "I checked your calendar for tomorrow..."

5. SSE stream delivers thinking → tool calls → tool results → response tokens → done
```

---

## Dependencies (Updated requirements.txt)

```
# Web Framework
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
sse-starlette>=2.0.0
python-multipart>=0.0.9

# LLM Providers
openai>=1.50.0
anthropic>=0.39.0
google-generativeai>=0.8.0
groq>=0.11.0
mistralai>=1.0.0
ollama>=0.3.0

# Agent Framework
langgraph>=0.2.0
langchain>=0.3.0
langchain-openai>=0.2.0
langchain-anthropic>=0.2.0
langchain-google-genai>=2.0.0

# MCP
mcp>=1.1.0

# Google Workspace
google-auth>=2.35.0
google-auth-oauthlib>=1.2.0
google-api-python-client>=2.150.0

# Microsoft
msal>=1.31.0
msgraph-sdk>=1.10.0

# Media Processing
Pillow>=10.4.0
ffmpeg-python>=0.2.0

# Storage
redis>=5.0.0
asyncpg>=0.30.0
sqlalchemy[asyncio]>=2.0.0
boto3>=1.35.0

# Utilities
pydantic>=2.9.0
pydantic-settings>=2.6.0
python-dotenv>=1.0.0
httpx>=0.27.0
tenacity>=9.0.0
structlog>=24.4.0

# Testing
pytest>=8.3.0
pytest-asyncio>=0.24.0
pytest-cov>=5.0.0
```
