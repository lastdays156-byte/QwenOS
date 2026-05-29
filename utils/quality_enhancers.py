"""
QwenOS Quality Enhancement Scripts
Includes: RepoMapper, Semantic Compressor, Humanizer, Thought Encoder
"""

import logging
import re
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

class RepoMapper:
    """
    Generates structural representations of codebases.
    Extracts file trees, function signatures, and class definitions.
    """
    
    def __init__(self, root_path: str):
        self.root_path = root_path
    
    def generate_map(self, max_depth: int = 3) -> str:
        """
        Generate a skeleton map of the repository.
        """
        import os
        
        lines = []
        for root, dirs, files in os.walk(self.root_path):
            # Calculate depth
            depth = root.replace(self.root_path, '').count(os.sep)
            if depth > max_depth:
                continue
            
            indent = "  " * depth
            dir_name = os.path.basename(root) or self.root_path
            lines.append(f"{indent}📁 {dir_name}/")
            
            for file in sorted(files):
                if file.endswith(('.pyc', '.git', '.env')):
                    continue
                lines.append(f"{indent}  📄 {file}")
        
        return "\n".join(lines)
    
    def extract_signatures(self, file_path: str) -> List[str]:
        """
        Extract function and class signatures from a Python file.
        Uses simple regex (production should use tree-sitter).
        """
        signatures = []
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            # Find classes
            class_pattern = r'^class\s+(\w+)'
            for match in re.finditer(class_pattern, content, re.MULTILINE):
                signatures.append(f"class {match.group(1)}")
            
            # Find functions
            func_pattern = r'^def\s+(\w+)\s*\(([^)]*)\)'
            for match in re.finditer(func_pattern, content, re.MULTILINE):
                args = match.group(2)[:50]  # Truncate long arg lists
                signatures.append(f"def {match.group(1)}({args}...)")
                
        except Exception as e:
            logger.error(f"Failed to extract signatures from {file_path}: {e}")
        
        return signatures

class SemanticCompressor:
    """
    Compresses verbose text into dense summaries.
    Placeholder for LLMLingua integration.
    """
    
    def compress(self, text: str, ratio: float = 0.3) -> str:
        """
        Compress text to approximately `ratio` of original length.
        Production: Use LLMLingua-2 or small Qwen model.
        """
        # Simple heuristic: remove excessive whitespace and redundant phrases
        compressed = re.sub(r'\s+', ' ', text)
        compressed = re.sub(r'(it is important to note that|in conclusion|basically)', '', compressed, flags=re.IGNORECASE)
        
        target_length = int(len(text) * ratio)
        if len(compressed) > target_length:
            compressed = compressed[:target_length] + "..."
        
        logger.info(f"Compressed {len(text)} chars to {len(compressed)} chars")
        return compressed

class Humanizer:
    """
    Post-processes AI output to sound more natural.
    Removes robotic phrases and excessive formality.
    """
    
    ROBOTIC_PHRASES = [
        "Certainly!",
        "Here is the code you requested:",
        "I hope this helps!",
        "Let me know if you need further assistance.",
        "As an AI language model,",
        "In conclusion,",
        "To summarize,"
    ]
    
    def humanize(self, text: str) -> str:
        """
        Remove robotic phrases and adjust tone.
        """
        result = text
        for phrase in self.ROBOTIC_PHRASES:
            result = result.replace(phrase, "")
        
        # Remove excessive newlines at start
        result = result.lstrip('\n')
        
        logger.debug("Humanization applied")
        return result.strip()

class ThoughtEncoder:
    """
    Structures model reasoning into explicit steps.
    Enforces Plan -> Act -> Observe -> Reflect pattern.
    """
    
    def format_prompt(self, task: str) -> str:
        """
        Wrap user task with thought process instructions.
        """
        return f"""You are about to solve the following task:

<task>
{task}
</task>

Before providing your final answer, you MUST think step by step inside <thought> tags:

<thought>
1. Understand the problem: What is being asked?
2. Break it down: What are the key components?
3. Plan: What steps will I take?
4. Execute mentally: What might go wrong?
5. Verify: Does my plan address all requirements?
</thought>

After your thought process, provide your solution.
"""
    
    def parse_thought(self, response: str) -> Dict[str, str]:
        """
        Extract thought process and final answer from response.
        """
        thought_match = re.search(r'<thought>(.*?)</thought>', response, re.DOTALL)
        thought = thought_match.group(1).strip() if thought_match else ""
        
        # Remove thought tags from final answer
        answer = re.sub(r'<thought>.*?</thought>', '', response, flags=re.DOTALL)
        answer = answer.strip()
        
        return {
            "thought_process": thought,
            "final_answer": answer
        }

# Example Usage
if __name__ == "__main__":
    # RepoMapper
    mapper = RepoMapper("/workspace")
    print("=== Repository Map ===")
    print(mapper.generate_map(max_depth=2))
    
    # Humanizer
    humanizer = Humanizer()
    robotic_text = "Certainly! Here is the code you requested:\n\ndef hello():\n    pass\n\nI hope this helps!"
    print("\n=== Humanized Output ===")
    print(humanizer.humanize(robotic_text))
    
    # ThoughtEncoder
    encoder = ThoughtEncoder()
    prompt = encoder.format_prompt("Calculate the sum of 1 to 100")
    print("\n=== Formatted Prompt (first 200 chars) ===")
    print(prompt[:200])
    
    mock_response = """<thought>
1. Problem: Sum 1 to 100
2. Formula: n*(n+1)/2
3. Calculate: 100*101/2 = 5050
</thought>

The sum is 5050."""
    
    parsed = encoder.parse_thought(mock_response)
    print("\n=== Parsed Thought ===")
    print(parsed["thought_process"])
    print("\n=== Final Answer ===")
    print(parsed["final_answer"])
