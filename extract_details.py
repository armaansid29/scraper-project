import os
import re
from bs4 import BeautifulSoup
from collections import Counter
from statistics import mean

# --- NLTK SETUP ---
import nltk
from nltk.corpus import stopwords

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    print("Downloading NLTK stopwords...")
    nltk.download('stopwords')

INPUT_FOLDER = "scraped_pages"
STOP_WORDS = set(stopwords.words('english'))
CUSTOM_STOPWORDS = {"template", "editable", "psd", "file", "download", "product", "sku", "category", "tags", "description", "reviews", "available", "options", "payment", "id", "card", "new", "get", "use", "make", "edit"}
STOP_WORDS.update(CUSTOM_STOPWORDS)

def get_price_robust(soup):
    """
    Finds the most accurate product price using Meta tags, Schema data, and Regex.
    """
    # STRATEGY 1: Check for specific WooCommerce/Schema meta tags (Most Accurate)
    # <meta property="product:price:amount" content="15.00">
    meta_price = soup.find("meta", property="product:price:amount")
    if meta_price and meta_price.get("content"):
        try:
            return float(meta_price["content"])
        except ValueError:
            pass

    # STRATEGY 2: Check for JSON-LD (Structured Data)
    # Many sites put price in a hidden script tag
    import json
    for script in soup.find_all('script', type='application/ld+json'):
        if "offers" in script.text:
            try:
                data = json.loads(script.text)
                # navigate json to find 'price'
                if isinstance(data, dict) and 'offers' in data:
                    offers = data['offers']
                    if isinstance(offers, list):
                        return float(offers[0].get('price', 0))
                    elif isinstance(offers, dict):
                        return float(offers.get('price', 0))
            except:
                pass

    # STRATEGY 3: Fallback to Regex (The "Brute Force" method)
    text = soup.get_text()
    # Matches: $10, $ 10.99, 10 USD, 10.00 EUR
    matches = re.findall(r"(?:\$|USD|EUR)\s?(\d+(?:\.\d{1,2})?)", text)
    if not matches:
        # Try finding number first: 10.00 USD
        matches = re.findall(r"(\d+(?:\.\d{1,2})?)\s?(?:USD|EUR)", text)
    
    if matches:
        prices = []
        for p in matches:
            try:
                prices.append(float(p))
            except ValueError:
                continue
        
        # Filter out obvious mistakes (like 0 or year 2023)
        valid_prices = [p for p in prices if 0.50 < p < 1000]
        
        if valid_prices:
            # If we see multiple prices, the "Sale" price is usually the LOWER one.
            # But we want to avoid $1.00 trial offers if they exist.
            # Let's take the most common price if possible, or the max if we are unsure.
            return max(valid_prices) 
            
    return 0.0

def get_description_robust(soup):
    # 1. Check Meta Description
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content"):
        content = meta_desc.get("content").strip()
        if len(content) > 20: return content

    # 2. Check Headers
    for header in soup.find_all(["h2", "h3", "h4", "strong", "b"]):
        if "description" in header.get_text().lower():
            content = header.find_next("div") or header.find_next("p")
            if content: return content.get_text(separator=" ").strip()

    # 3. Fallback: Longest Paragraph
    paragraphs = soup.find_all("p")
    if paragraphs:
        longest_p = max(paragraphs, key=lambda p: len(p.get_text()))
        text = longest_p.get_text().strip()
        if len(text) > 50: return text
    return ""

