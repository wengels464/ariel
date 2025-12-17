import requests
import time

class MetadataRetriever:
    def __init__(self):
        self.headers = {
            "User-Agent": "Ariel/1.0 (Autonomous Research Agent; mailto:ariel@example.com)"
        }
        self._last_call = 0  # Rate limiting tracker

    def search_openalex(self, query: str, limit: int = 10) -> list:
        """
        Search OpenAlex for citation-ranked academic works.
        OpenAlex is free, open, and covers 200M+ works.
        """
        print(f"[Metadata] querying OpenAlex for: {query}")
        try:
            base_url = "https://api.openalex.org/works"
            params = {
                "search": query,
                # "sort": "cited_by_count:desc", # REMOVED: Caused relevance issues (returned most cited papers with ANY match)
                "per-page": limit,
                "mailto": "ariel@example.com"
            }
            
            resp = requests.get(base_url, params=params, headers=self.headers, timeout=15)
            if resp.status_code != 200:
                print(f"[Metadata] OpenAlex Error: {resp.status_code}")
                return []

            data = resp.json()
            results_list = data.get("results", [])
            parsed = []
            
            for item in results_list:
                if not item.get("title"): continue
                
                # Extract authors
                authorships = item.get("authorships", [])
                author_names = ", ".join([
                    a.get("author", {}).get("display_name", "Unknown") 
                    for a in authorships[:3]
                ])
                
                # Extract identifiers
                doi = item.get("doi", "").replace("https://doi.org/", "") if item.get("doi") else None
                doi_url = f"https://doi.org/{doi}" if doi else None
                
                # Get open access PDF if available
                oa = item.get("open_access", {})
                pdf_url = oa.get("oa_url")
                
                # Best available URL
                primary_url = pdf_url or doi_url or item.get("id")
                
                parsed.append({
                    "title": item.get("title"),
                    "author": author_names or "Unknown",
                    "year": str(item.get("publication_year", "Unknown")),
                    "doi": doi,
                    "url": primary_url,  # Explicit URL field
                    "citation_count": item.get("cited_by_count", 0),
                    "type": item.get("type", "work"),
                    "source_api": "OpenAlex",
                    "pdf_url": pdf_url,
                    "openalex_id": item.get("id")
                })
                
            return parsed
            
        except Exception as e:
            print(f"[Metadata] OpenAlex Exception: {e}")
            return []

    def search_google_scholar(self, query: str, limit: int = 5) -> list:
        """
        Search Google Scholar via scholarly library.
        Returns citation-ranked academic results (papers AND books).
        """
        print(f"[Metadata] querying Google Scholar for: {query}")
        try:
            search_query = scholarly.search_pubs(query)
            results = []
            
            for i, pub in enumerate(search_query):
                if i >= limit:
                    break
                    
                # Extract metadata
                bib = pub.get('bib', {})
                title = bib.get('title', 'Unknown')
                author = bib.get('author', ['Unknown'])
                if isinstance(author, list):
                    author = ', '.join(author[:3])
                year = bib.get('pub_year', 'Unknown')
                venue = bib.get('venue', bib.get('journal', 'Unknown'))
                citations = pub.get('num_citations', 0)
                pub_url = pub.get('pub_url')
                
                results.append({
                    "title": title,
                    "author": author,
                    "year": str(year),
                    "journal": venue,
                    "url": pub_url,
                    "citation_count": citations,
                    "type": "scholarly",
                    "source_api": "GoogleScholar"
                })
                
            return results
            
        except Exception as e:
            print(f"[Metadata] Google Scholar Exception: {e}")
            return []

    def search_books(self, query: str, limit: int = 5) -> list:
        """
        Search OpenLibrary for book metadata (Open Catalog).
        Filtered to prefer scholarly publishers.
        """
        SCHOLARLY_PUBLISHERS = [
            "oxford university press", "cambridge university press",
            "harvard university press", "princeton university press",
            "yale university press", "columbia university press",
            "stanford university press", "mit press", "university of chicago press",
            "routledge", "sage publications", "wiley", "springer", "elsevier"
        ]
        
        print(f"[Metadata] querying OpenLibrary for: {query}")
        try:
            base_url = "https://openlibrary.org/search.json"
            params = {
                "q": query,
                "fields": "title,author_name,first_publish_year,publisher,isbn,key",
                "limit": limit
            }
            resp = requests.get(base_url, params=params, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                print(f"[Metadata] OpenLibrary Error: {resp.status_code}")
                return []

            data = resp.json()
            docs = data.get("docs", [])
            results = []
            
            for doc in docs:
                work_id = doc.get("key", "")
                work_url = f"https://openlibrary.org{work_id}" if work_id else None
                
                results.append({
                    "title": doc.get("title"),
                    "author": ", ".join(doc.get("author_name", ["Unknown"])),
                    "year": doc.get("first_publish_year", "Unknown"),
                    "publisher": ", ".join(doc.get("publisher", [])[:1]),
                    "isbns": doc.get("isbn", []),
                    "url": work_url,
                    "type": "book",
                    "source_api": "OpenLibrary"
                })
            return results
            
        except Exception as e:
            print(f"[Metadata] OpenLibrary Exception: {e}")
            return []

    def search_papers(self, query: str, limit: int = 5) -> list:
        """
        Search Semantic Scholar via DIRECT HTTP API.
        Falls back to CrossRef if rate limited.
        """
        # Rate limiting: wait at least 1s between calls
        elapsed = time.time() - self._last_call
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)
        
        print(f"[Metadata] querying Semantic Scholar (HTTP) for: {query}")
        try:
            base_url = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = {
                "query": query,
                "limit": limit,
                "fields": "title,authors,year,venue,citationCount,externalIds,url,openAccessPdf"
            }
            
            resp = requests.get(base_url, params=params, headers=self.headers, timeout=10)
            self._last_call = time.time()
            
            if resp.status_code == 429:
                print(f"[Metadata] SemanticScholar rate limited, falling back to CrossRef...")
                return self._search_crossref(query, limit)
            
            if resp.status_code != 200:
                print(f"[Metadata] SemanticScholar HTTP Error: {resp.status_code}")
                return self._search_crossref(query, limit)

            data = resp.json()
            items = data.get("data", [])
            parsed = []
            
            for item in items:
                if not item.get("title"): continue
                
                authors = item.get("authors", [])
                author_names = ", ".join([a.get("name", "") for a in authors[:3]])
                
                # DOI Logic
                doi = item.get("externalIds", {}).get("DOI")
                doi_url = f"https://doi.org/{doi}" if doi else None
                
                # PDF/URL Logic
                pdf_data = item.get("openAccessPdf")
                pdf_url = pdf_data.get("url") if pdf_data else None
                semantic_url = item.get("url")
                
                # Best URL
                primary_url = pdf_url or doi_url or semantic_url

                parsed.append({
                    "title": item.get("title"),
                    "author": author_names or "Unknown",
                    "year": str(item.get("year", "Unknown")),
                    "doi": doi,
                    "journal": item.get("venue", "Unknown"),
                    "citation_count": item.get("citationCount", 0),
                    "url": primary_url,
                    "type": "paper",
                    "source_api": "SemanticScholar"
                })
            return parsed

        except Exception as e:
            print(f"[Metadata] SemanticScholar Exception: {e}, falling back...")
            return self._search_crossref(query, limit)
    
    def _search_crossref(self, query: str, limit: int = 5) -> list:
        """Fallback: CrossRef API for papers."""
        print(f"[Metadata] querying CrossRef for: {query}")
        try:
            base_url = "https://api.crossref.org/works"
            params = {
                "query": query,
                "rows": limit,
                "select": "title,author,published-print,DOI,container-title"
            }
            
            resp = requests.get(base_url, params=params, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []

            items = resp.json().get("message", {}).get("items", [])
            results = []
            
            for item in items:
                authors = item.get("author", [])
                author_names = ", ".join([f"{a.get('given','')} {a.get('family','')}".strip() for a in authors[:3]])
                
                try:
                    year = str(item["published-print"]["date-parts"][0][0])
                except:
                    year = "Unknown"
                
                results.append({
                    "title": item.get("title", ["Unknown"])[0],
                    "author": author_names or "Unknown",
                    "year": year,
                    "doi": item.get("DOI"),
                    "journal": item.get("container-title", ["Unknown"])[0] if item.get("container-title") else "Unknown",
                    "citation_count": 0,
                    "type": "paper",
                    "source_api": "CrossRef"
                })
            return results

        except Exception as e:
            print(f"[Metadata] CrossRef Exception: {e}")
            return []
