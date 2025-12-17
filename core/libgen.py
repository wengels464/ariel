import requests
from bs4 import BeautifulSoup
import os
import re
import urllib.parse
import config

class LibGenBookDownloader:
    def __init__(self, download_dir: str = None):
        self.download_dir = download_dir if download_dir else str(config.DATA_DIR)
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
            
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        # Official mirrors often change. 
        self.search_url = "https://libgen.is/search.php"
        self.base_url = "https://libgen.is"

    def search_books(self, query: str, limit: int = 5):
        """
        Search LibGen for books matching the query.
        Returns a list of dicts: {title, author, year, extension, size, link}
        """
        print(f"[LibGen] Searching for: {query}")
        params = {
            "req": query,
            "res": 50,
            "column": "def", # Default search (Title, Author, etc)
            "view": "simple"
        }
        
        try:
            resp = requests.get(self.search_url, params=params, headers=self.headers, timeout=15)
            if resp.status_code != 200:
                print(f"[LibGen] Search failed: {resp.status_code}")
                return []
                
            soup = BeautifulSoup(resp.content, 'html.parser')
            table = soup.find("table", {"class": "c"})
            if not table:
                print("[LibGen] No results table found.")
                return []
            
            rows = table.find_all("tr")[1:] # Skip header
            results = []
            
            for row in rows:
                cols = row.find_all("td")
                if len(cols) < 9:
                    continue
                
                # Parsing columns based on standard LibGen layout
                # 0: ID, 1: Author, 2: Title, ... 8: Extension
                
                # Author
                author = cols[1].get_text(strip=True)
                
                # Title (may contain links/spans)
                title_tag = cols[2].find("a", href=True)
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)
                
                # Mirror Links usually in cols[9], [10] etc. or sometimes [2] URL href
                # Let's verify the link. The title link usually goes to details page.
                # We want the mirrors. In 'simple' view, mirrors are in cols 9, 10, 11
                
                mirrors = []
                # First mirror usually points to library.lol or similar gateway
                if len(cols) > 9:
                    mirror_tag = cols[9].find("a", href=True)
                    if mirror_tag:
                        mirrors.append(mirror_tag['href'])
                
                year = cols[4].get_text(strip=True)
                size = cols[7].get_text(strip=True)
                extension = cols[8].get_text(strip=True)
                
                if extension.lower() not in ['pdf', 'epub']:
                    continue  # Skip strict mobi/djvu for now
                
                if not mirrors:
                    continue

                results.append({
                    "title": title,
                    "author": author,
                    "year": year,
                    "extension": extension,
                    "size": size,
                    "mirror_link": mirrors[0] # Use first mirror
                })
                
                if len(results) >= limit:
                    break
                    
            return results
            
        except Exception as e:
            print(f"[LibGen] Search error: {e}")
            return []

    def download_book(self, book_metadata: dict) -> str:
        """
        Download a book given its metadata from search_books.
        Returns the local path of the downloaded file.
        """
        mirror_link = book_metadata.get('mirror_link')
        if not mirror_link:
            return None
            
        print(f"[LibGen] Resolving download for: {book_metadata['title']}")
        
        try:
            # The mirror link usually goes to a page with a "GET" link (library.lol)
            resp = requests.get(mirror_link, headers=self.headers, timeout=15)
            if resp.status_code != 200:
                print("[LibGen] Failed to load mirror page.")
                return None
                
            soup = BeautifulSoup(resp.content, 'html.parser')
            # Look for "GET" link or Cloudflare "GET"
            get_link = soup.find("a", string="GET")
            if not get_link:
                # Sometimes it's stylised
                get_link = soup.find("a", href=True, text=re.compile("GET", re.I))
            
            if not get_link:
                # Try finding the first main download link container
                # Often in a <div> with id "download"
                download_div = soup.find("div", {"id": "download"})
                if download_div:
                    get_link = download_div.find("a", href=True)

            if not get_link:
                print("[LibGen] Could not find download link on mirror page.")
                return None
                
            download_url = get_link['href']
            
            # Save filename
            # Sanitize
            safe_title = "".join([c for c in book_metadata['title'] if c.isalnum() or c in (' ', '-', '_')]).strip()
            filename = f"{safe_title}.{book_metadata['extension']}"
            out_path = os.path.join(self.download_dir, filename)
            
            print(f"[LibGen] Downloading from {download_url} to {out_path}...")
            
            dl_resp = requests.get(download_url, headers=self.headers, stream=True, timeout=60)
            if dl_resp.status_code == 200:
                with open(out_path, 'wb') as f:
                    for chunk in dl_resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                return out_path
            else:
                print(f"[LibGen] Direct download failed: {dl_resp.status_code}")
                
        except Exception as e:
            print(f"[LibGen] Download error: {e}")
            
        return None
