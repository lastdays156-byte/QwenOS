"""
QwenOS Python-Rust Bridge
Handles communication between the Python logic core and the Rust/Tauri UI backend.
Uses JSON-RPC over stdin/stdout or local sockets.
"""
import json
import logging
import asyncio
from typing import Any, Dict, Optional, Callable
from dataclasses import dataclass, asdict
import uuid

logger = logging.getLogger(__name__)

@dataclass
class RPCRequest:
    jsonrpc: str = "2.0"
    id: str = ""
    method: str = ""
    params: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())

    def to_json(self) -> str:
        return json.dumps(asdict(self))

@dataclass
class RPCResponse:
    jsonrpc: str = "2.0"
    id: str
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=lambda o: o.__dict__ if hasattr(o, '__dict__') else str(o))

class BridgeProtocol:
    """Defines the standard methods available across the bridge."""
    
    # Memory Operations
    MEMORY_QUERY = "memory.query"
    MEMORY_INSERT = "memory.insert"
    MEMORY_COMPACT = "memory.compact"
    
    # Agent Operations
    AGENT_CREATE = "agent.create"
    AGENT_STOP = "agent.stop"
    AGENT_SEND_MESSAGE = "agent.send_message"
    
    # Tool Operations
    TOOL_INVOKE = "tool.invoke"
    TOOL_LIST = "tool.list"
    
    # System Operations
    SYSTEM_STATUS = "system.status"
    SYSTEM_SHUTDOWN = "system.shutdown"
    
    # Model Operations
    MODEL_LOAD = "model.load"
    MODEL_UNLOAD = "model.unload"
    MODEL_STATS = "model.stats"

class PythonRustBridge:
    def __init__(self):
        self.request_handlers: Dict[str, Callable] = {}
        self.is_connected = False
        
    def register_handler(self, method: str, handler: Callable):
        """Register a Python function to handle a specific RPC method."""
        self.request_handlers[method] = handler
        logger.debug(f"Registered handler for {method}")
        
    async def handle_request(self, request_json: str) -> str:
        """Process an incoming JSON-RPC request from Rust."""
        try:
            data = json.loads(request_json)
            request = RPCRequest(**data)
            
            logger.debug(f"Received request: {request.method} (ID: {request.id})")
            
            if request.method not in self.request_handlers:
                response = RPCResponse(
                    id=request.id,
                    error={"code": -32601, "message": f"Method not found: {request.method}"}
                )
                return response.to_json()
                
            handler = self.request_handlers[request.method]
            
            # Execute handler (could be sync or async)
            if asyncio.iscoroutinefunction(handler):
                result = await handler(request.params or {})
            else:
                result = handler(request.params or {})
                
            response = RPCResponse(id=request.id, result=result)
            return response.to_json()
            
        except Exception as e:
            logger.error(f"Error handling request: {e}")
            error_response = RPCResponse(
                id=data.get('id', 'unknown'),
                error={"code": -32603, "message": str(e)}
            )
            return error_response.to_json()

    async def run_stdio_server(self):
        """Run the bridge server reading from stdin and writing to stdout."""
        logger.info("Starting Python-Rust Bridge (STDIO mode)...")
        self.is_connected = True
        
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        loop = asyncio.get_event_loop()
        await loop.connect_read_pipe(lambda: protocol, sys.stdin)

        writer = await asyncio.open_connection(writer=asyncio.StreamWriter(loop, reader, protocol, None))
        
        while self.is_connected:
            try:
                line = await reader.readline()
                if not line:
                    break
                    
                request_json = line.decode('utf-8').strip()
                if not request_json:
                    continue
                    
                response_json = await self.handle_request(request_json)
                
                # Write response
                writer.write((response_json + "\n").encode('utf-8'))
                await writer.drain()
                
            except Exception as e:
                logger.error(f"Bridge communication error: {e}")
                break
                
        logger.info("Python-Rust Bridge stopped.")

# Helper to easily connect engine methods to the bridge
def auto_register_bridge(bridge: PythonRustBridge, instance: Any, prefix: str):
    """Automatically register all public methods of an instance to the bridge."""
    for attr_name in dir(instance):
        if not attr_name.startswith('_'):
            attr = getattr(instance, attr_name)
            if callable(attr):
                method_name = f"{prefix}.{attr_name}"
                bridge.register_handler(method_name, attr)
                logger.debug(f"Auto-registered {method_name}")

import sys
