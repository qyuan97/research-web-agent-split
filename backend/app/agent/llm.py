from __future__ import annotations

import json
from typing import List

from app.config import settings
from app.schemas import CrawledDocument, ExtractionPlan


class DeepSeekPlanner:
    """Optional Pydantic AI planner. The app remains usable without an API key."""

    async def refine_plan(
        self,
        user_request: str,
        start_url: str,
        document: CrawledDocument,
        fallback: ExtractionPlan,
    ) -> ExtractionPlan:
        if not settings.deepseek_api_key:
            return fallback

        try:
            from pydantic_ai import Agent  # type: ignore
            from pydantic_ai.models.openai import OpenAIModel  # type: ignore
            from pydantic_ai.providers.deepseek import DeepSeekProvider  # type: ignore

            provider = DeepSeekProvider(api_key=settings.deepseek_api_key)
            model = OpenAIModel(settings.deepseek_model, provider=provider)
            agent = Agent(
                model,
                result_type=ExtractionPlan,
                system_prompt=(
                    "You create conservative web extraction plans. Prefer deterministic link "
                    "patterns and explicit schemas. Do not invent fields that are not requested."
                ),
            )
            link_sample: List[str] = [link.url for link in document.links[:80]]
            prompt = json.dumps(
                {
                    "start_url": start_url,
                    "user_request": user_request,
                    "page_title": document.title,
                    "link_sample": link_sample,
                    "fallback_plan": fallback.dict(),
                },
                ensure_ascii=False,
            )
            result = await agent.run(prompt)
            return result.data
        except Exception:
            return fallback
