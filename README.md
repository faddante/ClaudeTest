# LangFlow Webhook Agent

A FastAPI-based webhook service that provides access to LangFlow agents via HTTP endpoints.

## Features

- **Webhook Endpoints**: Process messages through LangFlow or LangChain agents via HTTP
- **Dual Mode**: Use LangFlow flows or fall back to direct LangChain agents
- **Signature Verification**: Optional HMAC-SHA256 webhook signature validation
- **Session Support**: Maintain conversation context with session IDs
- **Health Checks**: Built-in health check endpoints for monitoring

## Installation

1. Clone the repository and navigate to the project directory:

```bash
cd ClaudeTest
```

2. Create a virtual environment and activate it:

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Copy the example environment file and configure it:

```bash
cp .env.example .env
# Edit .env with your configuration
```

## Configuration

Configure the application using environment variables or a `.env` file:

| Variable | Description | Default |
|----------|-------------|---------|
| `HOST` | Server host | `0.0.0.0` |
| `PORT` | Server port | `8000` |
| `DEBUG` | Enable debug mode | `false` |
| `LANGFLOW_API_URL` | LangFlow API URL | - |
| `LANGFLOW_API_KEY` | LangFlow API key | - |
| `LANGFLOW_FLOW_ID` | LangFlow flow ID to execute | - |
| `OPENAI_API_KEY` | OpenAI API key for LangChain | - |
| `OPENAI_MODEL` | OpenAI model to use | `gpt-3.5-turbo` |
| `WEBHOOK_SECRET` | Secret for webhook signature verification | - |

## Running the Server

Start the server:

```bash
python -m app.main
```

Or with uvicorn directly:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## API Endpoints

### Health Check

```bash
GET /health
```

### Main Webhook

```bash
POST /webhook
Content-Type: application/json

{
  "message": "Hello, how can you help me?",
  "session_id": "optional-session-id",
  "use_langflow": true,
  "metadata": {}
}
```

### LangFlow-Only Webhook

```bash
POST /webhook/langflow
Content-Type: application/json

{
  "message": "Your message here",
  "session_id": "optional-session-id"
}
```

### LangChain-Only Webhook

```bash
POST /webhook/langchain
Content-Type: application/json

{
  "message": "Your message here"
}
```

## Webhook Response Format

```json
{
  "success": true,
  "output": "The agent's response",
  "data": {
    "additional": "response data"
  },
  "error": null,
  "timestamp": "2024-01-01T12:00:00.000000"
}
```

## Webhook Signature Verification

To enable webhook signature verification:

1. Set the `WEBHOOK_SECRET` environment variable
2. Include the `X-Webhook-Signature` header in requests:

```bash
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Signature: sha256=<computed-signature>" \
  -d '{"message": "Hello"}'
```

The signature is computed as: `sha256=HMAC-SHA256(secret, request_body)`

## Example Usage

### Using curl

```bash
# Basic request
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{"message": "What is 2 + 2?"}'

# With session ID
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{"message": "Remember my name is Alice", "session_id": "user-123"}'
```

### Using Python

```python
import requests

response = requests.post(
    "http://localhost:8000/webhook",
    json={
        "message": "Hello, how can you help me?",
        "session_id": "my-session",
        "use_langflow": True
    }
)

print(response.json())
```

## License

MIT License
