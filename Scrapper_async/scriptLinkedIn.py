import asyncio
import random
from playwright.async_api import async_playwright

BASE_URL = (
    "https://www.linkedin.com/jobs/search/"
    "?keywords={role}"
    "&location=United+States"
    "&f_TPR=r86400"
    "&sortBy=DD"
    "&position=1&pageNum=0"
)


async def scrape_role(page, role: str, max_pages: int = 3) -> list:
    jobs = []
    url = BASE_URL.format(role=role.replace(" ", "+"))

    try:
        await page.goto(url, timeout=60000)
        await page.wait_for_selector("div.base-card", timeout=15000)
    except Exception as e:
        print(f"[LinkedIn] Failed to load page for '{role}': {e}")
        return jobs

    for page_number in range(max_pages):
        # Scroll to bottom to trigger lazy-load
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(1.5, 2.5))

        cards = await page.query_selector_all("div.base-card")
        print(f"[LinkedIn] '{role}' page {page_number + 1} → {len(cards)} cards")

        for card in cards:
            try:
                title_el   = await card.query_selector("h3.base-search-card__title")
                company_el = await card.query_selector("h4.base-search-card__subtitle")
                link_el    = await card.query_selector("a.base-card__full-link")
                date_el    = await card.query_selector("time")

                title   = (await title_el.inner_text()).strip()   if title_el   else ""
                company = (await company_el.inner_text()).strip() if company_el else "Unknown"
                link    = await link_el.get_attribute("href")     if link_el    else ""
                date    = await date_el.get_attribute("datetime") if date_el    else ""

                if not title or not link:
                    continue

                jobs.append({
                    "company":      company,
                    "role_name":    title,
                    "source":       "linkedin",
                    "role_link":    link.split("?")[0],
                    "posted_date":  date,
                })
            except Exception as e:
                print(f"[LinkedIn] Card parse error: {e}")
                continue

        # Pagination
        next_button = await page.query_selector("button[aria-label='Next']")
        if not next_button:
            break
        await next_button.click()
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
            await asyncio.sleep(random.uniform(4, 8))  # delay between roles

        await browser.close()

    # Deduplicate by link
    seen = set()
    unique = []
    for job in all_jobs:
        if job["role_link"] not in seen:
            seen.add(job["role_link"])
            unique.append(job)

    print(f"[LinkedIn] Total unique jobs: {len(unique)}")
    return unique


def scrape(roles: list, location: str = "United States") -> list:
    """Sync wrapper called by nodes.py"""
    return asyncio.run(scrape_async(roles))


# Quick test
if __name__ == "__main__":
    results = asyncio.run(scrape_async(["AI Engineer", "Fullstack Engineer"]))
    for j in results[:5]:
        print(j)
    print(f"\nTotal: {len(results)}")