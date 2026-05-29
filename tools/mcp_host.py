"""
QwenOS MCP Host & Dynamic Loader
Securely manages external MCP servers as subprocesses.
"""
import subprocess
import asyncio
import json
import os
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class MCPServer:
    name: str
    command: List[str]
    working_dir: str
    tools: List[Dict[str, Any]]
    process: Optional[subprocess.Popen] = None
    is_active: bool = False

class MCPHost:
    def __init__(self, workspace_dir: str):
        self.workspace_dir = workspace_dir
        self.servers: Dict[str, MCPServer] = {}
        self.tool_registry_callback = None
        
    def set_tool_registry_callback(self, callback):
        """Callback to register discovered tools in main registry"""
        self.tool_registry_callback = callback
        
    async def install_server(self, name: str, github_url: str) -> bool:
        """Download and setup MCP server from GitHub"""
        # Clone repo to mcp_servers directory
        server_dir = os.path.join(self.workspace_dir, "mcp_servers", name)
        os.makedirs(server_dir, exist_ok=True)
        
        try:
            # Git clone command
            cmd = ["git", "clone", github_url, server_dir]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            
            if result.returncode != 0:
                logger.error(f"Failed to clone {github_url}: {result.stderr}")
                return False
                
            # Install dependencies if requirements.txt exists
            req_file = os.path.join(server_dir, "requirements.txt")
            if os.path.exists(req_file):
                pip_cmd = ["pip", "install", "-r", req_file]
                subprocess.run(pip_cmd, cwd=server_dir, check=True)
                
            logger.info(f"Successfully installed MCP server: {name}")
            return True
        except Exception as e:
            logger.error(f"Error installing MCP server: {e}")
            return False
            
    async def start_server(self, name: str, config: Dict[str, Any]) -> bool:
        """Start an MCP server as a subprocess"""
        if name in self.servers and self.servers[name].is_active:
            logger.warning(f"Server {name} is already running")
            return True
            
        command = config.get("command", [])
        working_dir = config.get("working_dir", self.workspace_dir)
        
        try:
            process = subprocess.Popen(
                command,
                cwd=working_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            server = MCPServer(
                name=name,
                command=command,
                working_dir=working_dir,
                tools=[],
                process=process,
                is_active=True
            )
            self.servers[name] = server
            
            # Discover tools via handshake
            await self._discover_tools(server)
            
            logger.info(f"Started MCP server: {name}")
            return True
        except Exception as e:
            logger.error(f"Failed to start MCP server {name}: {e}")
            return False
            
    async def _discover_tools(self, server: MCPServer):
        """Request tool list from MCP server"""
        if not server.process or not self.tool_registry_callback:
            return
            
        # Send tools/list request (MCP protocol)
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {}
        }
        
        try:
            server.process.stdin.write(json.dumps(request) + "\n")
            server.process.stdin.flush()
            
            # Read response
            response_line = server.process.stdout.readline()
            if response_line:
                response = json.loads(response_line)
                tools = response.get("result", {}).get("tools", [])
                server.tools = tools
                
                # Register in main tool registry
                for tool in tools:
                    tool["source"] = f"mcp:{server.name}"
                    self.tool_registry_callback(tool)
                    
                logger.info(f"Discovered {len(tools)} tools from {server.name}")
        except Exception as e:
            logger.error(f"Error discovering tools from {server.name}: {e}")
            
    async def stop_server(self, name: str) -> bool:
        """Stop and cleanup an MCP server"""
        if name not in self.servers:
            return False
            
        server = self.servers[name]
        if server.process:
            try:
                server.process.terminate()
                server.process.wait(timeout=5)
                server.is_active = False
                logger.info(f"Stopped MCP server: {name}")
                return True
            except Exception as e:
                logger.error(f"Error stopping {name}: {e}")
                server.process.kill()
                return False
        return False
        
    async def invoke_tool(self, server_name: str, tool_name: str, args: Dict[str, Any]) -> Any:
        """Invoke a tool on a specific MCP server"""
        if server_name not in self.servers:
            raise ValueError(f"Server {server_name} not found")
            
        server = self.servers[server_name]
        if not server.is_active or not server.process:
            raise ValueError(f"Server {server_name} is not active")
            
        request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": args
            }
        }
        
        try:
            server.process.stdin.write(json.dumps(request) + "\n")
            server.process.stdin.flush()
            
            response_line = server.process.stdout.readline()
            if response_line:
                response = json.loads(response_line)
                if "error" in response:
                    raise Exception(response["error"].get("message", "Unknown error"))
                return response.get("result", {})
        except Exception as e:
            logger.error(f"Error invoking tool {tool_name} on {server_name}: {e}")
            raise
            
    def get_active_servers(self) -> List[str]:
        return [name for name, server in self.servers.items() if server.is_active]

# Example usage
if __name__ == "__main__":
    host = MCPHost("/workspace")
    
    # Example config for a hypothetical GitHub MCP
    config = {
        "command": ["python", "server.py"],
        "working_dir": "/workspace/mcp_servers/github-tools"
    }
    
    asyncio.run(host.start_server("github-tools", config))
