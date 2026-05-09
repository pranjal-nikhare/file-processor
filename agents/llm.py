"""
agents/llm.py

Shared LLM call used by all agents. Provider is controlled by CHAT_PROVIDER in .env.
"""

from __future__ import annotations
from config.ai import get_anthropic_key, get_openai_key, get_gemini_key, get_chat_provider

_ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-4-6"
_OPENAI_DEFAULT_MODEL = "gpt-5.5"
_GEMINI_DEFAULT_MODEL = "gemini-3.1-pro-preview"

# GEMINI_MODEL=gemini-3-flash-preview
# GEMINI_MODEL=gemini-3.1-pro-preview

async def call_llm(
    messages: list[dict],
    system: str = "",
    model: str | None = None,
    max_tokens: int = 10000,
) -> str:
    provider = get_chat_provider()

    if provider == "anthropic":
        return await _call_anthropic(messages, system, model or _ANTHROPIC_DEFAULT_MODEL, max_tokens)
    elif provider == "openai":
        return await _call_openai(messages, system, model or _OPENAI_DEFAULT_MODEL, max_tokens)
    elif provider == "gemini":
        return await _call_gemini(messages, system, model or _GEMINI_DEFAULT_MODEL, max_tokens)
    else:
        raise ValueError(f"Unsupported CHAT_PROVIDER: '{provider}'. Must be 'anthropic', 'openai', or 'gemini'.")


async def _call_anthropic(
    messages: list[dict],
    system: str,
    model: str,
    max_tokens: int,
) -> str:
    
    print(f"Calling Anthropic with model={model}")
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=get_anthropic_key())

    kwargs: dict = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }

    if system:
        kwargs["system"] = [
            {
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"},
            }
        ]

    response = await client.messages.create(**kwargs)
    return response.content[0].text


async def _call_openai(
    messages: list[dict],
    system: str,
    model: str,
    max_tokens: int,
) -> str:
    print(f"Calling OpenAI with model={model}")

    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=get_openai_key())

    all_messages = []
    if system:
        all_messages.append({"role": "system", "content": system})
    all_messages.extend(messages)

    response = await client.chat.completions.create(
        model=model,
        max_completion_tokens=max_tokens,
        messages=all_messages,
    )
    return response.choices[0].message.content


async def _call_gemini(
    messages: list[dict],
    system: str,
    model: str,
    max_tokens: int,
) -> str:
    
    print(f"Calling Gemini with model={model}")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=get_gemini_key())

    contents = [
        types.Content(
            role=m["role"] if m["role"] != "assistant" else "model",
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]

    config = types.GenerateContentConfig(
        max_output_tokens=max_tokens,
        system_instruction=system or None,
    )

    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )
    return response.text
