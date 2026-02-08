import os
import time
from collections import deque
from urllib.parse import urljoin, urlparse, urlunparse
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# --- CONFIGURATION ---
START_URL = "https://editablepsd.xyz"
OUTPUT_FOLDER = "scraped_pages"
WAIT_TIME = 10 

# BLOCK LIST: Strings that indicate a duplicate/useless page variant
IGNORE_SUBSTRINGS = [
    "add-to-cart=", "remove_item=", "orderby=", "filter_", "view=", 
    "share=", "ref=", "checkout", "cart", "my-account", "lost-password",
    "wp-json", "xmlrpc", "feed"
]

def setup_driver():
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless") 
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def normalize_url(url):
    """
    Aggressively cleans URLs to prevent duplicates.
    """
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        path = parsed.path
        
        # Strip 'index.html', 'index.php', and trailing slashes
        if path.endswith("/index.html"): path = path[:-11]
        elif path.endswith("/index.php"): path = path[:-10]
        path = path.rstrip('/')
        
        # Rebuild WITHOUT params, query, or fragment
        return urlunparse((scheme, netloc, path, '', '', ''))
    except Exception:
        return url

def is_valid_page(driver):
    """
    Checks if the currently loaded page is a valid 200 OK page.
    Returns False if it detects a 404 or Error.
    """
    title = driver.title.lower()
    page_source = driver.page_source.lower()
    
    # 1. Check Title for common error messages
    if "page not found" in title or "404" in title or "error" in title:
        return False
        
    # 2. Check content for specific "Nothing Found" headers
    soup = BeautifulSoup(driver.page_source, "html.parser")
    h1 = soup.find('h1')
    if h1 and ("not found" in h1.get_text().lower() or "nothing found" in h1.get_text().lower()):
        return False

    # 3. Check if page is suspiciously empty (e.g. white screen)
    if len(page_source) < 500: # 500 bytes is extremely small for a real page
        return False
        
    return True

def save_html(url, html_content):
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)
    
    parsed = urlparse(url)
    filename = parsed.path.strip("/").replace("/", "_")
    if not filename: filename = "homepage"
    if not filename.endswith(".html"): filename += ".html"
    
    # Sanitize filename length
    if len(filename) > 200: filename = filename[:200] + ".html"
        
    filepath = os.path.join(OUTPUT_FOLDER, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"✅ Saved: {filename}")

def get_links(html_content, base_url):
    soup = BeautifulSoup(html_content, "html.parser")
    links = set()
    for a_tag in soup.find_all("a", href=True):
        href = a_tag['href']
        full_url = urljoin(base_url, href)
        
        # 1. Block List Check
        if any(bad in full_url for bad in IGNORE_SUBSTRINGS): continue
            
        clean_url = normalize_url(full_url)
        
        # 2. Domain & Extension Check
        if clean_url.startswith(START_URL):
            if not any(clean_url.endswith(ext) for ext in ['.jpg', '.png', '.zip', '.pdf', '.css', '.js', '.jpeg']):
                links.add(clean_url)
    return links

def main():
    driver = setup_driver()
    start_clean = normalize_url(START_URL)
    queue = deque([start_clean])
    seen = set([start_clean])
    
    print("Starting VALIDATION scraper...")
    
    try:
        while queue:
            current_url = queue.popleft()
            print(f"Scraping: {current_url}")
            
            try:
                driver.get(current_url)
                time.sleep(WAIT_TIME)
                
                # --- NEW VALIDITY CHECK ---
                if not is_valid_page(driver):
                    print(f"❌ Invalid/404 Page detected. Skipping: {current_url}")
                    continue  # Skip saving and skip getting links
                
                # Only proceed if page is valid
                html = driver.page_source
                save_html(current_url, html)
                
                new_links = get_links(html, current_url)
                for link in new_links:
                    if link not in seen:
                        seen.add(link)
                        queue.append(link)
                
                print(f"Queue: {len(queue)} | Total Found: {len(seen)}")
                
            except Exception as e:
                print(f"⚠️ Error scraping {current_url}: {e}")
                
    except KeyboardInterrupt:
        print("\nStopping scraper...")
    
    finally:
        driver.quit()

if __name__ == "__main__":
    main()