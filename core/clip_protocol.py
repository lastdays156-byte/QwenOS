"""
QwenOS CLIP Protocol (CLI Interoperability Protocol)
Enables bi-directional communication with external AI agents via STDIN/STDOUT.
"""
import json
import sys
import asyncio
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum

class MessageType(Enum):
    HANDSHAKE = "handshake"
    CONTEXT_PUSH = "context_push"
    TOOL_INVOKE = "tool_invoke"
    TOOL_RESULT = "tool_result"
    SESSION_SYNC = "session_sync"
    ERROR = "error"
    HEARTBEAT = "heartbeat"

@dataclass
class ClipMessage:
    type: str
    payload: Dict[str, Any]
    request_id: Optional[str] = None
    timestamp: float = 0.0

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, data: str) -> 'ClipMessage':
        obj = json.loads(data)
        return cls(**obj)

class ClipProtocol:
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.session_state = {}
        self.handlers: Dict[MessageType, Callable] = {}
        self.is_connected = False
        
    def register_handler(self, msg_type: MessageType, handler: Callable):
        self.handlers[msg_type] = handler
        
    async def send_message(self, msg: ClipMessage):
        """Send message to STDOUT for external agent to read"""
        line = msg.to_json() + "\n"
        sys.stdout.write(line)
        sys.stdout.flush()
        
    async def receive_message(self) -> Optional[ClipMessage]:
        """Read message from STDIN sent by external agent"""
        try:
            line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
            if not line:
                return None
            return ClipMessage.from_json(line.strip())
        except Exception as e:
            await self.send_error(f"Parse error: {str(e)}")
            return None
            
    async def handle_handshake(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Initial handshake to establish connection and capabilities"""
        capabilities = {
            "tools": ["read_file", "write_file", "search", "web_search"],
            "context_limit": 128000,
            "supported_formats": ["json", "markdown"]
        }
        self.is_connected = True
        return {"status": "connected", "capabilities": capabilities}
        
    async def handle_context_push(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Receive context (files, thoughts) from external agent"""
        context_type = payload.get("type")
        content = payload.get("content")
        
        if context_type == "file":
            # Store in shared workspace
            pass
        elif context_type == "thought":
            # Log to memory
            pass
            
        return {"status": "received", "type": context_type}
        
    async def handle_tool_invoke(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute tool requested by external agent"""
        tool_name = payload.get("tool")
        args = payload.get("args", {})
        request_id = payload.get("request_id")
        
        # Delegate to main tool registry
        result = {"output": f"Tool {tool_name} executed", "args": args}
        return result
        
    async def send_error(self, message: str, request_id: Optional[str] = None):
        msg = ClipMessage(
            type=MessageType.ERROR.value,
            payload={"message": message},
            request_id=request_id
        )
        await self.send_message(msg)
        
    async def run_listener(self):
        """Main loop to process incoming messages"""
        print(f"[CLIP] Starting listener for agent {self.agent_id}", file=sys.stderr)
        
        while True:
            msg = await self.receive_message()
            if msg is None:
                break
                
            handler = self.handlers.get(MessageType(msg.type))
            if handler:
                try:
                    result = await handler(msg.payload)
                    response = ClipMessage(
                        type=MessageType.TOOL_RESULT.value,
                        payload=result,
                        request_id=msg.request_id
                    )
                    await self.send_message(response)
                except Exception as e:
                    await self.send_error(str(e), msg.request_id)
            else:
                await self.send_error(f"Unknown message type: {msg.type}")

# Example usage for external integration
if __name__ == "__main__":
    protocol = ClipProtocol("external-agent-01")
    protocol.register_handler(MessageType.HANDSHAKE, protocol.handle_handshake)
    protocol.register_handler(MessageType.CONTEXT_PUSH, protocol.handle_context_push)
    protocol.register_handler(MessageType.TOOL_INVOKE, protocol.handle_tool_invoke)
    
    # Run the listener loop
    asyncio.run(protocol.run_listener())
