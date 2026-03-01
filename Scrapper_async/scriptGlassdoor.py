import asyncio
import random
from playwright.async_api import async_playwright


def build_url(role: str) -> str:
    role_slug = role.lower().replace(" ", "-")
    prefix = "united-states-"
    start = len(prefix)
    end = start + len(role_slug)
    return (
        f"https://www.glassdoor.com/Job/{prefix}{role_slug}-jobs"
        f"-SRCH_IL.0,13_IN1_KO{start},{end}.htm?fromAge=1"
    )


async def scrape_role(page, role: str, max_pages: int = 3) -> list:
    jobs = []
    url = build_url(role)

    try:
        await page.goto(url, timeout=60000)
        await page.wait_for_selector("li[data-test='jobListing']", timeout=15000)
    except Exception as e:
        print(f"[Glassdoor] Failed to load page for '{role}': {e}")
        return jobs

    for page_number in range(max_pages):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(1.5, 2.5))

        cards = await page.query_selector_all("li[data-test='jobListing']")
        print(f"[Glassdoor] '{role}' page {page_number + 1} → {len(cards)} cards")

        for card in cards:
            try:
                title_el   = await card.query_selector("a[data-test='job-title']")
                company_el = await card.query_selector("[data-test='employer-name']")
                date_el    = await card.query_selector("[data-test='job-age']")

                title   = (await title_el.inner_text()).strip()   if title_el   else ""
                company = (await company_el.inner_text()).strip() if company_el else "Unknown"
                date    = (await date_el.inner_text()).strip()    if date_el    else ""
                href    = await title_el.get_attribute("href")    if title_el   else ""
                link    = f"https://www.glassdoor.com{href}" if href and href.startswith("/") else href

                if not title:
                    continue

                jobs.append({
                    "company":     company,
                    "role_name":   title,
                    "source":      "glassdoor",
                    "role_link":   link,
                    "posted_date": date,
                })
            except Exception as e:
                print(f"[Glassdoor] Card parse error: {e}")
                continue

        # Pagination
        next_button = await page.query_selector("button[data-test='pagination-next']")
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

    print(f"[Glassdoor] Total unique jobs: {len(unique)}")
    return unique


def scrape(roles: list, location: str = "United States") -> list:
    return asyncio.run(scrape_async(roles))


# # Quick test
# if __name__ == "__main__":
#     results = asyncio.run(scrape_async(["AI Engineer", "Fullstack Engineer"]))
#     for j in results[:5]:
#         print(j)
#     print(f"\nTotal: {len(results)}")