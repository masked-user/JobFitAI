import asyncio
import random
from playwright.async_api import async_playwright

URLS = {
    "ai": "https://builtin.com/jobs/remote/hybrid/office/ai-machine-learning/junior/mid-level?daysSinceUpdated=1&country=USA&allLocations=true",
    "financial_ai": "https://builtin.com/jobs/remote/hybrid/office/ai-machine-learning/financial-services/junior/mid-level?daysSinceUpdated=1&country=USA&allLocations=true",
    "sde": "https://builtin.com/jobs/remote/hybrid/office/engineering/software-engineering/junior/mid-level?daysSinceUpdated=1&skills=Python%2CReact%2CTypescript%2CAWS&country=USA&allLocations=true",
}


async def scrape_url(page, label: str, url: str, max_pages: int = 5) -> list:
    jobs = []

    try:
        await page.goto(url, timeout=60000)
        # Wait for actual job links — the real signal that React has rendered
        await page.wait_for_selector("a[href^='/job/']", timeout=20000)
    except Exception as e:
        print(f"[BuiltIn:{label}] Failed to load: {e}")
        return jobs

    for page_number in range(max_pages):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(1.5, 2.5))

        # Each job block is a div containing h2 > a[href^="/job/"]
        job_links = await page.query_selector_all("a[href^='/job/']")
        print(f"[BuiltIn:{label}] page {page_number + 1} → {len(job_links)} job links")

        for link_el in job_links:
            try:
                href  = await link_el.get_attribute("href")
                title = (await link_el.inner_text()).strip()

                # Company is the nearest a[href^="/company/"] sibling — walk up to parent div
                parent = await link_el.evaluate_handle("el => el.closest('div[class]')")
                company_el = await parent.query_selector("a[href^='/company/']")
                company = (await company_el.inner_text()).strip() if company_el else "Unknown"

                # Date — look for text like "Yesterday", "Today", "Xd ago"
                date_el = await parent.query_selector("time, [data-id='job-list-item-date']")
                date = (await date_el.inner_text()).strip() if date_el else ""

                link = f"https://builtin.com{href}"

                if not title or not href:
                    continue

                jobs.append({
                    "company":     company,
                    "role_name":   title,
                    "source":      f"builtin_{label}",
                    "role_link":   link,
                    "posted_date": date,
                })
            except Exception as e:
                print(f"[BuiltIn:{label}] Card parse error: {e}")
                continue

        # Pagination — builtin uses ?page=N in query params
        next_link = await page.query_selector("a[rel='next'], li.next a, a[aria-label='Next page']")
        if not next_link:
            break
        await next_link.click()
        try:
            await page.wait_for_selector("a[href^='/job/']", timeout=10000)
        except Exception:
            break
        await asyncio.sleep(random.uniform(3, 6))

    return jobs


async def scrape_async(max_pages: int = 5) -> list:
    all_jobs = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        for label, url in URLS.items():
            jobs = await scrape_url(page, label, url, max_pages)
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

    print(f"[BuiltIn] Total unique jobs: {len(unique)}")
    return unique


def scrape(roles: list = None, location: str = "United States") -> list:
    return asyncio.run(scrape_async())


# if __name__ == "__main__":
#     results = asyncio.run(scrape_async())
#     for j in results[:5]:
#         print(j)
#     print(f"\nTotal: {len(results)}")