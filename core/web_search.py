
import os
from tavily import TavilyClient

class WebSearch:
    def __init__(self):
        self.api_key = os.getenv("TAVILY_API_KEY")
        if not self.api_key:
            print("[WebSearch] Warning: TAVILY_API_KEY not found. Web search will be disabled.")
            self.client = None
        else:
            self.client = TavilyClient(api_key=self.api_key)

    def search(self, query: str, max_results: int = 5, search_depth: str = "advanced") -> list:
        """
        Search the web for general context using Tavily.
        Returns a list of structured results.
        """
        if not self.client:
            return []

        print(f"[WebSearch] Querying Tavily for: {query}")
        try:
            response = self.client.search(
                query=query,
                search_depth=search_depth,
                max_results=max_results,
                include_answer=False,
                include_raw_content=False,
                include_images=False
            )
            
            results = []
            for item in response.get('results', []):
                results.append({
                    "title": item.get('title'),
                    "url": item.get('url'),
                    "content": item.get('content'),
                    "score": item.get('score'),
                    "type": "web",
                    "source_api": "Tavily"
                })
            return results

        except Exception as e:
            print(f"[WebSearch] Tavily Exception: {e}")
            return []
