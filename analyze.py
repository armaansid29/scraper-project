import os
import csv
from bs4 import BeautifulSoup

INPUT_FOLDER = "scraped_pages"
OUTPUT_CSV = "scraped_data.csv"

def get_category(filename, soup):
    """
    Determines category by scoring keywords in the Filename, Title, and H1.
    Fixes issues where footer text confused the classifier.
    """
    filename = filename.lower()
    
    # 1. Get High-Value Text (Title + H1)
    title_text = soup.title.string.lower() if soup.title else ""
    h1_tag = soup.find('h1')
    h1_text = h1_tag.get_text().lower() if h1_tag else ""
    
    # Combine high-value text for analysis
    important_text = f"{filename} {title_text} {h1_text}"

    # 2. Define Keywords
    keywords = {
        "Driver License": ["driver license", "driving license", "dl-", "dl_", "drivers license"],
        "Passport": ["passport"],
        "Utility Bill": ["utility bill", "electric bill", "gas bill", "proof of address", "statement of service"],
        "Bank Statement": ["bank statement", "account statement", "financial statement"],
        "SSN / ID": ["ssn", "social security", "id card", "national id", "identity card"]
    }

    # 3. Score the content
    scores = {cat: 0 for cat in keywords}
    
    for category, phrase_list in keywords.items():
        for phrase in phrase_list:
            if phrase in important_text:
                scores[category] += 2  # High value match

    # 4. Tie-Breaker: Check Body Text only if no strong match found
    if max(scores.values()) == 0:
        body_text = soup.get_text().lower()
        for category, phrase_list in keywords.items():
            for phrase in phrase_list:
                if phrase in body_text:
                    scores[category] += 1

    # 5. Return the winner
    best_category = max(scores, key=scores.get)
    
    if scores[best_category] == 0:
        return "Other"
        
    return best_category

def analyze_files():
    if not os.path.exists(INPUT_FOLDER):
        print("No data found! Run the scraper first.")
        return

    files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".html")]
    total_files = len(files)
    
    print(f"--- STARTING ANALYSIS ---")
    print(f"Total Pages to Analyze: {total_files}")
    
    # List to hold data for CSV
    csv_data = []
    
    # Counters for report
    category_counts = {
        "Driver License": 0, "Passport": 0, "Utility Bill": 0,
        "Bank Statement": 0, "SSN / ID": 0, "Other": 0
    }

    for filename in files:
        filepath = os.path.join(INPUT_FOLDER, filename)
        
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f, "html.parser")
            
            # 1. Extract Info
            page_text = soup.get_text()
            text_length = len(page_text)
            category = get_category(filename, soup)
            
            # 2. Add to Data List
            csv_data.append([filename, category, text_length])
            
            # 3. Update Counters
            if category in category_counts:
                category_counts[category] += 1
            else:
                category_counts["Other"] += 1

    # --- WRITE TO CSV ---
    print(f"Writing data to {OUTPUT_CSV}...")
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        # Header Row
        writer.writerow(["Filename", "Category", "Text Length"])
        # Data Rows
        writer.writerows(csv_data)

    # --- PRINT SUMMARY ---
    print("-" * 30)
    print("CATEGORY BREAKDOWN:")
    for cat, count in category_counts.items():
        print(f"{cat}: {count}")
    print("-" * 30)
    print(f"Success! Analysis saved to '{OUTPUT_CSV}'")

if __name__ == "__main__":
    analyze_files()