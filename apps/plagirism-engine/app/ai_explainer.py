
import os
import json

from groq import AsyncGroq
from pydantic import BaseModel


MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


class RepositoryExplanation(BaseModel):
    summary: str
    key_findings: list[str]
    risk_explanation: str
    recommendations: list[str]
    disclaimer: str


async def explain_repository_analysis(analysis: dict) -> dict:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    client = AsyncGroq(api_key=api_key)

    system_prompt = """
    You are HackGuard AI's repository analysis assistant.

    Explain source-code similarity analysis results to hackathon organizers.

    Rules:
    1. Never modify or invent similarity scores.
    2. Never invent matched files or evidence.
    3. Explain only information present in the supplied data.
    4. High similarity does not automatically prove plagiarism.
    5. Shared templates, libraries, and common implementations
       can produce similarities.
    6. Recommend manual inspection where appropriate.
    7. Use clear, professional language.
    8. Do not claim to have inspected source code yourself.
    """

    response = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": (
                    "Explain this repository analysis:\n"
                    + json.dumps(analysis)
                ),
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "repository_explanation",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string"},
                        "key_findings": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                        "risk_explanation": {"type": "string"},
                        "recommendations": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                        "disclaimer": {"type": "string"},
                    },
                    "required": [
                        "summary",
                        "key_findings",
                        "risk_explanation",
                        "recommendations",
                        "disclaimer",
                    ],
                    "additionalProperties": False,
                },
            },
        },
        temperature=0.3,
        max_completion_tokens=1500,
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError("Groq returned an empty response")

    result = json.loads(content)

    return RepositoryExplanation.model_validate(result).model_dump()
