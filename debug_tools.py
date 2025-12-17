import sys
import os
import time

# Ensure we can import core modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.agent import ResearchAgent

def test_tools():
    print("🚀 STARTING VERBOSE TOOL TEST SUITE")
    print("=======================================")
    
    agent = ResearchAgent(callback=print) # Use print as callback to see logs
    
    print("\n[TEST 1] Testing Search Tool (Expecting Success)")
    print("   Action: calling tool_search_sources('quantum mechanics', 'academic')")
    state = {"bibliography": []}
    
    start_t = time.time()
    try:
        output, updates = agent.tool_search_sources(state, "quantum mechanics", "academic")
        print(f"   ✅ Tool Completed in {time.time() - start_t:.2f}s")
        print(f"   Output: {output}")
        print(f"   State Updates: {updates.keys()}")
        if "bibliography" in updates and len(updates['bibliography']) > 0:
            print(f"   SUCCESS: Bibliography has {len(updates['bibliography'])} items.")
        else:
            print("   WARNING: Bibliography is empty (Might be network issue or no results).")
    except Exception as e:
        print(f"   ❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

    print("\n[TEST 2] Testing Plan Tool (Expecting Validation Error)")
    print("   Action: calling tool_generate_plan without sources")
    state = {"bibliography": []}
    output, updates = agent.tool_generate_plan(state, "quantum")
    print(f"   Output: {output}")
    if "Error" in output:
        print("   ✅ SUCCESS: Correctly identified empty bibliography.")
    else:
        print("   ❌ FAILURE: Should have errored on empty bib.")

    print("\n=======================================")
    print("🏁 TEST SUITE COMPLETE")

if __name__ == "__main__":
    test_tools()
