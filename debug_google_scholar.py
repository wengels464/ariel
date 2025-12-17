from scholarly import scholarly
import time

def test_google_scholar():
    print("Testing Google Scholar via `scholarly` library...")
    
    queries = [
        "Cold War corporations United States",
        "military industrial complex history",
    ]
    
    for q in queries:
        print(f"\nQuery: '{q}'")
        start = time.time()
        
        try:
            search_query = scholarly.search_pubs(q)
            results = []
            
            for i, pub in enumerate(search_query):
                if i >= 3:  # Limit to 3 results
                    break
                    
                bib = pub.get('bib', {})
                title = bib.get('title', 'Unknown')
                author = bib.get('author', ['Unknown'])
                if isinstance(author, list):
                    author = ', '.join(author[:2])
                year = bib.get('pub_year', 'Unknown')
                citations = pub.get('num_citations', 0)
                
                results.append({
                    "title": title,
                    "author": author,
                    "year": year,
                    "citations": citations
                })
                
            elapsed = time.time() - start
            print(f"  Time: {elapsed:.2f}s")
            print(f"  Found {len(results)} results:")
            for r in results:
                print(f"    - {r['title']} ({r['year']}) [{r['citations']} citations]")
                
        except Exception as e:
            elapsed = time.time() - start
            print(f"  ❌ Error after {elapsed:.2f}s: {type(e).__name__}: {e}")

if __name__ == "__main__":
    test_google_scholar()