def analyze_site_info(files):
    emails = set()
    socials = set()
    payment_methods = set()
    
    # --- CONFIGURATION ---
    # Payment Keywords
    payment_keywords = [
        "paypal", "bitcoin", "crypto", "visa", "mastercard", "amex", 
        "western union", "moneygram", "skrill", "neteller", "perfect money", 
        "webmoney", "advcash", "qiwi", "paysafecard", "bank wire", "transfer",
        "zelle", "cashapp", "venmo", "ethereum", "usdt", "litecoin"
    ]

    # Social Keywords (Checks text, links, and alt tags)
    social_platforms = {
        "telegram": "Telegram",
        "t.me": "Telegram",
        "whatsapp": "WhatsApp",
        "wa.me": "WhatsApp",
        "viber": "Viber",
        "skype": "Skype",
        "facebook": "Facebook",
        "instagram": "Instagram",
        "wickr": "Wickr",
        "icq": "ICQ",
        "gmail": "Gmail (Support)" # explicit check for the word 'gmail' even if no email found
    }
    
    print("Scanning for Contact Info (Socials/Emails) & Payments...")
    
    for filename in files:
        filepath = os.path.join(INPUT_FOLDER, filename)
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            soup = BeautifulSoup(content, "html.parser")
            text = soup.get_text().lower()
            
            # --- A. FIND EMAILS (Regex) ---
            found_emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", content)
            for email in found_emails:
                if not any(x in email for x in ["w3.org", "sentry", ".png", "example", "domain", "jpg", "jpeg", "gif", "u0026"]):
                    emails.add(email.lower())

            # --- B. FIND SOCIAL MEDIA (Links & Attributes) ---
            # 1. Scan all Links (href)
            for link in soup.find_all("a", href=True):
                href = link['href'].lower()
                
                # Check known domains in href
                for key, name in social_platforms.items():
                    if key in href:
                        # Extract handles for specific apps if possible
                        if "t.me" in href:
                            handle = href.split("t.me/")[-1].strip("/")
                            socials.add(f"Telegram: @{handle}")
                        elif "wa.me" in href:
                            socials.add("WhatsApp (Direct Link)")
                        elif "viber" in href:
                            socials.add("Viber (Direct Link)")
                        else:
                            socials.add(name)

                # 2. Scan Attributes (title, alt, aria-label)
                # This catches icons that just say "Telegram" in the alt text
                for attr in ['title', 'alt', 'aria-label']:
                    if link.has_attr(attr):
                        val = link[attr].lower()
                        for key, name in social_platforms.items():
                            if key in val:
                                socials.add(name)

            # --- C. FIND TEXT-BASED MENTIONS ---
            # Scans the visible text for "Skype: myskype" or "Viber: +12345"
            for key, name in social_platforms.items():
                if key in text:
                    # Don't add if we already have a better version (e.g. don't add "Telegram" if we have "Telegram: @user")
                    if not any(name in s for s in socials):
                        socials.add(name)

            # --- D. PAYMENT METHODS ---
            for method in payment_keywords:
                if method in text:
                    payment_methods.add(method.title())
            
            # Context Check for payments
            if "payment" in text:
                sentences = re.split(r'[.<>!?]', text)
                for s in sentences:
                    if "payment" in s and len(s) < 300:
                        for w in s.split():
                            if w.title() in ["Qiwi", "Skrill", "Neteller", "Advcash"]:
                                payment_methods.add(w.title())

    return emails, socials, payment_methods

def main():
    if not os.path.exists(INPUT_FOLDER):
        print("No data found!")
        return

    files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".html")]
    
    products = []
    all_descriptions = []
    
    print(f"Extracting details from {len(files)} files...")
    print("-" * 40)

    for idx, filename in enumerate(files):
        # Skip checkout/cart pages
        if any(x in filename.lower() for x in ["checkout", "cart", "account", "registration", "policy", "contact"]):
            continue

        filepath = os.path.join(INPUT_FOLDER, filename)
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f, "html.parser")
            
            price = get_price_robust(soup)
            desc = get_description_robust(soup)
            
            if price > 0:
                products.append(price)
                if desc:
                    all_descriptions.append(desc)

    print("-" * 40)

    # --- PART 1: PRICE ANALYSIS ---
    if products:
        print("\n--- PRICE ANALYSIS ---")
        print(f"Items with prices found: {len(products)}")
        print(f"Max Price: ${max(products):.2f}")
        print(f"Min Price: ${min(products):.2f}")
        print(f"Avg Price: ${mean(products):.2f}")
    else:
        print("\n❌ Prices not found.")

    # --- PART 2: DESCRIPTION ANALYSIS ---
    print("\n--- DESCRIPTION ANALYSIS ---")
    if all_descriptions:
        word_counts = Counter()
        for text in all_descriptions:
            words = re.findall(r"\b\w+\b", text.lower())
            filtered = [w for w in words if w not in STOP_WORDS and not w.isdigit() and len(w) > 2]
            word_counts.update(filtered)
        
        print("Most Common Words in Descriptions:")
        for word, count in word_counts.most_common(10):
            print(f"{word}: {count}")

    # --- PART 3: CONTACT & PAYMENT ---
    print("\n--- SITE INFO ---")
    emails, socials, payments = analyze_site_info(files)
    
    print("📧 Emails Found:")
    for e in sorted(emails): print(f"- {e}")
    
    print("\n💬 Social Media / Chat:")
    for s in sorted(socials): print(f"- {s}")
    
    print("\n💳 Payment Methods:")
    for p in sorted(payments): print(f"- {p}")

if __name__ == "__main__":
    main()