import requests
import time
import json
import logging
from urllib import robotparser
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from langdetect import detect
from datetime import datetime
import os
import re
import math

class SafeWebScraper:
    def __init__(self, base_url, delay=2, output_file="output.txt", json_output="data.json", text_output="output_data.txt"):
        self.base_url = base_url
        self.delay = delay
        self.output_file = output_file
        self.json_output = json_output
        self.text_output = text_output
        self.headers = {
            "User-Agent": "Mozilla/5.0 (compatible; SafeWebScraper/2.0; +https://example.com/bot)"
        }

        # --- Logging Setup ---
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_filename = f"scraper_log_{timestamp}.log"
        logging.basicConfig(
            filename=log_filename,
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        logging.info(f"Initialized SafeWebScraper for URL: {self.base_url}")

    # --- Step 1: Check robots.txt ---
    def check_robots_txt(self):
        robots_url = urljoin(self.base_url, "/robots.txt")
        print(f"[INFO] Checking robots.txt for {self.base_url}")
        logging.info(f"Checking robots.txt for {self.base_url}")

        rp = robotparser.RobotFileParser()
        rp.set_url(robots_url)
        try:
            rp.read()
            allowed = rp.can_fetch("*", self.base_url)
            if allowed:
                print("[ALLOWED] Scraping permitted. Fetching page...")
                logging.info("Scraping allowed by robots.txt")
                return True
            else:
                print("[BLOCKED] Scraping is not allowed by robots.txt.")
                print("⚠️  WARNING: The target URL is disallowed in robots.txt.")
                logging.warning("Scraping blocked by robots.txt")
                choice = input("Proceed anyway for demo/testing? (yes/no): ").strip().lower()
                if choice in ("y", "yes"):
                    print("[WARN] User chose to proceed despite robots.txt. Proceeding for demo/testing only.")
                    logging.warning("User chose to override robots.txt restriction")
                    return True
                else:
                    print("[STOPPED] Exiting without scraping.")
                    logging.info("User aborted scraping due to robots.txt restrictions")
                    return False
        except Exception as e:
            print(f"[WARN] Could not read robots.txt ({e}).")
            logging.warning(f"Could not read robots.txt: {e}")
            choice = input("Proceed anyway? (yes/no): ").strip().lower()
            return choice in ("y", "yes")

    # --- Step 2: Fetch HTML content ---
    def fetch_page(self):
        try:
            print(f"[INFO] Waiting {self.delay} seconds before request...")
            time.sleep(self.delay)

            response = requests.get(self.base_url, headers=self.headers, timeout=10)
            response.raise_for_status()

            content = response.text
            size = len(content.encode('utf-8'))
            print(f"[SUCCESS] Fetched {self.base_url} ({size} bytes)")
            logging.info(f"Fetched page ({size} bytes)")

            self.save_content(content)
            return content
        except requests.exceptions.Timeout:
            print("[ERROR] Request timed out.")
            logging.error("Request timed out.")
        except requests.exceptions.ConnectionError:
            print("[ERROR] Connection error.")
            logging.error("Connection error.")
        except requests.exceptions.HTTPError as e:
            print(f"[ERROR] HTTP error: {e}")
            logging.error(f"HTTP error: {e}")
        except Exception as e:
            print(f"[ERROR] Unexpected error: {e}")
            logging.error(f"Unexpected error: {e}")
        return None

    # --- Step 3: Extract important data ---
    def extract_important_data(self, html_content):
        soup = BeautifulSoup(html_content, "html.parser")

        title = soup.title.string if soup.title else "No title found"
        headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])]
        links = [a["href"] for a in soup.find_all("a", href=True)]
        paragraphs = [p.get_text(strip=True) for p in soup.find_all("p")[:5]]

        # --- NEW FEATURE: Extract metadata ---
        metadata = {
            "author": self._get_meta_content(soup, ["author"]),
            "description": self._get_meta_content(soup, ["description", "og:description"]),
            "keywords": self._get_meta_content(soup, ["keywords"])
        }

        site_type = self.detect_site_type(soup)

        # --- NEW FEATURE: Language detection, Word Count, SEO Score ---
        language = self.detect_language(soup)
        word_count = self.count_words(soup)
        readability = self.compute_readability(soup)
        seo_score = self.compute_seo_score(metadata, title, headings)
        category = self.auto_categorize(soup)

        data = {
            "url": self.base_url,
            "title": title,
            "site_type": site_type,
            "language": language,
            "word_count": word_count,
            "readability": readability,
            "seo_score": seo_score,
            "auto_category": category,
            "metadata": metadata,
            "headings": headings,
            "links": links,
            "sample_paragraphs": paragraphs
        }

        print("\n[INFO] Extracted Important Data:")
        print(json.dumps(data, indent=2))
        logging.info(f"Extracted data for {self.base_url}")

        self.save_json(data)

        # Save human-readable output
        try:
            with open(self.text_output, "w", encoding="utf-8") as f:
                for key, value in data.items():
                    f.write(f"{key}: {value}\n\n")
            print(f"[INFO] Extracted data also saved to {self.text_output}")
            logging.info(f"Data saved to {self.text_output}")
        except Exception as e:
            print(f"[ERROR] Could not save text output: {e}")
            logging.error(f"Failed to save text output: {e}")

        return data

    # --- Helpers ---
    def _get_meta_content(self, soup, names):
        for name in names:
            tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
            if tag and tag.get("content"):
                return tag["content"]
        return "Not found"

    def detect_site_type(self, soup):
        url = self.base_url.lower()
        text = soup.get_text(" ").lower()
        if any(word in url for word in ["blog", "medium", "wordpress"]) or "posted by" in text:
            return "Blog"
        elif any(word in url for word in ["news", "article", "press"]) or "breaking news" in text:
            return "News"
        elif any(word in url for word in ["product", "item", "shop", "store"]) or soup.find("meta", {"property": "og:price:amount"}):
            return "Product"
        else:
            return "General / Other"

    # --- NEW FEATURE: Language Detection ---
    def detect_language(self, soup):
        text = soup.get_text(" ", strip=True)
        try:
            lang = detect(text[:5000])
            return lang
        except:
            return "unknown"

    # --- NEW FEATURE: Word Count ---
    def count_words(self, soup):
        text = soup.get_text(" ", strip=True)
        return len(re.findall(r'\w+', text))

    # --- NEW FEATURE: Readability (Flesch Reading Ease) ---
    def compute_readability(self, soup):
        text = soup.get_text(" ", strip=True)
        sentences = max(1, text.count('.'))
        words = max(1, len(re.findall(r'\w+', text)))
        syllables = max(1, sum(len(re.findall(r'[aeiouy]+', word.lower())) for word in re.findall(r'\w+', text)))
        score = 206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words)
        return round(score, 2)

    # --- NEW FEATURE: SEO Score ---
    def compute_seo_score(self, metadata, title, headings):
        score = 0
        if title and title != "No title found": score += 20
        if metadata["description"] != "Not found": score += 20
        if metadata["keywords"] != "Not found": score += 20
        if len(headings) > 0: score += 20
        if len(title) <= 60: score += 20
        return f"{score}%"

    # --- NEW FEATURE: Auto-Categorization (Simple ML-like Heuristic) ---
    def auto_categorize(self, soup):
        text = soup.get_text(" ").lower()
        categories = {
            "Tech": ["software", "ai", "machine learning", "tech", "programming"],
            "Finance": ["bank", "money", "investment", "stock", "finance"],
            "Sports": ["football", "cricket", "basketball", "tournament", "player"],
            "Health": ["diet", "exercise", "health", "medicine", "hospital"],
            "Education": ["school", "college", "university", "exam", "learning"]
        }
        for cat, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return cat
        return "General"

    # --- Save methods ---
    def save_content(self, content):
        try:
            with open(self.output_file, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"[INFO] HTML content saved to {self.output_file}")
            logging.info(f"HTML content saved to {self.output_file}")
        except Exception as e:
            print(f"[ERROR] Could not save content: {e}")
            logging.error(f"Failed to save HTML: {e}")

    def save_json(self, data):
        try:
            with open(self.json_output, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"[INFO] Extracted data saved to {self.json_output}")
            logging.info(f"JSON data saved to {self.json_output}")
        except Exception as e:
            print(f"[ERROR] Could not save JSON: {e}")
            logging.error(f"Failed to save JSON: {e}")


# -----------------------------
# Config-based Runtime Section
# -----------------------------
if __name__ == "__main__":
    # Load config (if exists)
    config_path = "config.json"
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        delay = config.get("delay", 3)
        output_file = config.get("output_file", "output.txt")
        json_output = config.get("json_output", "data.json")
        text_output = config.get("text_output", "output_data.txt")
    else:
        delay, output_file, json_output, text_output = 3, "output.txt", "data.json", "output_data.txt"

    # URL Input
    url = input("🔗 Enter the website URL you want to scrape: ").strip()
    if not url:
        print("[ERROR] URL cannot be empty. Exiting.")
        exit()
    if not (url.startswith("http://") or url.startswith("https://")):
        print("[INFO] URL missing protocol. Auto-correcting with 'https://' ")
        url = "https://" + url

    scraper = SafeWebScraper(url, delay, output_file, json_output, text_output)

    if scraper.check_robots_txt():
        html = scraper.fetch_page()
        if html:
            scraper.extract_important_data(html)
