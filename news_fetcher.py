# news_fetcher.py

import requests
from bs4 import BeautifulSoup
import logging
from datetime import datetime, timedelta
import hashlib
import re # For regular expressions
from urllib.parse import urljoin # For handling relative URLs
import time # For delays between requests

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Basic headers to make requests look more like a browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept-Encoding': 'gzip, deflate, br',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
    'Connection': 'keep-alive',
}

def get_article_hash(url):
    """Generates a consistent hash for a given URL."""
    return hashlib.sha256(url.encode('utf-8')).hexdigest()

def clean_text(text):
    """Cleans up text by removing extra whitespace and common artifacts."""
    if text is None:
        return ""
    text = re.sub(r'\s+', ' ', str(text)).strip()
    return text

def parse_relative_time(time_string):
    """
    Parses relative time strings (e.g., "2 hours ago", "3 days ago") from Google News
    and converts them to a datetime object.
    Assumes "minutes ago", "hours ago", "days ago", "weeks ago", "months ago", "years ago".
    If parsing fails, returns current datetime.
    """
    time_string_lower = time_string.lower()
    now = datetime.now()

    if 'minute' in time_string_lower:
        match = re.search(r'(\d+)\s+minute', time_string_lower)
        if match:
            minutes = int(match.group(1))
            return now - timedelta(minutes=minutes)
    elif 'hour' in time_string_lower:
        match = re.search(r'(\d+)\s+hour', time_string_lower)
        if match:
            hours = int(match.group(1))
            return now - timedelta(hours=hours)
    elif 'day' in time_string_lower:
        match = re.search(r'(\d+)\s+day', time_string_lower)
        if match:
            days = int(match.group(1))
            return now - timedelta(days=days)
    elif 'week' in time_string_lower:
        match = re.search(r'(\d+)\s+week', time_string_lower)
        if match:
            weeks = int(match.group(1))
            return now - timedelta(weeks=weeks)
    elif 'month' in time_string_lower:
        match = re.search(r'(\d+)\s+month', time_string_lower)
        if match:
            months = int(match.group(1))
            # Approximating months as 30 days for simplicity
            return now - timedelta(days=months * 30) 
    elif 'year' in time_string_lower:
        match = re.search(r'(\d+)\s+year', time_string_lower)
        if match:
            years = int(match.group(1))
            # Approximating years as 365 days for simplicity
            return now - timedelta(days=years * 365)
    
    # Fallback for "just now", "a moment ago", or unparsable strings
    if 'now' in time_string_lower or 'moment' in time_string_lower:
        return now

    logger.warning(f"Could not parse relative time string: '{time_string}'. Defaulting to now.")
    return now

