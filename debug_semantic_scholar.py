import requests
import time

def test_direct_api():
    print("Testing Semantic Scholar via DIRECT HTTP API...")
    
    headers = {"User-Agent": "Ariel/1.0"}
    base_url = "https://api.semanticscholar.org/graph/v1/paper/search"
    
    queries = [
        "deep learning",
        "Cold War economics",
    ]
    
    for q in queries:
        print(f"\nQuery: '{q}'")
        start = time.time()
        
        params = {
            "query": q,
            "limit": 5,
            "fields": "title,authors,year,venue,citationCount"
        }
        
        try:
            resp = requests.get(base_url, params=params, headers=headers, timeout=10)
            elapsed = time.time() - start
            print(f"  Time: {elapsed:.2f}s | Status: {resp.status_code}")
            
            if resp.status_code == 200:
                data = resp.json()
                items = data.get("data", [])
                print(f"  Found {len(items)} results:")
                for r in items:
                    cites = r.get("citationCount", 0)
                    print(f"    - {r['title']} ({r.get('year')}) [{cites} citations]")
            else:
                print(f"  ⚠️ Error: {resp.text}")
                
        except Exception as e:
            elapsed = time.time() - start
            print(f"  ❌ Error after {elapsed:.2f}s: {e}")

if __name__ == "__main__":
    test_direct_api()
