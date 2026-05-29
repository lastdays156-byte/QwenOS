"""
QwenOS Tool Registry and Base Tools Implementation
Manages tool discovery, registration, and execution
"""
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import hashlib


@dataclass
class ToolDefinition:
    """Definition of a tool available to agents"""
    name: str
    description: str
    command: str  # Command/identifier used to invoke
    parameters: Dict[str, Any]
    returns: str
    category: str  # base, mcp, custom
    source_file: Optional[str] = None
    requires_approval: bool = False
    enabled: bool = True


@dataclass
class ToolExecutionResult:
    """Result of a tool execution"""
    success: bool
    output: Any
    error: Optional[str] = None
    execution_time_ms: float = 0.0
    tokens_used: int = 0


class ToolRegistry:
    """
    Central registry for all tools available to QwenOS agents
    Supports base tools, MCP servers, and custom user tools
    """
    
    def __init__(self, registry_path: Optional[str] = None):
        self.registry_path = Path(registry_path) if registry_path else Path("tools_registry.json")
        self.tools: Dict[str, ToolDefinition] = {}
        self.tool_handlers: Dict[str, Callable] = {}
        self.mcp_servers: List[Dict] = []
        
        # Load existing registry
        if self.registry_path.exists():
            self.load_registry()
    
    def register_tool(self, tool: ToolDefinition, handler: Optional[Callable] = None):
        """Register a tool with optional handler function"""
        self.tools[tool.name] = tool
        if handler:
            self.tool_handlers[tool.name] = handler
    
    def unregister_tool(self, tool_name: str):
        """Remove a tool from the registry"""
        if tool_name in self.tools:
            del self.tools[tool_name]
        if tool_name in self.tool_handlers:
            del self.tool_handlers[tool_name]
    
    def get_tool(self, name: str) -> Optional[ToolDefinition]:
        """Get tool definition by name"""
        return self.tools.get(name)
    
    def list_tools(self, category: Optional[str] = None, enabled_only: bool = True) -> List[ToolDefinition]:
        """List tools, optionally filtered by category"""
        tools = list(self.tools.values())
        if category:
            tools = [t for t in tools if t.category == category]
        if enabled_only:
            tools = [t for t in tools if t.enabled]
        return tools
    
    def generate_markdown_description(self) -> str:
        """Generate Markdown documentation for AI consumption"""
        lines = ["# Available Tools\n"]
        
        # Group by category
        categories = {}
        for tool in self.tools.values():
            if not tool.enabled:
                continue
            if tool.category not in categories:
                categories[tool.category] = []
            categories[tool.category].append(tool)
        
        for category, tools in categories.items():
            lines.append(f"\n## {category.title()} Tools\n")
            for tool in tools:
                lines.append(f"### {tool.name}\n")
                lines.append(f"**Command**: `{tool.command}`\n")
                lines.append(f"**Description**: {tool.description}\n")
                if tool.parameters:
                    lines.append("**Parameters**:\n")
                    for param, spec in tool.parameters.items():
                        lines.append(f"- `{param}`: {spec}")
                lines.append(f"**Returns**: {tool.returns}\n")
                if tool.requires_approval:
                    lines.append("⚠️ **Requires human approval**\n")
                lines.append("---\n")
        
        return "\n".join(lines)
    
    def save_registry(self):
        """Save registry to file"""
        data = {
            'tools': {
                name: {
                    'name': t.name,
                    'description': t.description,
                    'command': t.command,
                    'parameters': t.parameters,
                    'returns': t.returns,
                    'category': t.category,
                    'source_file': t.source_file,
                    'requires_approval': t.requires_approval,
                    'enabled': t.enabled
                }
                for name, t in self.tools.items()
            },
            'mcp_servers': self.mcp_servers,
            'last_updated': datetime.now().isoformat()
        }
        
        with open(self.registry_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def load_registry(self):
        """Load registry from file"""
        with open(self.registry_path, 'r') as f:
            data = json.load(f)
        
        for name, tool_data in data.get('tools', {}).items():
            tool = ToolDefinition(**tool_data)
            self.tools[name] = tool
        
        self.mcp_servers = data.get('mcp_servers', [])
    
    def execute_tool(self, tool_name: str, **kwargs) -> ToolExecutionResult:
        """Execute a tool by name with provided arguments"""
        start_time = datetime.now()
        
        # Check if tool exists
        tool = self.get_tool(tool_name)
        if not tool:
            return ToolExecutionResult(
                success=False,
                output=None,
                error=f"Tool '{tool_name}' not found"
            )
        
        # Check if enabled
        if not tool.enabled:
            return ToolExecutionResult(
                success=False,
                output=None,
                error=f"Tool '{tool_name}' is disabled"
            )
        
        # Check if handler exists
        if tool_name not in self.tool_handlers:
            return ToolExecutionResult(
                success=False,
                output=None,
                error=f"No handler registered for tool '{tool_name}'"
            )
        
        try:
            # Execute handler
            handler = self.tool_handlers[tool_name]
            result = handler(**kwargs)
            
            execution_time = (datetime.now() - start_time).total_seconds() * 1000
            
            return ToolExecutionResult(
                success=True,
                output=result,
                execution_time_ms=execution_time
            )
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds() * 1000
            return ToolExecutionResult(
                success=False,
                output=None,
                error=str(e),
                execution_time_ms=execution_time
            )


# Base Tool Implementations

class BaseTools:
    """Implementation of base QwenOS tools"""
    
    def __init__(self, workspace_root: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_root.mkdir(parents=True, exist_ok=True)
    
    def read_file(self, path: str, mode: str = "full", 
                  start_line: Optional[int] = None, 
                  end_line: Optional[int] = None) -> str:
        """
        Read file content
        
        Args:
            path: File path (relative to workspace or absolute if allowed)
            mode: 'full' or 'target'
            start_line: Start line for target mode (1-indexed)
            end_line: End line for target mode (1-indexed)
        """
        file_path = Path(path)
        
        # Security check - ensure within workspace unless absolute path allowed
        try:
            resolved = file_path.resolve()
            if not str(resolved).startswith(str(self.workspace_root)):
                # Would require approval in real implementation
                pass
        except Exception:
            pass
        
        if not file_path.exists():
            return f"Error: File not found: {path}"
        
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            if mode == "full":
                return f.read()
            elif mode == "target":
                lines = f.readlines()
                if start_line is None:
                    start_line = 1
                if end_line is None:
                    end_line = len(lines)
                
                # Convert to 0-indexed
                start_idx = max(0, start_line - 1)
                end_idx = min(len(lines), end_line)
                
                return ''.join(lines[start_idx:end_idx])
        
        return ""
    
    def write_file(self, path: str, content: str, mode: str = "full") -> str:
        """
        Write content to file
        
        Args:
            path: File path
            content: Content to write
            mode: 'full' (overwrite) or 'target' (partial update)
        """
        file_path = Path(path)
        
        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Successfully wrote {len(content)} characters to {path}"
        except Exception as e:
            return f"Error writing file: {str(e)}"
    
    def edit_file(self, path: str, content: str, mode: str = "full",
                  start_line: Optional[int] = None,
                  end_line: Optional[int] = None,
                  insert_line: Optional[int] = None,
                  insert_position: Optional[int] = None) -> str:
        """
        Edit file content
        
        Args:
            path: File path
            content: New content or insertion
            mode: 'full', 'target', or 'line'
            start_line/end_line: Line range for replacement
            insert_line: Line number for insertion
            insert_position: Character position on line for precise insertion
        """
        file_path = Path(path)
        
        if not file_path.exists():
            return f"Error: File not found: {path}"
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            if mode == "full":
                # Replace entire file
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return "File replaced successfully"
            
            elif mode == "target" and start_line is not None and end_line is not None:
                # Replace line range
                start_idx = max(0, start_line - 1)
                end_idx = min(len(lines), end_line)
                
                new_lines = lines[:start_idx] + [content + '\n'] + lines[end_idx:]
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(new_lines)
                return f"Replaced lines {start_line}-{end_line} successfully"
            
            elif mode == "line" and insert_line is not None:
                # Insert at specific line and position
                line_idx = max(0, insert_line - 1)
                
                if insert_position is not None and 0 <= line_idx < len(lines):
                    # Insert at character position
                    line = lines[line_idx]
                    pos = min(insert_position, len(line))
                    lines[line_idx] = line[:pos] + content + line[pos:]
                else:
                    # Insert as new line
                    lines.insert(line_idx, content + '\n')
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)
                return f"Inserted at line {insert_line}, position {insert_position} successfully"
            
            return "Edit mode not recognized or missing parameters"
        
        except Exception as e:
            return f"Error editing file: {str(e)}"
    
    def search_files(self, pattern: str, path: Optional[str] = None) -> List[str]:
        """Search for files matching pattern"""
        search_path = Path(path) if path else self.workspace_root
        matches = []
        
        try:
            for file_path in search_path.rglob(pattern):
                if file_path.is_file():
                    matches.append(str(file_path.relative_to(self.workspace_root)))
        except Exception as e:
            return [f"Error searching: {str(e)}"]
        
        return matches
    
    def web_search(self, query: str) -> List[Dict[str, str]]:
        """
        Web search placeholder - would integrate with search engine
        Returns list of results with title, url, snippet
        """
        # Placeholder - real implementation would call search API
        return [{
            'title': f"Search result for: {query}",
            'url': 'https://example.com',
            'snippet': 'This is a placeholder. Implement actual web search integration.'
        }]


def create_base_tool_registry(workspace_root: str) -> ToolRegistry:
    """Create and populate registry with base tools"""
    registry = ToolRegistry()
    base_tools = BaseTools(workspace_root)
    
    # Register read tool
    registry.register_tool(
        ToolDefinition(
            name="read",
            description="Read file contents with full or target mode",
            command="/read",
            parameters={
                "path": "string (required) - File path to read",
                "mode": "string (optional) - 'full' or 'target' (default: full)",
                "start_line": "int (optional) - Start line for target mode",
                "end_line": "int (optional) - End line for target mode"
            },
            returns="File content as string",
            category="base",
            requires_approval=False
        ),
        handler=base_tools.read_file
    )
    
    # Register write tool
    registry.register_tool(
        ToolDefinition(
            name="write",
            description="Write content to file (full overwrite)",
            command="/write",
            parameters={
                "path": "string (required) - File path to write",
                "content": "string (required) - Content to write",
                "mode": "string (optional) - 'full' only for base write"
            },
            returns="Success message or error",
            category="base",
            requires_approval=True  # Write operations need approval
        ),
        handler=base_tools.write_file
    )
    
    # Register edit tool
    registry.register_tool(
        ToolDefinition(
            name="edit",
            description="Edit file with precise control (full, target, or line mode)",
            command="/edit",
            parameters={
                "path": "string (required) - File path to edit",
                "content": "string (required) - New content",
                "mode": "string (optional) - 'full', 'target', or 'line'",
                "start_line": "int (optional) - Start line for target mode",
                "end_line": "int (optional) - End line for target mode",
                "insert_line": "int (optional) - Line for insertion",
                "insert_position": "int (optional) - Character position for precise insertion"
            },
            returns="Success message or error",
            category="base",
            requires_approval=True
        ),
        handler=base_tools.edit_file
    )
    
    # Register search tool
    registry.register_tool(
        ToolDefinition(
            name="search",
            description="Search for files by pattern",
            command="/search",
            parameters={
                "pattern": "string (required) - Glob pattern to match",
                "path": "string (optional) - Directory to search (default: workspace)"
            },
            returns="List of matching file paths",
            category="base",
            requires_approval=False
        ),
        handler=base_tools.search_files
    )
    
    # Register websearch tool
    registry.register_tool(
        ToolDefinition(
            name="websearch",
            description="Search the web for information",
            command="/websearch",
            parameters={
                "query": "string (required) - Search query"
            },
            returns="List of search results with title, url, snippet",
            category="base",
            requires_approval=False
        ),
        handler=base_tools.web_search
    )
    
    return registry


if __name__ == "__main__":
    # Test the tool registry
    registry = create_base_tool_registry("/tmp/qwenos_test")
    
    print("Available Tools:")
    print(registry.generate_markdown_description())
    
    # Test read tool
    test_file = "/tmp/qwenos_test/test.txt"
    Path(test_file).parent.mkdir(parents=True, exist_ok=True)
    with open(test_file, 'w') as f:
        f.write("Line 1\nLine 2\nLine 3\nLine 4\nLine 5\n")
    
    result = registry.execute_tool("read", path=test_file, mode="target", start_line=2, end_line=4)
    print(f"\nRead result: {result.output}")
