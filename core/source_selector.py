from core.metadata_retriever import MetadataRetriever
from core.web_search import WebSearch
from core.llm import LLMManager
import json

class SourceSelector:
    def __init__(self, llm: LLMManager):
        self.llm = llm
        self.retriever = MetadataRetriever()
        self.web_search = WebSearch()

    def select_sources(self, query: str, critique: str, callback=None) -> list:
        """
        Scholar Protocol 2.0: Expert-Guided Discovery
        1. Identify Academic Field, Seminal Authors, and Key Journals (LLM)
        2. Generate Targeted Queries (e.g. Topic + Expert Name)
        3. Execute Mixed Search (OpenAlex + Semantic Scholar)
        """
        
        
        if callback: callback("🧠 **Phase 1: Analyzing Academic Landscape...**")
        
        # 0. Precision Search (Try raw query first)
        # This handles specific requests like "Attention Is All You Need" instantly
        precision_results = self._precision_search(query)
        if precision_results:
             if callback: callback(f"🚀 **Fast Match Found:** {len(precision_results)} sources.")
             return precision_results

        # 1. Expert Identification
        experts = self._identify_experts(query)
        field = experts.get("field", "General Academic")
        authors = experts.get("seminal_authors", [])
        
        if callback:
            callback(f"🏛️ **Field:** {field}")
            if authors: callback(f"👤 **Seminal Authors:** {', '.join(authors)}")

        # 2. Generate Queries
        queries = []
        
        # A. Concept Search (Topic + Field)
        queries.append(f"{query} {field}")
        
        # B. Expert Search (Topic + Author) - limit to top 2 authors
        for author in authors[:2]:
            queries.append(f"{query} {author}")
            
        if callback:
             callback("🔍 **Phase 2: Executing Expert-Guided Search...**")
             for q in queries:
                 callback(f"🔑 Query: *{q}*")


        # 3. Execute Mixed Search (Academic + Web)
        raw_results = []
        seen_titles = set()
        
        # A. Academic Search (OpenAlex + Semantic Scholar)
        if callback: callback("📚 **Searching Academic Records...**")
        for q in queries:
            # Primary: OpenAlex (Limit 5 per query)
            openalex_results = self.retriever.search_openalex(q, limit=5)
            for r in openalex_results:
                if r['title'] and r['title'] not in seen_titles:
                    raw_results.append(r)
                    seen_titles.add(r['title'])
            
            # Fallback: Semantic Scholar (Limit 3 per query)
            papers = self.retriever.search_papers(q, limit=3)
            for p in papers:
                 if p['title'] and p['title'] not in seen_titles:
                    raw_results.append(p)
                    seen_titles.add(p['title'])

        # B. Web Context Search (Tavily)
        if callback: callback("🌍 **Gathering General Web Context...**")
        web_results = self.web_search.search(query, max_results=3) # Use main query for broad context
        for w in web_results:
             if w['title'] and w['title'] not in seen_titles:
                raw_results.append(w)
                seen_titles.add(w['title'])

        if not raw_results:
            if callback: callback("⚠️ **No sources found.**")
            return []

        return self._format_results(raw_results)

    def _identify_experts(self, query: str) -> dict:
        """
        Uses LLM to identify the academic field and seminal figures.
        """
        prompt = f"""You are a Research Librarian. Analyze this query: "{query}"

Return a JSON object with:
1. "field": The primary academic field (e.g. "Cold War History", "Behavioral Economics")
2. "seminal_authors": List of 3-4 most authoritative/famous scholars in this specific niche.
3. "key_journals": List of 2 reputable academic journals for this field.

JSON ONLY. No markdown.
"""
        try:
            resp = self.llm.complete([{"role": "user", "content": prompt}])
            content = resp['choices'][0]['message']['content']
            # Clean possible markdown
            content = content.replace("```json", "").replace("```", "").strip()
            data = json.loads(content)
            
            # Sanitize seminal_authors (ensure list of strings)
            cleaned_authors = []
            for a in data.get("seminal_authors", []):
                if isinstance(a, str):
                    cleaned_authors.append(a)
                elif isinstance(a, dict):
                    # Handle {"name": "Gaddis", ...} case
                    cleaned_authors.append(a.get("name", str(a)))
                else:
                    cleaned_authors.append(str(a))
            data["seminal_authors"] = cleaned_authors

            # Sanitize key_journals
            cleaned_journals = []
            for j in data.get("key_journals", []):
                if isinstance(j, str):
                    cleaned_journals.append(j)
                elif isinstance(j, dict):
                     cleaned_journals.append(j.get("title", j.get("name", str(j))))
                else:
                    cleaned_journals.append(str(j))
            data["key_journals"] = cleaned_journals
            
            return data
            
        except Exception as e:
            print(f"[SourceSelector] Expert ID failed: {e}")
            return {"field": "", "seminal_authors": [], "key_journals": []}


    def _precision_search(self, query: str) -> list:
        """
        Attempts to find exact matches for specific paper titles/queries.
        Returns a list of formatted sources IF a high-confidence match is found.
        """
        # Clean query of command words to help Semantic Scholar
        remove_words = ["find", "search", "look for", "get", "add", "the", "paper", "source", "article"]
        # Remove punctuation
        import string
        clean_query = query.lower().translate(str.maketrans('', '', string.punctuation))
        
        for w in remove_words:
            clean_query = clean_query.replace(f"{w} ", "") 
        clean_query = clean_query.strip()
        
        print(f"[Precision Search] Raw: '{query}' -> Clean: '{clean_query}'")

        raw_results = []
        seen_titles = set()
        
        # Try finding top 5 papers using cleaner query
        papers = self.retriever.search_papers(clean_query, limit=5)
        
        exact_matches = []
        high_impact_matches = []
        
        seen_exact_titles = set()
        
        for p in papers:
            # Clean title too for comparison
            title_clean = p['title'].lower().translate(str.maketrans('', '', string.punctuation))
            citations = p.get('citation_count', 0)
            
            # Logic: Bidirectional inclusion (Title Match)
            is_title_match = (title_clean in clean_query) or (clean_query in title_clean)
            
            if is_title_match:
                if p['title'] not in seen_exact_titles:
                    exact_matches.append(p)
                    seen_exact_titles.add(p['title'])
            elif citations > 500:
                high_impact_matches.append(p)
                
            if p['title'] not in seen_titles:
                raw_results.append(p)
                seen_titles.add(p['title'])
        
        # 1. Prefer Exact Title Matches (Return ONLY Top 1)
        if exact_matches:
            exact_matches.sort(key=lambda x: x.get('citation_count', 0), reverse=True)
            print(f"[Precision Search] Returning top 1 of {len(exact_matches)} exact matches.")
            return self._format_results([exact_matches[0]])

        # 2. Fallback to High Impact (If no title match, but we found huge papers)
        if high_impact_matches:
             # Sort by citations
             high_impact_matches.sort(key=lambda x: x.get('citation_count', 0), reverse=True)
             
             # If the top paper is MASSIVE (>2000 cites or significantly bigger than others), assume it's the target.
             # Return Top 1 to be "Precision" friendly.
             print(f"[Precision Search] Returning top 1 of {len(high_impact_matches)} high-impact results.")
             return self._format_results([high_impact_matches[0]])
            
        return []
            
        return []

    def _format_results(self, raw_results: list) -> list:
        """Standardizes sorting and output format."""
        
        # Sort and Select Top Sources
        def sort_key(item):
            if item['type'] == 'paper':
                return item.get('citation_count', 0)
            else:
                try:
                    return int(str(item.get('year', 0)).replace('Unknown', '0'))
                except:
                    return 0
        
        # Sort by impact/recency
        raw_results.sort(key=sort_key, reverse=True)
        
        # Take top 5 unique verified sources
        top_sources = raw_results[:5]
        
        return [
            {
                "title": s['title'],
                "author": s['author'],
                "year": str(s.get('year', 'Unknown')),
                "doi": s.get('doi'),
                "url": s.get('url'),
                "type": s['type'],
                "source_api": s.get('source_api', 'Unknown')
            }
            for s in top_sources
        ]
