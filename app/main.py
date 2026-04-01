import base64
import os
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.scoring import RankResult, rank_candidates


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


class ResumePayload(BaseModel):
    filename: str
    content_base64: str = Field(..., description="Base64 encoded file content")


class RankRequest(BaseModel):
    job_description: str = Field(..., min_length=40)
    resumes: List[ResumePayload] = Field(..., min_length=2, max_length=5)


class RankResponse(BaseModel):
    rankings: List[RankResult]
    engine: str
    summary: str


app = FastAPI(title="Resume Ranker", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/rank", response_model=RankResponse)
async def rank_resumes(payload: RankRequest) -> RankResponse:
    decoded_resumes = []

    for resume in payload.resumes:
        try:
            raw_bytes = base64.b64decode(resume.content_base64, validate=True)
        except Exception as exc:  # pragma: no cover - defensive validation
            raise HTTPException(status_code=400, detail=f"Invalid file payload for {resume.filename}.") from exc

        if not raw_bytes:
            raise HTTPException(status_code=400, detail=f"{resume.filename} is empty.")

        decoded_resumes.append({"filename": resume.filename, "content": raw_bytes})

    try:
        rankings, engine = await rank_candidates(payload.job_description, decoded_resumes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - API safeguard
        raise HTTPException(status_code=500, detail="Ranking failed. Please try again.") from exc

    summary = (
        "AI-enhanced ranking was used."
        if engine == "openai"
        else "Local semantic-style scoring was used because no OpenAI API key was configured."
    )
    return RankResponse(rankings=rankings, engine=engine, summary=summary)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "openai_configured": bool(os.getenv("OPENAI_API_KEY"))}
