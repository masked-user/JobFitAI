import json
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv
import requests
from datetime import date

load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

MATCH_PROMPT = """
You are a recruiter assistant. A candidate has {num_resumes} resume profiles and is evaluating a job.

RESUME PROFILES:
{resume_profiles}

JOB TITLE: {role_name}
COMPANY: {company}

FULL JOB DESCRIPTION:
{job_description}

Tasks:
1. Extract all technical keywords, tools, skills and role requirements from the job description
2. Match them against each resume profile's keywords
3. Score each resume as a % of its keywords found in the JD

Return ONLY a valid JSON object, no markdown, no explanation:
{{
  "jd_keywords": ["keyword1", "keyword2", "..."],
  "best_resume_match": "<role name>",
  "match_scores": {{{score_keys}}},
  "matched_keywords": ["keywords from best resume found in JD"],
  "missing_keywords": ["keywords from best resume NOT in JD"],
  "reason": "<2 sentence explanation of best match and score>"
}}
"""


def get_resume_map(keywords) -> dict:
    if isinstance(keywords, list):
        return {e["role"]: e["keywords"] for e in keywords}
    elif isinstance(keywords, dict) and "resumes" in keywords:
        return {
            role: (
                data.get("skills", []) + data.get("tools", []) +
                data.get("frameworks", []) + data.get("languages", [])
            )
            for role, data in keywords["resumes"].items()
        }
    elif isinstance(keywords, dict):
        return {k: v for k, v in keywords.items() if isinstance(v, list)}
    return {}


def build_resume_profiles(resume_map: dict) -> str:
    profiles = ""
    for role, kws in resume_map.items():
        profiles += f"\n[{role.upper()}]\nKeywords: {', '.join(kws)}\n"
    return profiles


def call_ollama(prompt: str) -> dict:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
    }
    resp = requests.post(OLLAMA_URL, json=payload, timeout=120)
    resp.raise_for_status()
    return json.loads(resp.json().get("response", "{}"))


def load_inputs(state: dict) -> dict:
    raw_jobs_path = Path("output/raw_jobs.json")
    keywords_path = Path("keyword.json")

    with open(raw_jobs_path) as f:
        raw_jobs = json.load(f)
    with open(keywords_path) as f:
        keywords = json.load(f)

    print(f"[Agent3] Loaded {len(raw_jobs)} jobs")
    return {**state, "raw_jobs": raw_jobs, "keywords": keywords}


def match_jobs(state: dict) -> dict:
    jobs = state["raw_jobs"]
    keywords = state["keywords"]
    resume_map = get_resume_map(keywords)
    role_names = list(resume_map.keys())
    resume_profiles = build_resume_profiles(resume_map)
    score_keys = ", ".join(f'"{r}": <0-100>' for r in role_names)
    empty_scores = {r: 0 for r in role_names}

    results = []

    for i, job in enumerate(jobs):
        jd = job.get("job_description", "").strip()

        if not jd:
            job["match"] = {
                "jd_keywords": [],
                "best_resume_match": "unknown",
                "match_scores": empty_scores,
                "matched_keywords": [],
                "missing_keywords": [],
                "reason": "No job description available."
            }
            results.append(job)
            continue

        prompt = MATCH_PROMPT.format(
            num_resumes=len(resume_map),
            resume_profiles=resume_profiles,
            role_name=job.get("role_name", ""),
            company=job.get("company", ""),
            job_description=jd,
            score_keys=score_keys,
        )

        try:
            result = call_ollama(prompt)
            best = result.get("best_resume_match", "unknown")
            score = result.get("match_scores", {}).get(best, 0)
            job["match"] = {
                "jd_keywords":       result.get("jd_keywords", []),
                "best_resume_match": best,
                "match_scores":      result.get("match_scores", empty_scores),
                "matched_keywords":  result.get("matched_keywords", []),
                "missing_keywords":  result.get("missing_keywords", []),
                "reason":            result.get("reason", "")
            }
            print(f"[Agent3] ({i+1}/{len(jobs)}) {job['role_name']} @ {job['company']} → {best} {score}%")

        except Exception as e:
            print(f"[Agent3] Ollama failed job {i+1}: {e}")
            job["match"] = {
                "jd_keywords": [],
                "best_resume_match": "unknown",
                "match_scores": empty_scores,
                "matched_keywords": [],
                "missing_keywords": [],
                "reason": f"Error: {str(e)}"
            }

        results.append(job)

    sorted_jobs = sorted(
        results,
        key=lambda j: max(j.get("match", {}).get("match_scores", {}).values() or [0]),
        reverse=True
    )
    top = max(sorted_jobs[0].get("match", {}).get("match_scores", {}).values() or [0])
    print(f"[Agent3] Done. Top score: {top}%")
    return {**state, "matched_jobs": sorted_jobs}


def save_matched_jobs(state: dict) -> dict:
    today = date.today().isoformat()          # e.g. "2026-02-26"
    filename = f"{today}-jobs.json"           # or "-matched_jobs.json" if you prefer
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / filename

    with open(output_path, "w") as f:
        json.dump(state["matched_jobs"], f, indent=2)

    # keep old name around so existing tooling/HTML doesn’t break
    with open(output_dir / "matched_jobs.json", "w") as f:
        json.dump(state["matched_jobs"], f, indent=2)

    print(f"[Agent3] Saved {len(state['matched_jobs'])} jobs to {output_path}")
    return {**state, "output_path": str(output_path)}