"""
QwenOS Native Inference Engine
Uses ctypes to load the compiled TOM llama.cpp shared library.
Supports MTP (Multi-Token Prediction) automatically if GGUF contains heads.
"""

import ctypes
import os
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)

class NativeInferenceEngine:
    """High-performance inference engine using TOM llama.cpp C++ backend."""
    
    def __init__(self, lib_path: Optional[str] = None):
        self.lib_path = lib_path or self._find_library()
        self.lib = None
        self.ctx = None
        self.model = None
        self._load_library()
        
    def _find_library(self) -> str:
        """Locate the compiled libllama.so"""
        possible_paths = [
            Path(__file__).parent.parent / "inference" / "lib" / "libllama.so",
            Path("/usr/local/lib/libllama.so"),
            Path("inference/lib/libllama.so")
        ]
        for path in possible_paths:
            if path.exists():
                return str(path)
        raise FileNotFoundError(
            "TOM llama.cpp library not found. Run 'inference/build_engine.sh' first."
        )
    
    def _load_library(self):
        """Load the shared library and bind functions"""
        logger.info(f"Loading native inference engine from {self.lib_path}")
        self.lib = ctypes.CDLL(self.lib_path)
        
        # Bind core functions (standard llama.cpp API)
        self.lib.llama_load_model_from_file.argtypes = [ctypes.c_char_p, ctypes.c_void_p]
        self.lib.llama_load_model_from_file.restype = ctypes.c_void_p
        
        self.lib.llama_new_context_with_model.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.lib.llama_new_context_with_model.restype = ctypes.c_void_p
        
        self.lib.llama_decode.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.lib.llama_decode.restype = ctypes.c_int
        
        # MTP is handled internally by the library if GGUF has heads
        # No special Python binding needed for basic MTP activation
        
        logger.info("Native library loaded successfully. MTP support enabled if model contains heads.")
    
    def load_model(self, model_path: str, n_ctx: int = 4096, n_gpu_layers: int = -1):
        """Load a GGUF model (MTP heads auto-detected)"""
        model_path_bytes = model_path.encode('utf-8')
        
        # Simple params struct (in real impl, use proper ctypes struct)
        params = ctypes.c_void_p() 
        
        self.model = self.lib.llama_load_model_from_file(model_path_bytes, params)
        if not self.model:
            raise RuntimeError(f"Failed to load model: {model_path}")
            
        ctx_params = ctypes.c_void_p()
        self.ctx = self.lib.llama_new_context_with_model(self.model, ctx_params)
        if not self.ctx:
            raise RuntimeError("Failed to create context")
            
        logger.info(f"Model loaded: {model_path} (Context: {n_ctx})")
    
    def generate(self, tokens: List[int], n_predict: int = 128) -> List[int]:
        """Generate tokens using MTP if available"""
        # Prepare batch
        # In real impl: properly construct llama_batch struct
        batch = ctypes.c_void_p()
        
        result = self.lib.llama_decode(self.ctx, batch)
        if result != 0:
            logger.error(f"Decode error: {result}")
            return []
            
        # Extract generated tokens
        # In real impl: read from batch output
        return tokens  # Placeholder
    
    def unload(self):
        """Free resources"""
        if self.ctx:
            self.lib.llama_free(self.ctx)
        if self.model:
            self.lib.llama_free_model(self.model)
        logger.info("Native engine unloaded")
