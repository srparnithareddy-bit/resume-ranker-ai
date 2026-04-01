import io
import json
import math
import os
import re
from collections import Counter
from typing import Iterable, List, Tuple

from openai import AsyncOpenAI
from pydantic import BaseModel
from PyPDF2 import PdfReader


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "to",
    "with",
    "will",
    "you",
    "your",
    "using",
    "use",
    "hiring",
    "hire",
    "candidate",
    "candidates",
    "role",
    "startup",
    "team",
    "days",
    "experience",
    "developer",
    "engineer",
    "working",
    "build",
    "building",
    "fast",
    "moving",
    "fast-moving",
    "plus",
}

ROLE_KEYWORDS = {
    "react",
    "nextjs",
    "next",
    "typescript",
    "javascript",
    "frontend",
    "front-end",
    "html",
    "css",
    "tailwind",
    "redux",
    "figma",
    "ui",
    "ux",
    "responsive",
    "accessibility",
    "testing",
    "jest",
    "cypress",
    "performance",
    "api",
    "graphql",
}


class RankResult(BaseModel):
    rank: int
    filename: str
    score: float
    verdict: str
    reason: str
    strengths: List[str]
    gaps: List[str]
    match_breakdown: dict


def extract_text(filename: str, content: bytes) -> str:
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if extension == "pdf":
        reader = PdfReader(io.BytesIO(content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif extension in {"txt", "md"}:
        text = content.decode("utf-8", errors="ignore")
    elif extension == "docx":
        raise ValueError("DOCX parsing is not enabled in this setup yet. Please upload PDF or TXT resumes.")
    else:
        raise ValueError(f"Unsupported file type: {filename}. Please upload PDF or TXT resumes.")

    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) < 80:
        raise ValueError(f"Could not extract enough text from {filename}.")
    return cleaned


def tokenize(text: str) -> List[str]:
    return [token for token in re.findall(r"[a-zA-Z][a-zA-Z0-9\-\+#]{1,}", text.lower()) if token not in STOPWORDS]


def top_keywords(text: str, limit: int = 14) -> List[str]:
    tokens = tokenize(text)
    counts = Counter(token for token in tokens if len(token) > 2)
    prioritized = [token for token in ROLE_KEYWORDS if token in counts]
    remaining = [token for token, _ in counts.most_common(limit * 2) if token not in prioritized]
    return (prioritized + remaining)[:limit]


def keyword_overlap(job_tokens: Iterable[str], resume_tokens: Iterable[str]) -> float:
    job_set = set(job_tokens)
    resume_set = set(resume_tokens)
    if not job_set:
        return 0.0
    return len(job_set & resume_set) / len(job_set)


def cosine_similarity(job_tokens: List[str], resume_tokens: List[str]) -> float:
    job_counts = Counter(job_tokens)
    resume_counts = Counter(resume_tokens)
    all_terms = set(job_counts) | set(resume_counts)
    numerator = sum(job_counts[term] * resume_counts[term] for term in all_terms)
    job_norm = math.sqrt(sum(value * value for value in job_counts.values()))
    resume_norm = math.sqrt(sum(value * value for value in resume_counts.values()))
    if not job_norm or not resume_norm:
        return 0.0
    return numerator / (job_norm * resume_norm)


def collect_strengths(job_keywords: List[str], resume_text: str) -> Tuple[List[str], List[str]]:
    lowered = resume_text.lower()
    matched = [keyword for keyword in job_keywords if keyword in lowered]
    prominent = [keyword for keyword in matched if keyword in ROLE_KEYWORDS][:4]
    gaps = [keyword for keyword in job_keywords if keyword not in lowered][:4]
    if not prominent:
        prominent = matched[:4]
    return prominent or ["General alignment with the role requirements"], gaps


def verdict_from_score(score: float) -> str:
    if score >= 85:
        return "Strong shortlist"
    if score >= 70:
        return "Promising fit"
    if score >= 55:
        return "Possible fit"
    return "Low match"


def local_rank(job_description: str, resumes: List[dict]) -> List[RankResult]:
    job_tokens = tokenize(job_description)
    job_keywords = top_keywords(job_description)
    results: List[RankResult] = []

    for item in resumes:
        resume_text = extract_text(item["filename"], item["content"])
        resume_tokens = tokenize(resume_text)

        overlap = keyword_overlap(job_keywords, resume_tokens)
        semantic = cosine_similarity(job_tokens, resume_tokens)
        keyword_hits = sum(1 for keyword in ROLE_KEYWORDS if keyword in resume_text.lower())
        score = min(100.0, round((overlap * 45) + (semantic * 35) + min(keyword_hits, 10) * 2.5 + 10, 1))
        strengths, gaps = collect_strengths(job_keywords, resume_text)
        verdict = verdict_from_score(score)

        reason = (
            f"Resume shows {len(strengths)} strong overlaps with the role, especially "
            f"{', '.join(strengths[:3])}. "
            f"{'Main gap: ' + ', '.join(gaps[:2]) + '.' if gaps else 'Covers most visible requirements.'}"
        )

        results.append(
            RankResult(
                rank=0,
                filename=item["filename"],
                score=score,
                verdict=verdict,
                reason=reason,
                strengths=strengths,
                gaps=gaps,
                match_breakdown={
                    "keyword_overlap": round(overlap * 100, 1),
                    "semantic_similarity": round(semantic * 100, 1),
                    "role_keyword_hits": keyword_hits,
                },
            )
        )

    ordered = sorted(results, key=lambda result: result.score, reverse=True)
    for index, result in enumerate(ordered, start=1):
        result.rank = index
    return ordered


async def openai_rank(job_description: str, resumes: List[dict]) -> List[RankResult]:
    client = AsyncOpenAI()
    prepared = []
    for item in resumes:
        prepared.append({"filename": item["filename"], "text": extract_text(item["filename"], item["content"])[:12000]})

    prompt = {
        "role": "system",
        "content": (
            "You rank resumes for a frontend developer role. Score each resume from 0-100, "
            "sort best to worst, and return strict JSON with fields: rankings[].filename, score, verdict, reason, strengths, gaps, match_breakdown."
        ),
    }
    user_message = {
        "role": "user",
        "content": json.dumps(
            {
                "job_description": job_description,
                "resumes": prepared,
                "instructions": "Keep reasons concise, evidence-based, and useful for HR shortlisting.",
            }
        ),
    }

    response = await client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[prompt, user_message],
    )
    payload = json.loads(response.choices[0].message.content)
    rankings = []
    for index, item in enumerate(payload.get("rankings", []), start=1):
        rankings.append(
            RankResult(
                rank=index,
                filename=item["filename"],
                score=float(item["score"]),
                verdict=item["verdict"],
                reason=item["reason"],
                strengths=item.get("strengths", []),
                gaps=item.get("gaps", []),
                match_breakdown=item.get("match_breakdown", {}),
            )
        )
    if not rankings:
        raise ValueError("The AI model did not return any rankings.")
    return rankings


async def rank_candidates(job_description: str, resumes: List[dict]) -> Tuple[List[RankResult], str]:
    if not job_description or len(job_description.strip()) < 40:
        raise ValueError("Please provide a fuller job description before ranking candidates.")

    if not 2 <= len(resumes) <= 5:
        raise ValueError("Upload between 2 and 5 resumes to compare.")

    if os.getenv("OPENAI_API_KEY"):
        try:
            return await openai_rank(job_description, resumes), "openai"
        except Exception:
            pass

    return local_rank(job_description, resumes), "local"
