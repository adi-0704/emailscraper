import pandas as pd
import re
import time
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

OUTPUT_FILE = "all_gurgaon_restaurants_multi.csv"

def extract_from_website(url, page):
    emails = set()
    instagrams = set()
    try:
        page.goto(url, timeout=20000)
        page.wait_for_load_state('domcontentloaded')
        time.sleep(2)  # Allow JS to load
        
        content = page.content()
        soup = BeautifulSoup(content, 'html.parser')
        
        # mailto links & instagram links
        for a in soup.find_all('a', href=True):
            href = a['href']
            if href.startswith('mailto:'):
                email = href.replace('mailto:', '').split('?')[0].strip()
                if email:
                    emails.add(email)
            if 'instagram.com/' in href:
                ig_url = href.split('?')[0].strip()
                if ig_url.endswith('/'):
                    ig_url = ig_url[:-1]
                handle = ig_url.split('/')[-1]
                if handle and handle not in ['p', 'reel', 'explore', 'stories', 'tv']:
                    instagrams.add(handle)
                
        # regex for emails in text
        text = soup.get_text(separator=' ')
        found_emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
        for e in found_emails:
            e = e.strip().lower()
            if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp', '.wixpress.com')):
                emails.add(e)
                
    except Exception as e:
        print(f"Error visiting {url}: {e}")
        
    return list(emails), list(instagrams)


def is_aggregator(url):
    aggregators = [
        'zomato.com', 'swiggy.com', 'zoma.to', 'dineout.co.in',
        'magicpin.in', 'eazydiner.com', 'justdial.com', 'tripadvisor.in'
    ]
    for agg in aggregators:
        if agg in url.lower():
            return True
    return False


