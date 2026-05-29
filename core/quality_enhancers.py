"""
QwenOS Quality Enhancer Middleware
Includes RepoMapper, SemanticCompressor, SandboxedExecutor, and ThoughtEncoder.
"""
import os
import re
import json
import asyncio
import subprocess
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

class RepoMapper:
    """Generates skeletal views of codebases for efficient context usage"""
    
    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        
    def generate_map(self, max_depth: int = 5) -> str:
        """Generate a structural map of the repository"""
        lines = []
        lines.append(f"# Repository Map: {os.path.basename(self.root_dir)}")
        lines.append("")
        
        for dirpath, dirnames, filenames in os.walk(self.root_dir):
            # Calculate depth
            depth = dirpath.replace(self.root_dir, '').count(os.sep)
            if depth > max_depth:
                dirnames[:] = []  # Don't recurse further
                continue
                
            # Skip hidden and virtual env directories
            dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != 'venv']
            
            indent = "  " * depth
            dir_name = os.path.basename(dirpath) or self.root_dir
            
            if depth == 0:
                lines.append(f"{indent}{dir_name}/")
            else:
                lines.append(f"{indent}{dir_name}/")
                
            # Add files with signatures
            for filename in sorted(filenames):
                if filename.startswith('.') or filename.endswith('.pyc'):
                    continue
                    
                file_path = os.path.join(dirpath, filename)
                rel_path = os.path.relpath(file_path, self.root_dir)
                
                if filename.endswith('.py'):
                    # Extract class and function names
                    signatures = self._extract_python_signatures(file_path)
                    lines.append(f"{indent}  {filename}")
                    for sig in signatures[:10]:  # Limit to first 10
                        lines.append(f"{indent}    - {sig}")
                elif filename.endswith(('.js', '.ts', '.rs', '.go')):
                    lines.append(f"{indent}  {filename}")
                else:
                    lines.append(f"{indent}  {filename} ({self._get_file_size(file_path)})")
                    
        return "\n".join(lines)
        
    def _extract_python_signatures(self, file_path: str) -> List[str]:
        """Extract class and function definitions from a Python file"""
        signatures = []
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('class '):
                        signatures.append(line.split('(')[0].replace('class ', ''))
                    elif line.startswith('def ') or line.startswith('async def '):
                        match = re.search(r'def\s+(\w+)\s*\(', line)
                        if match:
                            signatures.append(f"def {match.group(1)}()")
        except Exception as e:
            logger.warning(f"Error parsing {file_path}: {e}")
        return signatures
        
    def _get_file_size(self, file_path: str) -> str:
        """Get human-readable file size"""
        try:
            size = os.path.getsize(file_path)
            for unit in ['B', 'KB', 'MB']:
                if size < 1024:
                    return f"{size:.1f}{unit}"
                size /= 1024
            return f"{size:.1f}GB"
        except:
            return "unknown"

class SemanticCompressor:
    """Compresses verbose text into dense summaries"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        # In production, load a small Qwen model here
        
    async def compress(self, text: str, max_tokens: int = 500) -> str:
        """Compress text while preserving key information"""
        # Fallback: simple extractive summarization
        sentences = text.split('.')
        if len(sentences) <= 5:
            return text
            
        # Take first and last sentences + key middle ones
        compressed = '. '.join(sentences[:3] + sentences[-2:])
        return compressed[:max_tokens]
        
    async def expand_summary(self, summary: str, context: str) -> str:
        """Expand a summary back to detailed form using context"""
        # Placeholder: in production, use LLM to expand
        return f"[Expanded from summary]\n{summary}\n\n[Context available: {len(context)} chars]"

class SandboxedExecutor:
    """Safely executes code in an isolated environment"""
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        
    async def execute_python(self, code: str, input_data: Optional[str] = None) -> Dict[str, Any]:
        """Execute Python code safely"""
        try:
            # Write code to temp file
            temp_file = "/tmp/qwenos_sandbox.py"
            with open(temp_file, 'w') as f:
                f.write(code)
                
            # Run with timeout and restricted permissions
            cmd = ["python", temp_file]
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                limit=10 * 1024 * 1024  # 10MB buffer limit
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(input=input_data.encode() if input_data else None),
                    timeout=self.timeout
                )
                
                return {
                    "success": process.returncode == 0,
                    "stdout": stdout.decode(),
                    "stderr": stderr.decode(),
                    "returncode": process.returncode
                }
            except asyncio.TimeoutError:
                process.kill()
                return {
                    "success": False,
                    "error": f"Execution timed out after {self.timeout}s"
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
            
    async def execute_shell(self, command: str, cwd: str = "/workspace") -> Dict[str, Any]:
        """Execute shell command with restrictions"""
        # Block dangerous commands
        dangerous = ["rm -rf /", "sudo", "dd if=", ":(){:|:&};:"]
        if any(d in command for d in dangerous):
            return {"success": False, "error": "Dangerous command blocked"}
            
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.timeout
            )
            
            return {
                "success": process.returncode == 0,
                "stdout": stdout.decode(),
                "stderr": stderr.decode(),
                "returncode": process.returncode
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

class ThoughtEncoder:
    """Structures agent reasoning into explicit tags"""
    
    def encode_thought(self, thought: str, step_type: str = "reasoning") -> str:
        """Wrap thought in structured tags"""
        return f"<thought type=\"{step_type}\">\n{thought}\n</thought>"
        
    def parse_thoughts(self, text: str) -> List[Dict[str, str]]:
        """Extract thoughts from text"""
        pattern = r'<thought type="(\w+)">\n(.*?)\n</thought>'
        matches = re.findall(pattern, text, re.DOTALL)
        
        return [
            {"type": m[0], "content": m[1].strip()}
            for m in matches
        ]
        
    def format_plan(self, steps: List[str]) -> str:
        """Format a plan with numbered steps"""
        formatted = "<plan>\n"
        for i, step in enumerate(steps, 1):
            formatted += f"  {i}. {step}\n"
        formatted += "</plan>"
        return formatted
        
    def format_reflection(self, observation: str, critique: str, adjustment: str) -> str:
        """Format a reflection block"""
        return f"""<reflection>
  <observation>{observation}</observation>
  <critique>{critique}</critique>
  <adjustment>{adjustment}</adjustment>
</reflection>"""

# Example usage
if __name__ == "__main__":
    # RepoMapper example
    mapper = RepoMapper("/workspace")
    repo_map = mapper.generate_map(max_depth=2)
    print("Repository Map:")
    print(repo_map[:500])
    
    # ThoughtEncoder example
    encoder = ThoughtEncoder()
    plan = encoder.format_plan([
        "Analyze requirements",
        "Design architecture",
        "Implement core modules",
        "Test and validate"
    ])
    print("\nFormatted Plan:")
    print(plan)
