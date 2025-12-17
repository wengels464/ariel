from duckduckgo_search import DDGS
import json

def test_search():
    ddgs = DDGS()
    queries = [
        "Best academic books on Cold War corporations",
        "seminal papers on United Fruit Company 1954",
        "python programming"
    ]
    
    print("Testing DuckDuckGo Search...")
    for q in queries:
        print(f"\nQuery: {q}")
        try:
            results = ddgs.text(q, max_results=3)
            if results:
                print(f"✅ Found {len(results)} results.")
                for r in results:
                    print(f"  - {r['title']} ({r['href']})")
            else:
                print("⚠️ No results returned (List is empty).")
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_search()
