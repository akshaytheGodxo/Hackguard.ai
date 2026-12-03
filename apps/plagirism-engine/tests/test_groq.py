import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

sys.path.insert(0, str(ROOT))

from app.ai_explainer import explain_repository_analysis


async def main():
    sample_analysis = {
        "repository_similarity": 0.87,
        "risk_level": "HIGH",
        "files_analyzed": {
            "repository_a": 12,
            "repository_b": 14
        },
        "matched_files": [
            {
                "file_a": "src/main.cpp",
                "file_b": "src/main.cpp",
                "similarity": 0.94
            }
        ]
    }

    result = await explain_repository_analysis(
        sample_analysis
    )

    print(result)


asyncio.run(main())