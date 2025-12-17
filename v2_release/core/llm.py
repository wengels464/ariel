from llama_cpp import Llama
import config
import os

class LLMManager:
    def __init__(self, model_path: str = None):
        if model_path is None:
            model_path = str(config.MODEL_PATH)
        
        self.model_path = model_path
        
        # Check if model exists
        if not os.path.exists(self.model_path):
            # We can't init Llama if model is missing.
            # In app, we should handle this gracefully.
            self.llm = None
            print(f"Warning: Model not found at {self.model_path}")
            return

        # Initialize Llama with GPU offloading
        self.llm = Llama(
            model_path=self.model_path,
            n_gpu_layers=config.N_GPU_LAYERS,
            n_ctx=4096, # Larger context for research
            verbose=True
        )

    def complete(self, messages: list, max_tokens: int = 2048, temperature: float = 0.7, stream: bool = False):
        """
        Generate a completion using the chat format.
        messages: List of {"role":Str, "content":Str}
        stream: Whether to stream the response
        """
        if not self.llm:
            return "Error: Model not loaded."
            
        return self.llm.create_chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=stream
        )
