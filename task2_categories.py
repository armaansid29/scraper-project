import os
import csv
from bs4 import BeautifulSoup
import re

INPUT_FOLDER = "scraped_pages"

def get_real_category(soup, filename):
    """
    Attempts to extract the OFFICIAL category from the HTML structure.
    """
    # STRATEGY 1: Look for Breadcrumbs (Most Accurate)
    # Common classes: 'breadcrumb', 'woocommerce-breadcrumb', 'yoast-breadcrumbs'
    breadcrumb = soup.find(class_=re.compile(r"breadcrumb", re.I))
    if breadcrumb:
        text = breadcrumb.get_text(separator="|").strip()
        parts = text.split("|")
        # Usually format is: Home | Downloads | Category Name | Product Name
        # We want the 3rd item (index 2) usually, or the one before the last
        if len(parts) >= 3:
            # Clean up the category name (remove > or / symbols)
            candidate = parts[-2].strip() 
            if candidate.lower() not in ["home", "downloads", "product"]:
                return candidate

    # STRATEGY 2: Look for "Posted in" metadata (Common in WordPress/WooCommerce)
    # <span class="posted_in">Category: <a href="...">Driver License</a></span>
    meta = soup.find(class_=re.compile(r"posted_in|cat-links", re.I))
    if meta:
        # Find the link inside this span
        cat_link = meta.find("a")
        if cat_link:
            return cat_link.get_text().strip()

    # STRATEGY 3: Fallback to URL/Filename (If HTML parsing fails)
    filename = filename.lower()
    if "category_drivers-license" in filename or "dl-" in filename: return "Driver License"
    if "category_passport" in filename or "passport" in filename: return "Passport"
    if "category_utility-bill" in filename or "utility" in filename: return "Utility Bill"
    if "category_identity-card" in filename or "id-" in filename: return "Identity Card"
    if "category_credit-card" in filename or "cc-" in filename: return "Credit Card"
    
    return "Uncategorized"

def analyze_categories():
    if not os.path.exists(INPUT_FOLDER):
        print("No data found!")
        return

    files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".html")]
    
    products = []
    category_counts = {}

    print(f"Scanning {len(files)} files for categories...")

    for filename in files:
        # Skip non-product pages (checkout, cart, etc) to ensure accurate counts
        if any(x in filename.lower() for x in ["checkout", "cart", "account", "registration", "policy"]):
            continue

        filepath = os.path.join(INPUT_FOLDER, filename)
        
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f, "html.parser")
            
            # Extract the real category
            category = get_real_category(soup, filename)
            
            # Store it
            products.append({"filename": filename, "category": category})
            
            # Count it
            category_counts[category] = category_counts.get(category, 0) + 1

    # --- OUTPUT REPORT ---
    print("\n" + "="*40)
    print("AUTOMATIC CATEGORY ANALYSIS")
    print("="*40)
    print(f"{'Category Name':<25} | {'Item Count'}")
    print("-" * 40)
    
    for cat, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True):
        print(f"{cat:<25} | {count}")
        
    print("-" * 40)
    print(f"Total Products Identified: {len(products)}")
    print("="*40)

if __name__ == "__main__":
    analyze_categories()