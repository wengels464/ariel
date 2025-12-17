from core.metadata_retriever import MetadataRetriever
import json

def test_retriever():
    retriever = MetadataRetriever()
    queries = [
        "Cold War Economics",
        "United Fruit Company 1954",
        "Deep Learning Transformers"
    ]
    
    print("Testing MetadataRetriever (OpenLibrary & CrossRef)...")
    
    for q in queries:
        print(f"\nQUERY: {q}")
        
        # Test 1: Books (OpenLibrary)
        print("  Checking OpenLibrary...")
        books = retriever.search_books(q, limit=3)
        if books:
            for b in books:
                print(f"    [BOOK] {b['title']} ({b['year']}) by {b['author']}")
        else:
            print("    ⚠️ No Books Found.")

        # Test 2: Papers (CrossRef)
        print("  Checking CrossRef...")
        papers = retriever.search_papers(q, limit=3)
        if papers:
            for p in papers:
                 print(f"    [PAPER] {p['title']} ({p['year']}) - {p['doi']}")
        else:
             print("    ⚠️ No Papers Found.")

if __name__ == "__main__":
    test_retriever()
