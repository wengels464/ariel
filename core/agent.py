from typing import TypedDict, List, Annotated
import operator
from langgraph.graph import StateGraph, END
from core.llm import LLMManager
from core.rag import RAGManager
from core.scihub import SciHubDownloader
import config

class AgentState(TypedDict):
    """
    The state of the Deep Research Agent.
    """
    original_query: str
    baseline_report: str # Stage 1: Internal Knowledge
    critique: str        # Stage 2: Gap Analysis / Research Manifest
    sub_questions: List[str]
    findings: Annotated[List[str], operator.add] # Append-only list
    steps_taken: int
    current_question: str # The question currently being researched
    report: str

class ResearchAgent:
    def __init__(self, llm: LLMManager, rag: RAGManager, scihub: SciHubDownloader):
        self.llm = llm
        self.rag = rag
        self.scihub = scihub
        self.workflow = self._build_graph()

    def _build_graph(self):
        # 1. Initialize Graph
        workflow = StateGraph(AgentState)

        # 2. Add Nodes
        workflow.add_node("baseline", self.baseline_node) # Stage 1
        workflow.add_node("critique", self.critique_node) # Stage 2
        workflow.add_node("planner", self.plan_node)
        workflow.add_node("researcher", self.research_node)
        workflow.add_node("writer", self.write_node)

        # 3. Define Edges
        workflow.set_entry_point("baseline")
        
        # Baseline -> Critique
        workflow.add_edge("baseline", "critique")
        
        # Critique -> Planner (Using the manifest to plan)
        workflow.add_edge("critique", "planner")
        
        # Planner -> Researcher (start loop)
        workflow.add_edge("planner", "researcher")
        
        # Researcher -> Researcher (loop) OR Writer (finish)
        workflow.add_conditional_edges(
            "researcher",
            self.should_continue,
            {
                "continue": "researcher",
                "finish": "writer"
            }
        )
        
        workflow.add_edge("writer", END)
        
        return workflow.compile()

    def run(self, query: str):
        """
        Execute the agent on a query.
        Returns a generator of state updates.
        """
        initial_state = {
            "original_query": query,
            "baseline_report": "",
            "critique": "",
            "sub_questions": [],
            "findings": [],
            "steps_taken": 0,
            "current_question": "",
            "report": ""
        }
        return self.workflow.stream(initial_state)

    # --- Nodes ---
    
    def baseline_node(self, state: AgentState):
        """
        Stage 1: The Internal Baseline.
        Captures the model's System 1 thinking / prior knowledge.
        """
        print("[Agent] Stage 1: Establishing Internal Baseline...")
        query = state['original_query']
        
        prompt = f"""You are an expert researcher. 
        User Query: "{query}"
        
        Write a preliminary answer based ONLY on your internal knowledge. 
        Do not look up new information yet.
        Be comprehensive but honest about uncertainties.
        """
        
        try:
            messages = [{"role": "user", "content": prompt}]
            response_obj = self.llm.complete(messages, max_tokens=1000)
            baseline = response_obj['choices'][0]['message']['content']
            
            with open("debug_agent.log", "a") as f:
                f.write(f"\n[BASELINE_NODE] Report:\n{baseline}\n")
                
            return {"baseline_report": baseline}
        except Exception as e:
            print(f"[ERROR] BASELINE_NODE FAILED: {e}")
            raise e

    def critique_node(self, state: AgentState):
        """
        Stage 2: Critical Dissection (Gap Analysis).
        Identifies assumptions, missing evidence, and counterclaims.
        """
        print("[Agent] Stage 2: Performing Gap Analysis...")
        # Unwrap state if needed (defensive)
        if isinstance(state, tuple):
             state = state[0]
             
        baseline = state.get("baseline_report", "")
        query = state['original_query']
        
        prompt = f"""You are a "Red Team" Adversarial Critic.
        
        The research team has produced a preliminary baseline report on: "{query}"
        
        Baseline Report:
        {baseline}
        
        Your Job: Dissect this report to create a "Research Manifest" for Stage 3.
        1. Identify 3 Key Assumptions that need verification.
        2. Highlight 3 Specific claims that lack evidence.
        3. Propose 3 Counter-claims or alternative viewpoints that should be investigated.
        
        Format as a bulleted list.
        """
        
        try:
            messages = [{"role": "user", "content": prompt}]
            response_obj = self.llm.complete(messages, max_tokens=1000)
            critique = response_obj['choices'][0]['message']['content']
            
            with open("debug_agent.log", "a") as f:
                f.write(f"\n[CRITIQUE_NODE] Analysis:\n{critique}\n")
                
            return {"critique": critique}
        except Exception as e:
            print(f"[ERROR] CRITIQUE_NODE FAILED: {e}")
            raise e

    def plan_node(self, state: AgentState):
        """
        Breaks the original query into sub-questions.
        Strategy: Use the Critique to guide research.
        """
        # Debug Logging
        with open("debug_agent.log", "a") as f:
            f.write(f"\n[PLAN_NODE] State Type: {type(state)}\n")
            f.write(f"[PLAN_NODE] State: {str(state)}\n")
        
        try:
            # LangGraph might pass state as a dict or an object depending on version/config
            if isinstance(state, tuple):
                 with open("debug_agent.log", "a") as f:
                     f.write("[PLAN_NODE] Detected tuple, unwrapping...\n")
                 state = state[0]
            
            display_query = state['original_query']
            critique = state.get('critique', '')
            
            print(f"[Agent] Planning for: {display_query}")
            
            prompt = f"""You are a senior research lead. 
            The user wants to know: "{display_query}"
            
            You have received a "Gap Analysis" from the Red Team:
            {critique}
            
            Based on this analysis, generate 3 specific, targeted research questions that will address these gaps, verify assumptions, and find missing evidence.
            Return ONLY the questions, one per line. Do not number them.
            """
            
            messages = [{"role": "user", "content": prompt}]
            response_obj = self.llm.complete(messages, max_tokens=200)
            response_text = response_obj['choices'][0]['message']['content']
            questions = [q.strip() for q in response_text.split('\n') if q.strip()]
            
            # Limit to top 3 to prevent infinite loops
            questions = questions[:3]
            
            return {"sub_questions": questions}
        except Exception as e:
            with open("debug_agent.log", "a") as f:
                f.write(f"[ERROR] PLAN_NODE FAILED: {e}\n")
            print(f"[ERROR] PLAN_NODE FAILED: {e}")
            raise e

    def research_node(self, state: AgentState):
        """
        Takes the next sub-question and researches it.
        """
        print(f"[DEBUG] RESEARCH_NODE State Type: {type(state)}")
        # print(f"[DEBUG] RESEARCH_NODE State: {state}") # Findings might be huge
        
        try:
            questions = state['sub_questions']
            steps = state['steps_taken']
            
            if steps >= len(questions):
                return {"current_question": None}
                
            current_q = questions[steps]
            print(f"[Agent] Researching: {current_q}")
            
            # 1. Try RAG first
            rag_results = self.rag.query(current_q, n_results=3, distance_threshold=1.2)
            
            context = ""
            if rag_results['documents'] and rag_results['documents'][0]:
                for doc in rag_results['documents'][0]:
                    context += f"{doc}\n\n"
            
            summary_prompt = f"""You are a researcher.
            Question: {current_q}
            
            Context from Knowledge Base:
            {context if context else "No specific documents found."}
            
            Summarize the answer to the question based on the context. 
            If the context is empty, use your general knowledge but note that it is external knowledge.
            Keep it concise (1 paragraph).
            """
            
            messages = [{"role": "user", "content": summary_prompt}]
            response_obj = self.llm.complete(messages, max_tokens=300)
            finding = response_obj['choices'][0]['message']['content']
            
            return {
                "findings": [f"**Q: {current_q}**\n{finding}"], 
                "steps_taken": steps + 1,
                "current_question": current_q
            }
        except Exception as e:
            print(f"[ERROR] RESEARCH_NODE FAILED: {e}")
            raise e

    def write_node(self, state: AgentState):
        """
        Synthesizes the final report.
        """
        # Unwrap state if needed
        if isinstance(state, tuple):
             state = state[0]
             
        print("[Agent] Writing final report...")
        findings_text = "\n\n".join(state['findings'])
        
        final_prompt = f"""You are a research writer.
        User Query: {state['original_query']}
        
        Here are the findings from the research team:
        {findings_text}
        
        Write a comprehensive final answer to the user's query.
        Structure it with headings.
        """
        
        messages = [{"role": "user", "content": final_prompt}]
        response_obj = self.llm.complete(messages, max_tokens=1000)
        final_report = response_obj['choices'][0]['message']['content']
        return {"report": final_report}

    def should_continue(self, state: AgentState):
        """
        Determines if we have researched all questions.
        """
        if state['steps_taken'] < len(state['sub_questions']):
            return "continue"
        return "finish"
