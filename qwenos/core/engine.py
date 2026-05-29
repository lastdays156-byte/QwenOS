"""
QwenOS Core Engine - Main Application Orchestrator
Coordinates all subsystems: memory, tools, models, and agents
"""
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

# Import subsystems
from config.config_manager import ConfigManager, get_config_manager
from memory.lmdb.tiered_memory import LMDBTieredMemory, get_tiered_memory
from tools.registry.tool_registry import ToolRegistry, create_base_tool_registry


class QwenOSEngine:
    """
    Main QwenOS application engine
    Orchestrates all subsystems and manages agent lifecycle
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize QwenOS engine with configuration"""
        self.config_manager = get_config_manager()
        self.config = self.config_manager.load(config_path)
        
        # Validate configuration
        issues = self.config_manager.validate()
        if issues:
            print("Configuration warnings:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Initialize subsystems
        self.memory = None
        self.tool_registry = None
        self.agents = {}
        self.active_tasks = {}
        
        # State
        self.initialized = False
        self.start_time = None
    
    def initialize(self):
        """Initialize all subsystems"""
        if self.initialized:
            return
        
        print("Initializing QwenOS...")
        
        # Initialize memory system
        memory_path = Path(self.config.memory.document_root or "qwenos_memory") / "lmdb"
        self.memory = LMDBTieredMemory(
            db_path=str(memory_path),
            map_size=self.config.memory.lmdb_map_size
        )
        print(f"  ✓ Memory system initialized at {memory_path}")
        
        # Initialize tool registry
        workspace_root = self.config_manager.get_workspace_root()
        self.tool_registry = create_base_tool_registry(str(workspace_root))
        print(f"  ✓ Tool registry initialized with {len(self.tool_registry.tools)} base tools")
        
        # Save initial state to memory
        self.memory.add_entry(
            layer='base',
            content={'event': 'system_start', 'version': '0.1.0'},
            metadata={'timestamp': datetime.now().isoformat()}
        )
        
        self.initialized = True
        self.start_time = datetime.now()
        print("✓ QwenOS initialized successfully\n")
    
    def create_agent(self, agent_id: str, allowed_tools: Optional[List[str]] = None,
                     project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a new agent instance
        
        Args:
            agent_id: Unique identifier for the agent
            allowed_tools: List of tool names this agent can use
            project_id: Optional project association
        
        Returns:
            Agent configuration dictionary
        """
        if not self.initialized:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        
        # Get available tools
        available_tools = self.tool_registry.list_tools(enabled_only=True)
        available_tool_names = [t.name for t in available_tools]
        
        # Filter allowed tools
        if allowed_tools:
            valid_tools = [t for t in allowed_tools if t in available_tool_names]
            invalid_tools = set(allowed_tools) - set(valid_tools)
            if invalid_tools:
                print(f"Warning: Invalid tools requested: {invalid_tools}")
        else:
            valid_tools = available_tool_names
        
        # Create agent configuration
        agent_config = {
            'id': agent_id,
            'project_id': project_id,
            'allowed_tools': valid_tools,
            'created_at': datetime.now().isoformat(),
            'state': 'idle',
            'current_task': None,
            'message_history': []
        }
        
        self.agents[agent_id] = agent_config
        
        # Log agent creation
        self.memory.add_entry(
            layer='base',
            content={
                'event': 'agent_created',
                'agent_id': agent_id,
                'project_id': project_id,
                'tools': valid_tools
            },
            metadata={'timestamp': datetime.now().isoformat()}
        )
        
        return agent_config
    
    async def execute_task(self, agent_id: str, task: str, 
                          context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Execute a task for an agent
        
        Args:
            agent_id: ID of agent executing task
            task: Task description/instruction
            context: Optional context dictionary
        
        Returns:
            Task result dictionary
        """
        if agent_id not in self.agents:
            return {'success': False, 'error': f'Agent {agent_id} not found'}
        
        agent = self.agents[agent_id]
        task_id = f"{agent_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Update agent state
        agent['state'] = 'busy'
        agent['current_task'] = task_id
        
        # Store task in memory
        self.memory.add_entry(
            layer='base',
            content={
                'event': 'task_started',
                'task_id': task_id,
                'agent_id': agent_id,
                'task': task,
                'context': context
            },
            metadata={'timestamp': datetime.now().isoformat()}
        )
        
        try:
            # Simulate task execution (real implementation would invoke LLM)
            await asyncio.sleep(0.1)  # Placeholder
            
            result = {
                'success': True,
                'task_id': task_id,
                'agent_id': agent_id,
                'output': 'Task completed (placeholder - LLM integration pending)',
                'tokens_used': 0,
                'execution_time_ms': 100
            }
            
            # Log completion
            self.memory.add_entry(
                layer='base',
                content={
                    'event': 'task_completed',
                    'task_id': task_id,
                    'result': result
                },
                metadata={'timestamp': datetime.now().isoformat()}
            )
            
        except Exception as e:
            result = {
                'success': False,
                'task_id': task_id,
                'error': str(e)
            }
            
            # Log error
            self.memory.add_entry(
                layer='base',
                content={
                    'event': 'task_failed',
                    'task_id': task_id,
                    'error': str(e)
                },
                metadata={'timestamp': datetime.now().isoformat()}
            )
        
        finally:
            # Reset agent state
            agent['state'] = 'idle'
            agent['current_task'] = None
        
        return result
    
    def get_context_window_status(self) -> Dict[str, Any]:
        """Get current context window usage statistics"""
        # This would integrate with the actual LLM to get real token counts
        # For now, return placeholder based on recent memory entries
        recent_entries = self.memory.get_entries_by_layer('base', limit=100)
        
        return {
            'total_context': self.config.model.context_size,
            'used_tokens': len(recent_entries) * 50,  # Rough estimate
            'available_tokens': self.config.model.context_size - (len(recent_entries) * 50),
            'utilization_percent': (len(recent_entries) * 50 / self.config.model.context_size) * 100,
            'recent_entries_count': len(recent_entries),
            'compaction_threshold': self.config.memory.compaction_threshold_tokens
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive system statistics"""
        if not self.initialized:
            return {'error': 'System not initialized'}
        
        memory_stats = self.memory.get_stats()
        context_status = self.get_context_window_status()
        
        return {
            'uptime_seconds': (datetime.now() - self.start_time).total_seconds() if self.start_time else 0,
            'agents_count': len(self.agents),
            'active_tasks': sum(1 for a in self.agents.values() if a['state'] == 'busy'),
            'tools_available': len(self.tool_registry.tools),
            'memory': memory_stats,
            'context': context_status,
            'config': {
                'workspace': str(self.config_manager.get_workspace_root()),
                'model_engine': self.config.model.engine_type,
                'sandbox_mode': self.config.security.sandbox_mode
            }
        }
    
    def shutdown(self):
        """Gracefully shutdown all subsystems"""
        print("\nShutting down QwenOS...")
        
        # Log shutdown
        if self.memory and self.initialized:
            self.memory.add_entry(
                layer='base',
                content={'event': 'system_shutdown'},
                metadata={'timestamp': datetime.now().isoformat()}
            )
        
        # Close memory
        if self.memory:
            self.memory.close()
            print("  ✓ Memory system closed")
        
        # Save tool registry
        if self.tool_registry:
            self.tool_registry.save_registry()
            print("  ✓ Tool registry saved")
        
        self.initialized = False
        print("✓ QwenOS shutdown complete\n")
    
    def __enter__(self):
        self.initialize()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.shutdown()


# Convenience function for quick testing
def create_qwenos(config_path: Optional[str] = None) -> QwenOSEngine:
    """Create and initialize a QwenOS instance"""
    engine = QwenOSEngine(config_path)
    engine.initialize()
    return engine


if __name__ == "__main__":
    # Test the engine
    import asyncio
    
    with create_qwenos() as os:
        print("System Stats:")
        stats = os.get_stats()
        print(f"  Uptime: {stats['uptime_seconds']:.2f}s")
        print(f"  Agents: {stats['agents_count']}")
        print(f"  Tools: {stats['tools_available']}")
        print(f"  Context: {stats['context']['used_tokens']}/{stats['context']['total_context']} tokens")
        
        # Create an agent
        agent = os.create_agent(
            agent_id="test_agent_1",
            allowed_tools=["read", "write", "search"],
            project_id="test_project"
        )
        print(f"\nCreated agent: {agent['id']}")
        print(f"  Allowed tools: {agent['allowed_tools']}")
        
        # Execute a task
        async def run_task():
            result = await os.execute_task(
                agent_id="test_agent_1",
                task="Read the test file and summarize it",
                context={"file": "test.txt"}
            )
            print(f"\nTask result: {result['output']}")
        
        asyncio.run(run_task())
        
        # Show context status
        context = os.get_context_window_status()
        print(f"\nContext Window:")
        print(f"  Total: {context['total_context']}")
        print(f"  Used: {context['used_tokens']}")
        print(f"  Available: {context['available_tokens']}")
        print(f"  Utilization: {context['utilization_percent']:.1f}%")
