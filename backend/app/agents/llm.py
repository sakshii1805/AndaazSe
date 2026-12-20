"""One place that talks to a model. Strands Agents first, plain OpenAI SDK as a fallback."""
from __future__ import annotations

import base64
import logging
from typing import Any, Callable, List, Optional

from app.agents.agent_logic import parse_json_block

logger = logging.getLogger(__name__)

# Tests (or a different provider) can replace the model call:  fn(name, system, prompt, images) -> JSON
_RUNNER_OVERRIDE: Optional[Callable[[str, str, str, List[bytes]], Any]] = None


def set_runner_override(fn: Optional[Callable[[str, str, str, List[bytes]], Any]]) -> None:
    global _RUNNER_OVERRIDE
    _RUNNER_OVERRIDE = fn


def _build_strands_model(settings: Any):
    provider = (settings.strands_model_provider or "openai").lower()
    if provider == "bedrock":
        from strands.models import BedrockModel  # type: ignore

        return BedrockModel(model_id=settings.bedrock_model_id, region_name=settings.aws_region)
    from strands.models.openai import OpenAIModel  # type: ignore

    return OpenAIModel(client_args={"api_key": settings.openai_api_key}, model_id=settings.openai_llm_model)


def _call_strands(settings: Any, system: str, prompt: str, images: List[bytes], tools: Optional[list]) -> str:
    from strands import Agent  # type: ignore

    agent = Agent(
        model=_build_strands_model(settings),
        system_prompt=system,
        tools=tools or [],
        callback_handler=None,  # no console streaming inside the API server
    )
    if images:
        content: List[dict] = [{"text": prompt}]
        content += [{"image": {"format": "jpeg", "source": {"bytes": b}}} for b in images]
        return str(agent(content))
    return str(agent(prompt))


def _call_openai(settings: Any, system: str, prompt: str, images: List[bytes]) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    user_content: Any = prompt
    if images:
        user_content = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}}
            for b in images
        ]
    resp = client.chat.completions.create(
        model=settings.openai_llm_model,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user_content}],
    )
    return resp.choices[0].message.content or ""


def run_json_agent(
    name: str,
    system_prompt: str,
    user_prompt: str,
    *,
    tools: Optional[list] = None,
    images: Optional[List[bytes]] = None,
    retries: int = 1,
) -> Optional[Any]:
    """Run one agent and return parsed JSON, or None if it could not produce valid JSON."""
    images = images or []
    if _RUNNER_OVERRIDE is not None:
        return _RUNNER_OVERRIDE(name, system_prompt, user_prompt, images)

    from app.agents.tools import STRANDS_SDK_AVAILABLE
    from app.config import get_settings

    settings = get_settings()
    if not settings.openai_configured:
        return None

    prompt = user_prompt
    for attempt in range(retries + 1):
        try:
            if STRANDS_SDK_AVAILABLE and settings.strands_enabled:
                try:
                    text = _call_strands(settings, system_prompt, prompt, images, tools)
                except Exception as exc:  # SDK/provider problem: fall back rather than fail the recipe
                    logger.warning("[%s] Strands call failed (%s); using OpenAI SDK", name, exc)
                    text = _call_openai(settings, system_prompt, prompt, images)
            else:
                text = _call_openai(settings, system_prompt, prompt, images)
            data = parse_json_block(text)
            if data is not None:
                return data
            prompt = user_prompt + "\n\nYour previous reply was not valid JSON. Reply with ONLY the JSON, no commentary."
        except Exception as exc:
            logger.warning("[%s] attempt %d failed: %s", name, attempt + 1, exc)
    return None
