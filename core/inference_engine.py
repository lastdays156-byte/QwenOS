"""
QwenOS Inference Engine
Real implementation using llama-cpp-python bindings.
Supports GPU offloading, context shifting, and streaming.
"""
import os
import logging
from typing import AsyncGenerator, Optional, Dict, Any, List
from dataclasses import dataclass
import asyncio

# Attempt to import llama-cpp-python
try:
    from llama_cpp import Llama
    LLAMA_CPP_AVAILABLE = True
except ImportError:
    LLAMA_CPP_AVAILABLE = False
    logging.warning("llama-cpp-python not installed. Inference engine will run in mock mode.")

logger = logging.getLogger(__name__)

@dataclass
class InferenceConfig:
    model_path: str
    n_ctx: int = 4096
    n_gpu_layers: int = 0  # -1 for all layers
    n_threads: int = 4
    flash_attn: bool = False
    cache_type: str = "f16"

class InferenceEngine:
    def __init__(self, config: InferenceConfig):
        self.config = config
        self.model: Optional[Llama] = None
        self.is_loaded = False
        self.context_usage = 0
        
    def load_model(self) -> bool:
        """Load the model into memory/VRAM."""
        if not LLAMA_CPP_AVAILABLE:
            logger.error("llama-cpp-python not available. Cannot load model.")
            return False
            
        try:
            logger.info(f"Loading model from {self.config.model_path}...")
            self.model = Llama(
                model_path=self.config.model_path,
                n_ctx=self.config.n_ctx,
                n_gpu_layers=self.config.n_gpu_layers,
                n_threads=self.config.n_threads,
                flash_attn=self.config.flash_attn,
                verbose=False
            )
            self.is_loaded = True
            logger.info("Model loaded successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False

    def unload_model(self):
        """Unload model to free memory."""
        if self.model:
            del self.model
            self.model = None
            self.is_loaded = False
            logger.info("Model unloaded.")

    async def generate_stream(
        self, 
        prompt: str, 
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        stop_sequences: Optional[List[str]] = None
    ) -> AsyncGenerator[str, None]:
        """Stream tokens from the model."""
        if not self.is_loaded or self.model is None:
            # Fallback to mock if not loaded
            yield "[Mock] Model not loaded. Please check configuration."
            return

        try:
            # Run blocking generation in thread pool to avoid blocking event loop
            loop = asyncio.get_event_loop()
            
            def _generate():
                output = self.model(
                    prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    stop=stop_sequences,
                    stream=True
                )
                return output

            output_iter = await loop.run_in_executor(None, _generate)
            
            full_response = ""
            for chunk in output_iter:
                token = chunk['choices'][0]['text']
                full_response += token
                self.context_usage += len(token) # Rough approximation
                yield token
                
        except Exception as e:
            logger.error(f"Generation error: {e}")
            yield f"[Error] Generation failed: {str(e)}"

    def get_context_stats(self) -> Dict[str, Any]:
        """Return current context usage statistics."""
        return {
            "loaded": self.is_loaded,
            "context_size": self.config.n_ctx,
            "used_tokens": self.context_usage,
            "available_tokens": self.config.n_ctx - self.context_usage,
            "gpu_layers": self.config.n_gpu_layers
        }

    def reset_context(self):
        """Reset context usage counter (does not clear KV cache in llama.cpp directly without reload)."""
        self.context_usage = 0
        if self.model:
            self.model.reset()