def extract_article_content(url):
    """
    Attempts to extract the title, image URL, and the first few paragraphs (snippet)
    from a given article URL using BeautifulSoup.
    This is a generic scraper and may need customization for specific sites.
    """
    try:
        logger.info(f"Attempting deep scrape for article: {url}")
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status() # Raise an exception for HTTP errors
        soup = BeautifulSoup(response.text, 'html.parser')

        title = None
        # Try common title tags and Open Graph/Twitter meta tags
        title_tag = soup.find(['h1', 'title'])
        if title_tag:
            title = clean_text(title_tag.text)
        elif soup.find('meta', property='og:title'):
            title = clean_text(soup.find('meta', property='og:title')['content'])
        elif soup.find('meta', attrs={'name': 'twitter:title'}):
            title = clean_text(soup.find('meta', attrs={'name': 'twitter:title'})['content'])


        image_url = None
        # Try Open Graph image, Twitter image, or first img tag in body
        og_image = soup.find('meta', property='og:image')
        twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
        if og_image and og_image.get('content'):
            image_url = og_image['content']
        elif twitter_image and twitter_image.get('content'):
            image_url = twitter_image['content']
        else:
            # Look for an image within common article containers or a prominent image
            article_body = soup.find('article') or soup.find('div', class_=re.compile(r'article-content|story-content|main-content|post-content', re.IGNORECASE)) or soup.find('main')
            if article_body:
                img_tag = article_body.find('img', src=True)
                if img_tag and img_tag['src'].startswith('http'):
                    image_url = img_tag['src']
                elif img_tag and img_tag['src'].startswith('/'): # Relative path
                    image_url = urljoin(url, img_tag['src']) # Construct absolute URL
            # Fallback to any prominent image outside article_body if nothing found
            if not image_url:
                first_img = soup.find('img', src=True)
                if first_img and first_img['src'].startswith('http'):
                    image_url = first_img['src']
                elif first_img and first_img['src'].startswith('/'):
                    image_url = urljoin(url, first_img['src'])


        snippet = None
        # Try common description meta tags first
        meta_description = soup.find('meta', attrs={'name': 'description'})
        if meta_description and meta_description.get('content'):
            snippet = clean_text(meta_description['content'])

        # If no meta description, try to extract first few paragraphs from article body
        if not snippet:
            # Prioritize article tag, then common content divs
            content_div = soup.find('article') or soup.find('div', role='main') or \
                          soup.find('div', class_=re.compile(r'article-content|story-content|main-content|post-content', re.IGNORECASE))

            if content_div:
                paragraphs = content_div.find_all('p', recursive=False) # Only direct children paragraphs
                if paragraphs:
                    # Take first 2-3 non-empty paragraphs for a good snippet
                    snippet_parts = [clean_text(p.get_text()) for p in paragraphs if clean_text(p.get_text())]
                    snippet = ' '.join(snippet_parts[:3]) # Join first 3 relevant paragraphs
                    if len(snippet) > 500: # Truncate if too long
                        snippet = snippet[:497] + "..."
                
        # Fallback to description from Twitter/OG if no other snippet found
        if not snippet:
            og_description = soup.find('meta', property='og:description')
            if og_description and og_description.get('content'):
                snippet = clean_text(og_description['content'])
            elif soup.find('meta', attrs={'name': 'twitter:description'}):
                twitter_description = soup.find('meta', attrs={'name': 'twitter:description'})
                if twitter_description and twitter_description.get('content'):
                    snippet = clean_text(twitter_description['content'])

        logger.info(f"Deep scrape for {url} - Title: {title[:50] if title else 'N/A'}, Image: {image_url[:50] if image_url else 'N/A'}, Snippet found: {bool(snippet)}")
        return {
            'title': title,
            'image': image_url,
            'snippet': snippet
        }

    except requests.exceptions.RequestException as e:
        logger.error(f"HTTP error scraping {url}: {e}")
        return {'title': None, 'image': None, 'snippet': None}
    except Exception as e:
        logger.error(f"Error extracting content from {url}: {e}", exc_info=True)
        return {'title': None, 'image': None, 'snippet': None}

def scrape_google_news(interest, max_articles=5, deep_scrape_for_details=False):
    """
    Scrapes news from Google News RSS feed for a given interest.
    This avoids anti-bot blocks, doesn't require JavaScript, and uses native XML parsing.
    :param interest: The search query for news.
    :param max_articles: Maximum number of articles to return.
    :param deep_scrape_for_details: If True, will visit each article link to extract
                                    more detailed title, image, and snippet.
    """
    import xml.etree.ElementTree as ET
    import email.utils

    url = f"https://news.google.com/rss/search?q={interest}&hl=en-US&gl=US&ceid=US:en"
    articles = []
    logger.info(f"Fetching Google News RSS feed for '{interest}'...")

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        
        # Parse RSS XML cleanly using native ElementTree
        root = ET.fromstring(response.content)
        items = root.findall('.//item')
        logger.info(f"Found {len(items)} items in RSS feed.")

        for item in items:
            if len(articles) >= max_articles:
                break

            # --- Extract Title and Source ---
            title_tag = item.find('title')
            title_text = title_tag.text if title_tag is not None else ""
            source = "Google News"
            if " - " in title_text:
                parts = title_text.rsplit(" - ", 1)
                title = parts[0].strip()
                source = parts[1].strip()
            else:
                title = title_text
                source_tag = item.find('source')
                if source_tag is not None and source_tag.text:
                    source = source_tag.text.strip()

            # --- Extract URL ---
            link_tag = item.find('link')
            clean_url = link_tag.text if link_tag is not None else ""
            if not clean_url:
                continue

            # --- Extract Published At ---
            published_at = datetime.now()
            pubdate_tag = item.find('pubDate')
            if pubdate_tag is not None and pubdate_tag.text:
                try:
                    t = email.utils.parsedate_to_datetime(pubdate_tag.text)
                    published_at = t.replace(tzinfo=None)
                except Exception:
                    pass

            # --- Extract Snippet (Fallback description) ---
            snippet = ""
            desc_tag = item.find('description')
            if desc_tag is not None and desc_tag.text:
                desc_soup = BeautifulSoup(desc_tag.text, "html.parser")
                snippet = desc_soup.get_text().strip()
                # Remove title repetition if any
                if title in snippet:
                    snippet = snippet.replace(title, "").strip()

            image = None

            # --- Deep Scrape (If enabled or if snippet is too short) ---
            if deep_scrape_for_details:
                time.sleep(0.5) # Polite delay
                deep_data = extract_article_content(clean_url)
                if deep_data.get('title') and "Google News" not in deep_data['title']:
                    title = deep_data['title']
                if deep_data.get('snippet') and len(deep_data['snippet']) > 30:
                    snippet = deep_data['snippet']
                if deep_data.get('image'):
                    image = deep_data['image']

            if title and clean_url:
                articles.append({
                    "title": title,
                    "url": clean_url,
                    "image": image,
                    "source": source,
                    "published_at": published_at,
                    "snippet": snippet or ""
                })
                
    except requests.exceptions.RequestException as e:
        logger.error(f"[❌] Network error during RSS news fetching for '{interest}': {e}")
    except Exception as e:
        logger.error(f"[❌] Error parsing Google News RSS for '{interest}': {e}", exc_info=True)
            
    logger.info(f"Finished fetching Google News for '{interest}'. Found {len(articles)} articles.")
    return articles

