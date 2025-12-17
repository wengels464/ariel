import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.bibliography import Bibliography

def test_bib_update():
    print("🧪 Testing Bibliography State Logic")
    
    # 1. Mock Initial State
    state = {"bibliography": []}
    print(f"Initial State: {state}")
    
    # 2. Add Sources (Simulate Tool Logic)
    bib = Bibliography(state.get('bibliography', []))
    dummy_source = {
        "id": "123", 
        "title": "Test Paper", 
        "url": "http://example.com"
    }
    
    added = bib.add_source(dummy_source)
    print(f"Added Source? {added}")
    
    # 3. Simulate Agent Return
    updates = {"bibliography": bib.get_list()}
    print(f"Tool Updates: {updates}")
    
    # 4. Simulate App State Update
    state.update(updates)
    print(f"Updated State: {state}")
    
    # 5. Verify Persistence
    if len(state['bibliography']) == 1 and state['bibliography'][0]['title'] == "Test Paper":
        print("✅ SUCCESS: State updated correctly.")
    else:
        print("❌ FAILURE: State did not persist source.")

if __name__ == "__main__":
    test_bib_update()
