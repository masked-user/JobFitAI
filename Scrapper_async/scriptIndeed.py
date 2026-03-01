import asyncio
import random
from playwright.async_api import async_playwright

BASE_URL = (
    "https://www.indeed.com/jobs"
    "?q={role}"
    "&l=United+States"
    "&fromage=1"
    "&sort=date"
)


async def scrape_role(page, role: str, max_pages: int = 3) -> list:
    jobs = []
    url = BASE_URL.format(role=role.replace(" ", "+"))

    try:
        await page.goto(url, timeout=60000)
        await page.wait_for_selector("div.job_seen_beacon", timeout=15000)
    except Exception as e:
        print(f"[Indeed] Failed to load page for '{role}': {e}")
        return jobs

    for page_number in range(max_pages):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(1.5, 2.5))

        cards = await page.query_selector_all("div.job_seen_beacon")
        print(f"[Indeed] '{role}' page {page_number + 1} → {len(cards)} cards")

        for card in cards:
            try:
                title_el   = await card.query_selector("h2.jobTitle a")
                company_el = await card.query_selector("[data-testid='company-name']")
                date_el    = await card.query_selector("[data-testid='myJobsStateDate']")

                title   = (await title_el.inner_text()).strip()   if title_el   else ""
                company = (await company_el.inner_text()).strip() if company_el else "Unknown"
                date    = (await date_el.inner_text()).strip()    if date_el    else ""

                # Build link from data-jk on the anchor
                job_id = await title_el.get_attribute("data-jk") if title_el else ""
                link = f"https://www.indeed.com/viewjob?jk={job_id}" if job_id else ""

                if not title:
                    continue

                jobs.append({
                    "company":     company,
                    "role_name":   title,
                    "source":      "indeed",
                    "role_link":   link,
                    "posted_date": date,
                })
            except Exception as e:
                print(f"[Indeed] Card parse error: {e}")
                continue

        # Pagination — Indeed uses an anchor not a button
        next_link = await page.query_selector("a[data-testid='pagination-page-next']")
        if not next_link:
            break
        await next_link.click()
        await asyncio.sleep(random.uniform(3, 6))

    return jobs


async def scrape_async(roles: list, max_pages: int = 3) -> list:
    all_jobs = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        for role in roles:
            jobs = await scrape_role(page, role, max_pages)
            all_jobs.extend(jobs)
            await asyncio.sleep(random.uniform(4, 8))

        await browser.close()

    # Deduplicate by link
    seen = set()
    unique = []
    for job in all_jobs:
        key = job["role_link"]
        if key and key not in seen:
            seen.add(key)
            unique.append(job)

    print(f"[Indeed] Total unique jobs: {len(unique)}")
    return unique


def scrape(roles: list, location: str = "United States") -> list:
    return asyncio.run(scrape_async(roles))


# if __name__ == "__main__":
#     results = asyncio.run(scrape_async(["AI Engineer", "Fullstack Engineer"]))
#     for j in results[:5]:
#         print(j)
#     print(f"\nTotal: {len(results)}")