def get_news_for_interest(interest, db_session=None, max_articles=5, deep_scrape_details=False):
    """
    Fetches news articles for a given interest/category primarily from Google News.
    This function acts as a unified interface.
    """
    logger.info(f"Fetching news for interest: '{interest}'")
    
    # Use the Google News scraper for all interests for this demo
    # You can expand this later to include specific site scrapers if needed.
    articles = scrape_google_news(interest=interest, max_articles=max_articles, deep_scrape_for_details=deep_scrape_details)
    
    # If you were using a database, you might add logic here to check for duplicates
    # and save new articles before returning them. For now, we're just returning.
    
    return articles

if __name__ == '__main__':
    # Test the scraper
    logging.basicConfig(level=logging.DEBUG) # Use DEBUG for more detailed output during testing
    print("Testing Google News scraper for 'AI technology':")
    
    # Test with deep_scrape_details=False first for faster results
    ai_news = get_news_for_interest("AI technology", max_articles=3, deep_scrape_details=False) 
    if ai_news:
        for i, article in enumerate(ai_news):
            print(f"\n--- Article {i+1} ---")
            print(f"Title: {article['title']}")
            print(f"URL: {article['url']}")
            print(f"Image: {article['image']}")
            print(f"Source: {article['source']}")
            print(f"Published At: {article['published_at']}")
            print(f"Snippet: {article['snippet'][:200]}...") # Print first 200 chars of snippet
            print(f"Hash: {get_article_hash(article['url'])}") # Demonstrate hashing
    else:
        print("Failed to scrape AI technology news from Google.")

    print("\n--- Testing with deep_scrape_details=True (may be slower and more prone to blocking) ---")
    # Test with deep_scrape_details=True (careful with rate limits)
    # Consider only scraping 1 article if you're testing frequently.
    space_news = get_news_for_interest("Space Exploration", max_articles=1, deep_scrape_details=True)
    if space_news:
        for i, article in enumerate(space_news):
            print(f"\n--- Deep Scraped Article {i+1} ---")
            print(f"Title: {article['title']}")
            print(f"URL: {article['url']}")
            print(f"Image: {article['image']}")
            print(f"Source: {article['source']}")
            print(f"Published At: {article['published_at']}")
            print(f"Snippet: {article['snippet'][:200]}...")
            print(f"Hash: {get_article_hash(article['url'])}")
    else:
        print("Failed to deep scrape Space Exploration news from Google.")

    print("\nTesting generic article content extraction (e.g., if we only have a URL):")
    # You can paste a random article URL here to test the generic extractor
    test_article_url = "https://www.thehindu.com/news/national/isro-successfully-tests-next-gen-launcher-engines/article68453489.ece" # Example: a real article URL
    content = extract_article_content(test_article_url)
    print(f"Title: {content['title']}")
    print(f"Image: {content['image']}")
    print(f"Snippet: {content['snippet'][:200]}...")
