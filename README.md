# File Processor

A FastAPI backend that lets users upload files and ask questions about them via a chat interface. An AI agent pipeline — built with LangGraph — processes each request by inspecting the uploaded files, planning a set of steps, and routing work to specialized agents (analyzer, code generator, evaluator) to produce a response.

Files are stored in cloud object storage (S3-compatible). Conversations are organized into persistent threads, so context is maintained across multiple messages.

## Stack

- **FastAPI** — HTTP API
- **LangGraph** — multi-agent orchestration
- **Anthropic / OpenAI / Google GenAI** — LLM backends
- **SQLite + SQLAlchemy** — thread persistence
- **boto3** — cloud file storage

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env  # fill in API keys and storage credentials
python main.py
```
