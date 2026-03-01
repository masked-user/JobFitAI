import json
import asyncio
from pathlib import Path

from Scrapper_async.scriptLinkedIn import scrape_async as linkedin_scrape
from Scrapper_async.scriptIndeed import scrape_async as indeed_scrape
from Scrapper_async.scriptGlassdoor  import scrape_async as glassdoor_scrape
from Scrapper_async.scriptBultin  import scrape_async as builtin_scrape
from playwright.async_api import async_playwright


def load_inputs(state: dict) -> dict:
    config_path = Path("config.json")
    with open(config_path) as f:
        config = json.load(f)
    return {
        **state,
        "roles": config["roles"],
        "location": config["location"],
    }


def crawl_all_sites(state: dict) -> dict:
    roles = state["roles"]

    async def run_all():
        linkedin_jobs, indeed_jobs, glassdoor_jobs, builtin_jobs = await asyncio.gather(
            linkedin_scrape(roles),
            indeed_scrape(roles),
            glassdoor_scrape(roles),
            builtin_scrape(),
            return_exceptions=True
        )
        return linkedin_jobs, indeed_jobs, glassdoor_jobs, builtin_jobs

    results = asyncio.run(run_all())

    all_jobs = []
    for source, result in zip(["linkedin", "indeed", "glassdoor", "builtin"], results):
        if isinstance(result, Exception):
            print(f"[{source}] Failed: {result}")
        else:
            print(f"[{source}] Collected {len(result)} jobs")
            all_jobs.extend(result)

    # Deduplicate by role_link
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        key = job.get("role_link", "")
        if key and key not in seen:
            seen.add(key)
            unique_jobs.append(job)
        elif not key:
            unique_jobs.append(job)

    print(f"[Agent2] Total unique jobs: {len(unique_jobs)}")
    return {**state, "raw_jobs": unique_jobs}


def fetch_job_descriptions(state: dict) -> dict:
    jobs = state["raw_jobs"]

    async def fetch_all():
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            for i, job in enumerate(jobs):
                link = job.get("role_link", "")
                if not link:
                    job["job_description"] = ""
                    continue
                try:
                    # Use a fresh page per job — avoids context destroyed from redirects
                    job_page = await context.new_page()
                    try:
                        await job_page.goto(link, timeout=30000, wait_until="domcontentloaded")
                        # Wait for any redirect/auth wall to settle
                        await asyncio.sleep(2)

                        desc = ""
                        for selector in [
                            "div.description__text",
                            "div#jobDescriptionText",
                            "div[class*='JobDetails_jobDescription']",
                            "div[data-id='job-description']",
                            "div[class*='description']",
                            "div[class*='job-detail']",
                            "main",
                        ]:
                            try:
                                el = await job_page.query_selector(selector)
                                if el:
                                    desc = (await el.inner_text()).strip()
                                    if len(desc) > 100:  # ignore tiny/empty matches
                                        break
                            except Exception:
                                continue

                        job["job_description"] = desc
                        print(f"[JD] ({i+1}/{len(jobs)}) {job['role_name']} @ {job['company']} — {len(desc)} chars")

                    finally:
                        await job_page.close()

                except Exception as e:
                    print(f"[JD] Failed for {link}: {e}")
                    job["job_description"] = ""

                await asyncio.sleep(1.5)

            await browser.close()
        return jobs

    updated_jobs = asyncio.run(fetch_all())
    return {**state, "raw_jobs": updated_jobs}


def save_raw_jobs(state: dict) -> dict:
    output_path = Path("output/raw_jobs.json")
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(state["raw_jobs"], f, indent=2)
    print(f"[Agent2] Saved {len(state['raw_jobs'])} jobs to {output_path}")
    return {**state, "output_path": str(output_path)}