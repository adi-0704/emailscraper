import re
import time
import pandas as pd
from playwright.sync_api import sync_playwright
import os

def scrape_influencers(queries, target_count=100):
    scraped_data = []
    seen_handles = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={'width': 1280, 'height': 800}
        )
        page = context.new_page()

        phone_regex = re.compile(r'(\+91[\-\s]?|91[\-\s]?|0)?\d{5}[\-\s]?\d{5}')

        print("\n>>> ACTION REQUIRED: Navigating to Google. Please solve any CAPTCHAs if they appear.")
        page.goto("https://www.google.com/")
        print(">>> Waiting 30 seconds for you to solve the CAPTCHA...")
        page.wait_for_timeout(30000)

        for query in queries:
            print(f"\nSearching Google for: {query}")
            # Try to click the search box normally
            try:
                page.locator('textarea[name="q"], input[name="q"]').fill(query)
            except:
                # If the selector fails, just go to the URL directly
                page.goto(f"https://www.google.com/search?q={query.replace(' ', '+')}")
                page.wait_for_timeout(2000)
            else:
                page.keyboard.press("Enter")
                
            time.sleep(3)

            page_num = 1
            while len(scraped_data) < target_count:
                print(f"  Parsing search results, Page {page_num}...")
                
                # Extract all search result items
                page.wait_for_selector('a', timeout=10000)
                # Take a debug HTML dump
                html_content = page.content()
                with open(f"google_debug_page_{page_num}.html", "w", encoding="utf-8") as f:
                    f.write(html_content)
                
                # Fetch all hrefs first to debug
                all_links = page.evaluate("() => Array.from(document.querySelectorAll('a')).map(a => a.href)")
                insta_links = [l for l in all_links if 'instagram.com/' in l and not 'google.com' in l]
                print(f"  Found {len(insta_links)} instagram links on this page via JS.")

                # Use a more lenient locator
                results = page.locator('a')
                count = results.count()

                for i in range(count):
                    try:
                        result = results.nth(i)
                        
                        # Get URL and snippet
                        link = result.get_attribute('href')
                        if not link or 'instagram.com/' not in link or 'google.com/url' in link:
                            continue
                            
                        # Extract handles from URLs (e.g. instagram.com/username)
                        match = re.search(r'instagram\.com/([^/?]+)', link)
                        if not match:
                            continue
                            
                        handle = match.group(1).lower().strip()
                        if handle in seen_handles or handle in ['p', 'explore', 'tags', 'reel', 'reels', 'stories']:
                            continue
                            
                        # Try to get text context around the link
                        parent = result.locator('xpath=..')
                        for _ in range(3):
                            if parent.count() == 0: break
                            full_text = parent.text_content()
                            if full_text and len(full_text) > 20:
                                break
                            parent = parent.locator('xpath=..')
                            
                        title_text = result.text_content()
                        name = title_text.split("(@")[0].split("·")[0].split("-")[0].split("...")[0].strip() if title_text else handle
                        
                        snippet_text = full_text if 'full_text' in locals() else ""
                        
                        # Search for phone numbers
                        # Indian phone number patterns
                        phone_regex = re.compile(r'(?:(?:\+|0{0,2})91[\-\s]?)?[789]\d{9}|(?:(?:\+|0{0,2})91[\-\s]?)?[6789]\d{2}[\-\s]?\d{3}[\-\s]?\d{4}')
                        phone_match = phone_regex.search(snippet_text)
                        phone_number = phone_match.group(0).strip() if phone_match else ""

                        record = {
                            "Name": name,
                            "Instagram Handle": handle,
                            "Phone Number": phone_number,
                            "Source URL": link
                        }
                        
                        scraped_data.append(record)
                        seen_handles.add(handle)
                        
                        # Save incrementally
                        df = pd.DataFrame([record])
                        df.to_csv("delhi_ncr_influencers.csv", mode='a', header=not os.path.exists('delhi_ncr_influencers.csv'), index=False)
                        
                        print(f"    -> Found: {name} | @{handle} | Phone: {phone_number if phone_number else 'N/A'}")
                        
                        if len(scraped_data) >= target_count:
                            break
                            
                    except Exception as e:
                        print(f"Error parsing a result: {e}")
                        continue
                
                if len(scraped_data) >= target_count:
                    break
                    
                # Click "Next" page in Google search
                next_button = page.locator('a#pnnext')
                if next_button.count() > 0:
                    next_button.click()
                    time.sleep(3)
                    page_num += 1
                else:
                    print(f"  No more pages for query '{query}'. Moving to next query.")
                    break # Break out of the while loop and move to next query

        context.close()
        browser.close()
        
    return scraped_data

if __name__ == "__main__":
    if os.path.exists("delhi_ncr_influencers.csv"):
        os.remove("delhi_ncr_influencers.csv")

    search_queries = [
        'site:instagram.com "food blogger" "Delhi"',
        'site:instagram.com "foodie" "Delhi" OR "Gurgaon" OR "Noida"',
        'site:instagram.com "food influencer" "Delhi NCR"',
        'site:instagram.com "foodvlogger" "Gurgaon"',
        'site:instagram.com "delhi food guide" OR "delhi cafes"'
    ]

    print("Starting Instagram Influencer Scraper via Google Dorking...")
    results = scrape_influencers(search_queries, target_count=150)
    print(f"\nFinished! Extracted {len(results)} unique influencer accounts.")
