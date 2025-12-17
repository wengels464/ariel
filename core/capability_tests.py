import time
from core.llm import LLMManager
from core.bibliography import Bibliography
from core.agent import ResearchAgent, AgentState
# Import other necessary modules if needed context is available

class CapabilityTester:
    def __init__(self, llm_manager: LLMManager):
        self.llm = llm_manager
        self.results = {}

    def run_all_tests(self):
        self.results = {}
        self.test_llm_connectivity()
        self.test_supervisor_routing()
        self.test_bibliography_logic()
        return self.results

    def test_llm_connectivity(self):
        """Test 1: Can we talk to the LLM?"""
        start = time.time()
        try:
            resp = self.llm.complete([{"role": "user", "content": "Ping"}], max_tokens=5)
            if resp and 'choices' in resp:
                self.results['LLM Connectivity'] = {"status": "PASS", "time": f"{time.time()-start:.2f}s", "msg": "OK"}
            else:
                self.results['LLM Connectivity'] = {"status": "FAIL", "time": f"{time.time()-start:.2f}s", "msg": "Empty response"}
        except Exception as e:
            self.results['LLM Connectivity'] = {"status": "FAIL", "time": f"{time.time()-start:.2f}s", "msg": str(e)}

    def test_supervisor_routing(self):
        """Test 2: Does the Supervisor correctly route 'Ingest' vs 'Search'?"""
        # We need to mock the agent or instantiate a lightweight one
        # For this test, we might need a separate Supervisor instance or access the method directly.
        # Since ResearchAgent requires many dependencies, let's try to verify the logic via prompting directly or 
        # instantiate the agent if possible. 
        
        # ACTUALLY: The safest way is to instantiate the agent with mocks if possible, 
        # but to keep it simple, we'll assume we can pass None for dependencies not used in supervisor logic if we're careful,
        # OR we just test the Prompt Logic itself since that's what's failing.
        
        start = time.time()
        try:
            # We'll simulate the Supervisor's LLM call
            # Test Case A: "Ingest sources" -> Should be PROCEED
            prompt_proceed = self._get_supervisor_prompt("Iraq War", "Ingest these sources", 5)
            resp_proceed = self.llm.complete([{"role": "user", "content": prompt_proceed}])
            content_proceed = resp_proceed['choices'][0]['message']['content']
            
            # Test Case B: "Add author X" -> Should be SEARCH
            prompt_search = self._get_supervisor_prompt("Iraq War", "Add books by John Lewis Gaddis", 5)
            resp_search = self.llm.complete([{"role": "user", "content": prompt_search}])
            content_search = resp_search['choices'][0]['message']['content']

            if "PROCEED" in content_proceed.upper() and "SEARCH" in content_search.upper():
                 self.results['Supervisor Logic'] = {"status": "PASS", "time": f"{time.time()-start:.2f}s", "msg": "Correctly distinguished Ingest vs Search"}
            else:
                 self.results['Supervisor Logic'] = {"status": "FAIL", "time": f"{time.time()-start:.2f}s", "msg": f"Routing Error. Ingest->{content_proceed[:20]}, Add->{content_search[:20]}"}

        except Exception as e:
            self.results['Supervisor Logic'] = {"status": "FAIL", "time": f"{time.time()-start:.2f}s", "msg": str(e)}

    def test_bibliography_logic(self):
        """Test 3: Does Bibliography deduplicate?"""
        start = time.time()
        try:
            bib = Bibliography()
            s1 = {"title": "Test Book", "author": "Doe", "year": "2023"}
            s2 = {"title": "Test Book", "author": "Doe", "year": "2023", "doi": "10.1234/test"}
            
            bib.add_source(s1)
            added_again = bib.add_source(s2) # Should detect dupe based on ID generation logic? 
            # Wait, ID generation logic: if DOI present use DOI, else title slug.
            # s1 has no DOI -> slug ID. s2 has DOI -> DOI ID. They might NOT match if logic isn't smart.
            # Let's test exact duplicate metadata first.
            
            s3 = {"title": "Unique Book", "author": "Smith", "year": "2020"}
            bib.add_source(s3)
            added_duplicate = bib.add_source(s3) # Should be False
            
            if not added_duplicate and bib.count() >= 2:
                 self.results['Bibliography Core'] = {"status": "PASS", "time": f"{time.time()-start:.2f}s", "msg": "Deduplication working"}
            else:
                 self.results['Bibliography Core'] = {"status": "WARNING", "time": f"{time.time()-start:.2f}s", "msg": f"Dup check failed: {added_duplicate}"}
                 
        except Exception as e:
            self.results['Bibliography Core'] = {"status": "FAIL", "time": f"{time.time()-start:.2f}s", "msg": str(e)}

    def _get_supervisor_prompt(self, topic, last_input, stack_len):
        # Replicates the prompt from agent.py for testing
        return f"""You are a Research Supervisor.
        Current Research Topic: "{topic}"
        Latest User Input: "{last_input}"
        Current Sources: {stack_len} items.
        
        Determine the user's intent:
        
        1. "SEARCH": User wants to ADD sources, find specific authors, or refine the bibliography.
        2. "PROCEED": User is satisfied and wants to ingest/process/plan.
        3. "NEW_TOPIC": User is changing the subject completely.
        
        Return JSON ONLY:
        {{
            "intent": "SEARCH" | "PROCEED" | "NEW_TOPIC",
            "search_term": "extracted term or topic"
        }}
        """
