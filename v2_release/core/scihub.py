import requests
from bs4 import BeautifulSoup
import os
import shutil
import config

class SciHubDownloader:
    def __init__(self, download_dir: str = None):
        self.download_dir = download_dir if download_dir else str(config.DATA_DIR)
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
            
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        self.mirrors = [
            "https://sci-hub.se",
            "https://sci-hub.st",
            "https://sci-hub.ru"
        ]

    def fetch(self, identifier: str, filename: str = None) -> str:
        """
        Download a paper from Sci-Hub or LibGen (Fallback).
        identifier: DOI or URL of the paper.
        """
        print(f"Attempting to download {identifier}...")
        
        if not identifier:
            return None

        # Sanitize filename
        if not filename:
            safe_id = identifier.replace("/", "_").replace(":", "_")
            filename = f"{safe_id}.pdf"
        
        out_path = os.path.join(self.download_dir, filename)
        
        # 1. Try Sci-Hub Mirrors
        for mirror in self.mirrors:
            try:
                # Handle full URLs vs DOIs
                target = identifier if identifier.startswith("http") else f"{mirror}/{identifier}"
                if identifier.startswith("http") and "sci-hub" not in identifier:
                     # If user pasted a publisher link, prepend mirror
                     target = f"{mirror}/{identifier}"

                resp = requests.get(target, headers=self.headers, timeout=10)
                if resp.status_code == 200:
                    pdf_url = self._extract_pdf_url(resp.content, mirror)
                    if pdf_url:
                        if self._download_file(pdf_url, out_path):
                            return out_path
            except Exception as e:
                print(f"Mirror {mirror} failed: {e}")
        
        # 2. Try LibGen Fallback
        print("Falling back to LibGen Scimag...")
        try:
            # LibGen only takes DOIs usually
            doi = identifier.replace("https://doi.org/", "")
            libgen_url = f"http://libgen.li/scimag/ads.php?doi={doi}"
            resp = requests.get(libgen_url, headers=self.headers, timeout=10)
            soup = BeautifulSoup(resp.content, 'html.parser')
            for a in soup.find_all('a'):
                if a.text == "GET":
                    pdf_url = a['href']
                    if not pdf_url.startswith("http"):
                        pdf_url = f"http://libgen.li/scimag/{pdf_url}"
                    
                    if self._download_file(pdf_url, out_path):
                        return out_path
        except Exception as e:
            print(f"LibGen failed: {e}")

        return None

    def _extract_pdf_url(self, html_content, mirror_base):
        soup = BeautifulSoup(html_content, 'html.parser')
        pdf_url = None
        
        # Check #pdf tag
        pdf_tag = soup.select_one("#pdf")
        if pdf_tag:
            pdf_url = pdf_tag.get("src")
        
        # Check iframe
        if not pdf_url:
            iframe = soup.select_one("iframe")
            if iframe:
                pdf_url = iframe.get("src")
                
        # Use simple string search for location.href if logic fails
        if not pdf_url:
             import re
             match = re.search(r"location.href='(.*?)'", str(html_content))
             if match:
                 pdf_url = match.group(1)

        if pdf_url:
            if pdf_url.startswith("//"):
                return "https:" + pdf_url
            elif pdf_url.startswith("/"):
                return mirror_base + pdf_url
            return pdf_url
        return None

    def _download_file(self, url, out_path):
        try:
            print(f"Downloading from {url}...")
            resp = requests.get(url, headers=self.headers, stream=True, timeout=30)
            if resp.status_code == 200:
                with open(out_path, 'wb') as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                return True
        except Exception as e:
            print(f"Download stream failed: {e}")
        return False