def scrape_google_maps(query, target_clients=50):
    scraped_data = []
    
    with sync_playwright() as p:
        user_data_dir = "./playwright_profile"
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        search_page = context.pages[0] if len(context.pages) > 0 else context.new_page()
        
        print(f"Searching Google Maps for: {query}")
        
        # Give the user a chance to log in
        search_page.goto("https://accounts.google.com/", timeout=60000)
        print(">>> ACTION REQUIRED: Please log in to your Google Account in the browser window.")
        print(">>> Waiting 60 seconds... (If you are already logged in from a previous run, just wait it out)")
        search_page.wait_for_timeout(60000)
        
        search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
        search_page.goto(search_url, timeout=60000)
        
        print("Waiting for results to load...")
        try:
            search_page.wait_for_selector('a[href*="https://www.google.com/maps/place/"]', timeout=30000)
            time.sleep(5)
        except Exception as e:
            print(f"Error: Could not find any maps listings for this query. Timeout exceeded. Skipping.")
            context.close()
            return scraped_data
        
        processed_urls = set()
        
        feed_locator = search_page.locator('div[aria-label^="Results for"]')
        if feed_locator.count() == 0:
            feed_locator = search_page.locator('div[role="feed"]')
            
        scroll_attempts = 0
        empty_scroll_attempts = 0
        while len(scraped_data) < target_clients and scroll_attempts < 100:
            # Gather current listings
            listings = search_page.locator('a[href*="https://www.google.com/maps/place/"]').all()
            new_listings = []
            for loc in listings:
                url = loc.get_attribute('href')
                if url and url not in processed_urls:
                    new_listings.append(url)
                    processed_urls.add(url)
            
            print(f"Found {len(new_listings)} new listings to process from search page...")
            
            for url in new_listings:
                if len(scraped_data) >= target_clients:
                    break
                    
                print(f"Scraping listing. Current valid count: {len(scraped_data)}/{target_clients}")
                map_page = context.new_page()
                try:
                    map_page.goto(url, timeout=30000)
                    map_page.wait_for_load_state('domcontentloaded')
                    time.sleep(2)
                    
                    name_element = map_page.locator('h1').first
                    name = name_element.inner_text() if name_element.count() > 0 else "Unknown Name"
                    
                    phone_element = map_page.locator('button[data-item-id^="phone:tel:"]')
                    phone = ""
                    if phone_element.count() > 0:
                        phone = phone_element.first.inner_text()
                        phone = phone.replace('\ue0b0', '').replace('\n', '').strip()
                            
                    website_element = map_page.locator('a[data-item-id="authority"]')
                    website_url = website_element.get_attribute('href') if website_element.count() > 0 else ""
                    
                    emails = []
                    instagrams = []
                    
                    if website_url:
                        if 'instagram.com' in website_url.lower():
                            ig_url = website_url.split('?')[0].strip()
                            if ig_url.endswith('/'):
                                ig_url = ig_url[:-1]
                            handle = ig_url.split('/')[-1]
                            if handle and handle not in ['p', 'reel', 'explore', 'stories', 'tv']:
                                instagrams.append(handle)
                        elif not is_aggregator(website_url):
                            print(f"  Visiting website: {website_url}")
                            website_page = context.new_page()
                            emails, instagrams = extract_from_website(website_url, website_page)
                            website_page.close()
                        else:
                            print(f"  Skipping aggregator: {website_url}")
                            map_page.close()
                            continue  # skip aggregator listings
                    
                    # Only add if we found at least an email
                    if emails:
                        record = {
                            'Company Name': name,
                            'Email ID': ", ".join(emails),
                            'Instagram Handle Name': ", ".join(instagrams) if instagrams else "",
                            'Phone Number': phone
                        }
                        scraped_data.append(record)
                        
                        # Save to CSV immediately (append mode)
                        df = pd.DataFrame([record])
                        df.to_csv(
                            OUTPUT_FILE,
                            mode='a',
                            header=not pd.io.common.file_exists(OUTPUT_FILE),
                            index=False
                        )
                        
                        print(f"  -> Added {name}! (Saved to CSV)")
                    else:
                        print(f"  -> Skipped {name} (No valid email found)")
                        
                except Exception as e:
                    print(f"Error processing listing: {e}")
                
                finally:
                    map_page.close()
                    
            # Scroll down
            if len(scraped_data) < target_clients:
                print("Scrolling...")
                
                if len(new_listings) == 0:
                    empty_scroll_attempts += 1
                else:
                    empty_scroll_attempts = 0
                    
                if empty_scroll_attempts >= 5:
                    print(f"No new listings after 5 scroll attempts. Moving to next search query.")
                    break
                    
                last_listing = search_page.locator('a[href*="https://www.google.com/maps/place/"]').last
                if last_listing.count() > 0:
                    try:
                        last_listing.focus()
                        last_listing.hover()
                    except:
                        pass
                
                for _ in range(3):
                    search_page.keyboard.press('PageDown')
                    time.sleep(1)
                scroll_attempts += 1
                        
        context.close()
        
    return scraped_data


if __name__ == "__main__":
    import os

    # Multiple Gurgaon-specific queries to hit 250+ records
    queries = [
        "restaurants in gurgaon",
        "fine dining in gurgaon",
        "restaurants in DLF Cyber City gurgaon",
        "restaurants in Golf Course Road gurgaon",
        "restaurants in MG Road gurgaon",
        "cafes in gurgaon",
        "pubs and bars in gurgaon",
        "fast food restaurants in gurgaon",
        "restaurants in Sohna Road gurgaon",
        "restaurants in Sector 29 gurgaon",
    ]

    total_scraped = 0
    for query in queries:
        print(f"\n--- Starting search for: {query} ---")
        data = scrape_google_maps(query, target_clients=50)  # 50 per query x 10 queries = 500 potential
        total_scraped += len(data)
        print(f"--- Finished '{query}': got {len(data)} records. Total so far: {total_scraped} ---")
        
        if total_scraped >= 250:
            print(f"\nTarget of 250 records reached! Stopping early.")
            break

    print(f"\nScraping complete! Saved {total_scraped} valid records to {OUTPUT_FILE}")
