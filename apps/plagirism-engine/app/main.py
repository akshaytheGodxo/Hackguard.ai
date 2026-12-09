import os
import secrets
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from app.ai_explainer import explain_repository_analysis
from app.detector import analyze_pair
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    BatchAnalyzeRequest,
    BatchAnalyzeResponse,
)
from dotenv import load_dotenv
from app.repository.parser import parse_repository_zip
from app.similarity.repository import compare_repositories

import judge0

load_dotenv()
app = FastAPI(
    title="HackGuard Plagiarism Engine",
    description="Code similarity analysis API",
    version="0.1.0",
)

MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MB


UPLOAD_ROOT = Path(
    os.getenv("PROJECT_UPLOAD_DIR", "./uploads")
).resolve()

storage_dir = UPLOAD_ROOT / "project-submissions"
storage_dir.mkdir(parents=True, exist_ok=True)



@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "plagiarism-engine",
    }



@app.post("/upload/project")
async def upload_project(
    file: UploadFile = File(...),
    x_upload_secret: str = Header(...)
):
    expected_secret = os.getenv("PROJECT_UPLOAD_SECRET")

    if not expected_secret or not secrets.compare_digest(
        x_upload_secret, expected_secret
    ):
        raise HTTPException(status_code=401, detail="Unauthorized")

    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="ZIP files only")

    content = await file.read(50 * 1024 * 1024 + 1)

    if not content or len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Invalid ZIP size")

    signature = content[:4]

    if (
        signature[:2] != b"PK"
        or signature[2] not in (0x03, 0x05, 0x07)
        or signature[3] not in (0x04, 0x06, 0x08)
    ):
        raise HTTPException(status_code=400, detail="Invalid ZIP archive")

    filename = f"{secrets.token_hex(16)}.zip"

    destination = storage_dir / filename
    destination.write_bytes(content)

    return {
        "message": "Project uploaded successfully",
        "projectZipKey": f"project-submissions/{filename}"
    }

@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    return analyze_pair(request)


@app.post("/analyze/batch", response_model=BatchAnalyzeResponse)
def analyze_batch(request: BatchAnalyzeRequest):
    target = request.target

    if any(
        c.participant_id == target.participant_id
        for c in request.candidates
    ):
        raise HTTPException(
            status_code=400,
            detail="Candidates must be different participants",
        )

    results = []

    for candidate in request.candidates:
        pair = AnalyzeRequest(
            submission_a=target,
            submission_b=candidate,
        )
        results.append(analyze_pair(pair))

    return BatchAnalyzeResponse(
        target_submission_id=target.submission_id,
        results=results,
    )



@app.post("/analyze/repository")
async def analyze_repository(
    repository_a: UploadFile = File(
        ..., json_schema_extra={"format": "binary"}
    ),
    repository_b: UploadFile = File(
        ..., json_schema_extra={"format": "binary"}
    ),
):
    if not repository_a.filename or not repository_b.filename:
        raise HTTPException(
            status_code=400,
            detail="Both repository ZIP files are required",
        )

    if not repository_a.filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=400,
            detail="Repository A must be a ZIP file",
        )

    if not repository_b.filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=400,
            detail="Repository B must be a ZIP file",
        )

    zip_a = await repository_a.read(MAX_UPLOAD_SIZE + 1)
    zip_b = await repository_b.read(MAX_UPLOAD_SIZE + 1)

    if len(zip_a) > MAX_UPLOAD_SIZE or len(zip_b) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Repository ZIP files must be smaller than 20 MB",
        )

    try:
        files_a = parse_repository_zip(zip_a)
        files_b = parse_repository_zip(zip_b)

        comparison = compare_repositories(files_a, files_b)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    score = comparison.repository_similarity

    if score >= 0.70:
        risk = "high"
    elif score >= 0.35:
        risk = "medium"
    else:
        risk = "low"

    matched_files = [
        {
            "file_a": match.file_a,
            "file_b": match.file_b,
            "language": match.language,
            "similarity": match.similarity,
        }
        for match in comparison.file_matches
    ]

    # Build the original analysis report.
    analysis = {
        "repository_similarity": score,
        "risk_level": risk,
        "files_analyzed": {
            "repository_a": len(files_a),
            "repository_b": len(files_b),
        },
        "matched_files": matched_files,
    }

    # Generate AI explanation.
    ai_explanation = None
    ai_explanation_error = None

    try:
        ai_explanation = await explain_repository_analysis(analysis)

    except Exception as error:
        # AI failure must not break the actual plagiarism analysis.
        print(f"AI explanation failed: {error}")
        ai_explanation_error = "AI explanation is currently unavailable"

    return {
        "message": "Repository analysis completed",
        "repository_a": repository_a.filename,
        "repository_b": repository_b.filename,
        **analysis,
        "ai_explanation": ai_explanation,
        "ai_explanation_error": ai_explanation_error,
    }
