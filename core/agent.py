from typing import TypedDict, List, Annotated, Dict, Any, Union
import operator
import json
from langgraph.graph import StateGraph, END
from core.llm import LLMManager
from core.rag import RAGManager
from core.scihub import SciHubDownloader
from core.libgen import LibGenBookDownloader
from core.source_selector import SourceSelector
from core.bibliography import Bibliography
import config

class AgentState(TypedDict):
    """
    Ariel 2.0 State: Chat-First, Tool-Enabled.
    """
    messages: List[Dict[str, str]] # Full conversation history
    bibliography: List[dict]       # Persistent Source List
    research_plan: List[str]       # Created by Planner Tool
    research_findings: List[str]   # Results from Research Tool
    next_step: str                 # 'respond' or 'tool_call'
    last_tool_output: str          # Output of the last tool execution

class ResearchAgent:
    def __init__(self, llm: LLMManager, rag: RAGManager, scihub: SciHubDownloader, libgen: LibGenBookDownloader, selector: SourceSelector, callback=None):
        self.llm = llm
        self.rag = rag
        self.scihub = scihub
        self.libgen = libgen
        self.selector = selector
        self.workflow = self._build_graph()
        self.callback = callback 

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("chatbot", self.chatbot_node)
        workflow.add_node("tools", self.tools_node)

        workflow.set_entry_point("chatbot")
        
        workflow.add_conditional_edges(
            "chatbot",
            self.route_chatbot,
            {
                "respond": END,      # LLM generated a text response for the user
                "tool_call": "tools" # LLM requested a tool execution
            }
        )
        
        workflow.add_edge("tools", "chatbot") # Loop back after tool execution
        
        return workflow.compile()

    @staticmethod
    def get_initial_state():
        return {
            "messages": [],
            "bibliography": [],
            "research_plan": [],
            "research_findings": [],
            "next_step": "",
            "last_tool_output": ""
        }

    def run(self, user_input: str, callback=None, previous_state=None):
        self.callback = callback
        
        if previous_state:
            state = previous_state.copy()
            # Append user message
            state['messages'].append({"role": "user", "content": user_input})
            # Reset temporary fields
            state['next_step'] = ""
            state['last_tool_output'] = ""
        else:
            state = self.get_initial_state()
            state['messages'].append({"role": "user", "content": user_input})

        return self.workflow.stream(state)

    def _load_constitution(self):
        """Loads the operational constitution from file."""
        import os
        paths = ["ariel_constitution.md", "../ariel_constitution.md", "d:/Desktop/ariel/ariel_constitution.md"]
        for p in paths:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        text = f.read()
                        print(f"DEBUG: Constitution loaded from {p}, len: {len(text)}")
                        return text
                except: continue
        print("DEBUG: Constitution NOT FOUND.")
        return "Constitution file not found. Follow standard academic research protocols."

    def chatbot_node(self, state: AgentState):
        """
        The Brain. Decides to talk or use a tool.
        Enforces the Ariel Constitution.
        """
        messages = state['messages']
        bib = Bibliography(state.get('bibliography', []))
        last_tool_out = state.get('last_tool_output', '')
        
        constitution_text = self._load_constitution()
        
        # Inject context about tools and current state
        system_prompt = f"""{constitution_text}
        
        CURRENT STATE:
        - Bibliography: {bib.count()} sources.
        - Research Plan: {len(state.get('research_plan', []))} items.
        
        AVAILABLE TOOLS:
        1. SEARCH_SOURCES(query: str, type: str="both")
           - Finds books/papers. Use 'type="academic"' for papers, 'web' for general.
           - Trigger on: "Find books on X", "Add sources about Y".
           
        2. GENERATE_PLAN(topic: str)
           - Creates a research plan based on the bibliography.
           - Trigger on: "Plan the research", "Create an outline", "Ingest and proceed".
           - PRE-CONDITION: You should usually have sources first.
           
        3. EXECUTE_RESEARCH()
           - Executes the research process.
           - Trigger on: "Go ahead", "Execute step 2", "Do the research".
           - NOTE: Unilke a standard LLM, you CAN run this tool to perform real work. Use it!
           
        FORMAT FOR TOOL CALLING:
        To call a tool, your response must START with:
        TOOL: <TOOL_NAME>
        ARGS: <JSON_ARGS>
        
        Example:
        TOOL: SEARCH_SOURCES
        ARGS: {{"query": "Leonard Susskind holographic principle"}}
        
        If not calling a tool, just write your response normally.
        Example:
        TOOL: SEARCH_SOURCES
        ARGS: {{"query": "Leonard Susskind holographic principle"}}
        
        If not calling a tool, just write your response normally.
        
        LAST TOOL OUTPUT (if any):
        {last_tool_out}
        
        CRITICAL REMINDER:
        - Identity: You ARE Ariel.
        - Capabilities: You CAN research.
        - Honesty: You MUST NOT hallucinate sources.
        
        TRIGGER WARNING - FORCE TOOL USE:
        If the user input contains words like "Find", "Search", "Add", "Look for", "Bibliography", or names of papers/authors:
        1. You MUST use 'SEARCH_SOURCES' immediately.
        2. Do NOT write a long text response explaining the paper. Call the tool first.
        3. If you just write text, the user sees NOTHING in their database.
        
        Input: "{messages[-1]['content']}" -> Decision: ...
        """
        
        # Prepare messages for LLM (System + Chat History)
        llm_messages = [{"role": "system", "content": system_prompt}] + messages
        
        # --- HEURISTIC OVERRIDE for Reliability ---
        # 7B models sometimes ignore system prompts for tool calling.
        # We enforce tool usage for clear "Search/Find" intents.
        # GUARD: Only trigger if we haven't just run a tool (prevents recursion)
        last_tool_out = state.get('last_tool_output', '')
        last_user_msg = messages[-1]['content']
        
        if not last_tool_out and messages[-1]['role'] == 'user':
            lower_msg = last_user_msg.lower()
            triggers = ["find ", "search ", "look for ", "add source", "add paper", "get paper"]
            
            if any(t in lower_msg for t in triggers):
                print(f"DEBUG: Heuristic Triggered for '{last_user_msg}'")
                
                # Safely construct JSON args
                args_payload = json.dumps({"query": last_user_msg})
                tool_content = f"TOOL: SEARCH_SOURCES\nARGS: {args_payload}"
                
                return {
                    "next_step": "tool_call",
                    "messages": messages + [{"role": "assistant", "content": tool_content}]
                }
        # ------------------------------------------

        try:
            resp = self.llm.complete(llm_messages, max_tokens=4000)
            content = resp['choices'][0]['message']['content']
            
            if content.strip().startswith("TOOL:"):
                # Parse tool call
                lines = content.split('\n')
                tool_name = lines[0].replace("TOOL:", "").strip()
                args_str = " ".join(lines[1:]).replace("ARGS:", "").strip()
                return {
                    "next_step": "tool_call", 
                    "messages": messages + [{"role": "assistant", "content": content}],
                    # Store tool info in a temp way if needed, or parse in tools_node
                    "temp_tool_call": {"name": tool_name, "args": args_str}
                }
            else:
                return {
                    "next_step": "respond", 
                    "messages": messages + [{"role": "assistant", "content": content}]
                }
        except Exception as e:
            print(f"Chatbot Error: {e}")
            return {"next_step": "respond", "messages": messages + [{"role": "assistant", "content": "I encountered an error processing your request."}]}

    def tools_node(self, state: AgentState):
        """
        Executes the requested tool.
        """
        # We need to retrieve the tool call from the LAST message or passed state
        # In chatbot_node I added 'temp_tool_call' to the return, check if it persists in state
        # LangGraph merges updates. If I didn't define temp_tool_call in AgentState, it might be lost or kept in kwargs.
        # Let's verify AgentState definition. I didn't add it.
        # Better: Parse the last message content.
        
        last_msg = state['messages'][-1]['content']
        lines = last_msg.split('\n')
        tool_name = lines[0].replace("TOOL:", "").strip()
        args_str = " ".join(lines[1:]).replace("ARGS:", "").strip()
        
        output = f"Tool {tool_name} executed."
        
        try:
            import json
            args = json.loads(args_str) if args_str else {}
        except:
            args = {} # simplistic parsing
            
        if self.callback:
            self.callback(f"⚙️ **Executing Tool:** `{tool_name}`...")

        # --- TOOL IMPLEMENTATIONS ---
        
        if tool_name == "SEARCH_SOURCES":
            output, updates = self.tool_search_sources(state, args.get("query", ""), args.get("type", "both"))
            
        elif tool_name == "GENERATE_PLAN":
            output, updates = self.tool_generate_plan(state, args.get("topic", ""))
            
        elif tool_name == "EXECUTE_RESEARCH":
             output, updates = self.tool_execute_research(state)
            
        else:
            output = f"Error: Tool {tool_name} not found."
            updates = {}

        return {"last_tool_output": output, "next_step": "chatbot", **updates} 

    def route_chatbot(self, state: AgentState):
        return state.get("next_step", "respond")

    # --- TOOL METHODS ---

    def tool_search_sources(self, state: AgentState, query: str, search_type: str):
        if not query: return "Error: No query provided.", {}
        
        bib = Bibliography(state.get('bibliography', []))
        
        if self.callback: self.callback(f"🔍 Searching: '{query}' ({search_type})")
        
        candidates = self.selector.select_sources(query, "", callback=self.callback)
        added = 0
        for cand in candidates:
            if bib.add_source(cand): added += 1
            
        output = f"Found {len(candidates)} candidates. Added {added} new unique sources to bibliography."
        return output, {"bibliography": bib.get_list()}

    def tool_generate_plan(self, state: AgentState, topic: str):
        bib = Bibliography(state.get('bibliography', []))
        if bib.count() == 0: return "Error: No sources to plan from.", {}
        
        # Simple Mock Plan for now (or move logic here)
        plan = [f"Analyze {s['title']}" for s in bib.get_list()[:3]]
        output = f"Generated Research Plan with {len(plan)} steps."
        return output, {"research_plan": plan}

    def tool_execute_research(self, state: AgentState):
        return "Research execution simulation complete.", {}
