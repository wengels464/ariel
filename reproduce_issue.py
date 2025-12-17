from core.source_selector import SourceSelector
from core.llm import LLMManager
import json

def test_search():
    print("🚀 Initializing SourceSelector...")
    try:
        llm = LLMManager()
        selector = SourceSelector(llm)
    except Exception as e:
        print(f"Failed to init: {e}")
        return

    query = "Find the paper Attention is All You Need by Vaswani"
    print(f"\n🔎 Testing Query: '{query}'")
    
    def callback(msg):
        print(f"   [Callback] {msg}")

    results = selector.select_sources(query, "", callback=callback)
    
    print(f"\n✅ Found {len(results)} sources (Expected: 1):")
    for i, res in enumerate(results):
        print(f"\n--- Result {i+1} ---")
        print(f"Title: {res['title']}")
        print(f"Author: {res['author']}")
        print(f"Year: {res['year']}")
        print(f"DOI: {res.get('doi')}")
        print(f"URL: {res.get('url')}")
        print(f"Source: {res.get('source_api')}")

if __name__ == "__main__":
    test_search()
