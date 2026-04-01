# Resume Ranker AI

AI-assisted shortlist app for comparing 2 to 5 resumes against a job description.

## Features

- Upload one job description and 2-5 resumes
- Supports PDF and TXT resumes
- Ranks candidates with a score, shortlist verdict, strengths, gaps, and a brief reason
- Uses OpenAI when `OPENAI_API_KEY` is configured
- Falls back to local scoring when no API key is present

## Tech Stack

- FastAPI backend
- Vanilla HTML, CSS, and JavaScript frontend
- PyPDF2 for PDF text extraction
- OpenAI API for optional AI-based ranking

## Setup

1. Install Python 3.10+.
2. Clone this repository.
3. Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

4. Optional: configure OpenAI for AI ranking.

```powershell
$env:OPENAI_API_KEY="your_api_key_here"
```

5. Start the app:

```powershell
python -m uvicorn app.main:app --reload
```

6. Open https://resume-ranker-ai-5pof.onrender.com

## How To Use

1. Paste the frontend developer job description.
2. Upload 2 to 5 resumes in PDF or TXT format.
3. Click `Rank Candidates`.
4. Review the ranked list, score, reason, strengths, and gaps.

You can also use the built-in demo buttons on the homepage to test the app quickly without uploading files.

## Notes

- PDF and TXT resumes are supported in the current version.
- DOCX resumes are not enabled yet.
- If `OPENAI_API_KEY` is not set, the app still works using local scoring logic.
