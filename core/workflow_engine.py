"""
QwenOS Workflow Engine
Executes complex multi-step autonomous tasks as Directed Acyclic Graphs (DAGs).
"""
import asyncio
import json
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING_APPROVAL = "waiting_approval"
    SKIPPED = "skipped"

@dataclass
class WorkflowStep:
    id: str
    name: str
    tool: str
    args: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    retries: int = 0
    max_retries: int = 3

@dataclass
class Workflow:
    id: str
    name: str
    steps: Dict[str, WorkflowStep] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    status: TaskStatus = TaskStatus.PENDING

class WorkflowEngine:
    def __init__(self, tool_executor: Callable):
        self.tool_executor = tool_executor
        self.workflows: Dict[str, Workflow] = {}
        self.approval_callback: Optional[Callable] = None
        
    def set_approval_callback(self, callback: Callable):
        """Callback for human-in-the-loop approval gates"""
        self.approval_callback = callback
        
    def create_workflow(self, name: str, steps: List[Dict[str, Any]]) -> str:
        """Create a new workflow from step definitions"""
        workflow_id = f"wf_{int(time.time())}"
        workflow = Workflow(id=workflow_id, name=name)
        
        for step_def in steps:
            step = WorkflowStep(
                id=step_def["id"],
                name=step_def.get("name", step_def["id"]),
                tool=step_def["tool"],
                args=step_def.get("args", {}),
                dependencies=step_def.get("dependencies", []),
                max_retries=step_def.get("max_retries", 3)
            )
            workflow.steps[step.id] = step
            
        self.workflows[workflow_id] = workflow
        logger.info(f"Created workflow {workflow_id}: {name}")
        return workflow_id
        
    async def execute_workflow(self, workflow_id: str) -> bool:
        """Execute a workflow respecting dependencies"""
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
            
        workflow = self.workflows[workflow_id]
        workflow.status = TaskStatus.RUNNING
        workflow.started_at = time.time()
        
        while True:
            # Get all pending steps whose dependencies are met
            ready_steps = []
            for step in workflow.steps.values():
                if step.status != TaskStatus.PENDING:
                    continue
                    
                deps_met = all(
                    workflow.steps[dep].status == TaskStatus.COMPLETED
                    for dep in step.dependencies
                )
                
                if deps_met:
                    ready_steps.append(step)
                    
            if not ready_steps:
                # Check if all steps are done
                all_done = all(
                    s.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.SKIPPED]
                    for s in workflow.steps.values()
                )
                if all_done:
                    break
                else:
                    # Deadlock or waiting for approval
                    await asyncio.sleep(1)
                    continue
                    
            # Execute ready steps in parallel
            tasks = [self._execute_step(workflow, step) for step in ready_steps]
            await asyncio.gather(*tasks, return_exceptions=True)
            
        # Update final status
        failed_steps = [s for s in workflow.steps.values() if s.status == TaskStatus.FAILED]
        workflow.status = TaskStatus.FAILED if failed_steps else TaskStatus.COMPLETED
        workflow.completed_at = time.time()
        
        logger.info(f"Workflow {workflow_id} completed with status: {workflow.status.value}")
        return workflow.status == TaskStatus.COMPLETED
        
    async def _execute_step(self, workflow: Workflow, step: WorkflowStep) -> bool:
        """Execute a single workflow step with retry logic"""
        step.status = TaskStatus.RUNNING
        logger.info(f"Executing step {step.id}: {step.name}")
        
        for attempt in range(step.max_retries):
            step.retries = attempt
            
            try:
                # Check for approval gate
                if step.args.get("requires_approval", False):
                    step.status = TaskStatus.WAITING_APPROVAL
                    if self.approval_callback:
                        approved = await self.approval_callback(step)
                        if not approved:
                            step.status = TaskStatus.SKIPPED
                            step.error = "Approval denied"
                            return False
                    step.status = TaskStatus.RUNNING
                    
                # Execute tool
                result = await self.tool_executor(step.tool, step.args)
                step.result = result
                step.status = TaskStatus.COMPLETED
                logger.info(f"Step {step.id} completed successfully")
                return True
                
            except Exception as e:
                error_msg = str(e)
                logger.warning(f"Step {step.id} attempt {attempt+1} failed: {error_msg}")
                
                if attempt == step.max_retries - 1:
                    step.status = TaskStatus.FAILED
                    step.error = error_msg
                    logger.error(f"Step {step.id} failed permanently: {error_msg}")
                    return False
                    
                # Exponential backoff
                await asyncio.sleep(2 ** attempt)
                
        return False
        
    def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get current workflow status and step details"""
        if workflow_id not in self.workflows:
            return {"error": "Workflow not found"}
            
        workflow = self.workflows[workflow_id]
        return {
            "id": workflow.id,
            "name": workflow.name,
            "status": workflow.status.value,
            "created_at": workflow.created_at,
            "started_at": workflow.started_at,
            "completed_at": workflow.completed_at,
            "steps": {
                step_id: {
                    "name": step.name,
                    "status": step.status.value,
                    "result": step.result,
                    "error": step.error,
                    "retries": step.retries
                }
                for step_id, step in workflow.steps.items()
            }
        }
        
    async def pause_workflow(self, workflow_id: str):
        """Pause a running workflow (for human intervention)"""
        if workflow_id in self.workflows:
            workflow = self.workflows[workflow_id]
            if workflow.status == TaskStatus.RUNNING:
                workflow.status = TaskStatus.PENDING
                logger.info(f"Workflow {workflow_id} paused")
                
    async def resume_workflow(self, workflow_id: str) -> bool:
        """Resume a paused workflow"""
        if workflow_id in self.workflows:
            workflow = self.workflows[workflow_id]
            if workflow.status == TaskStatus.PENDING:
                return await self.execute_workflow(workflow_id)
        return False

# Example usage
if __name__ == "__main__":
    async def mock_executor(tool: str, args: Dict) -> Any:
        print(f"Executing {tool} with {args}")
        await asyncio.sleep(1)
        return {"success": True}
        
    engine = WorkflowEngine(mock_executor)
    
    # Define a simple workflow
    steps = [
        {"id": "step1", "tool": "web_search", "args": {"query": "AI news"}},
        {"id": "step2", "tool": "write_file", "args": {"path": "summary.md"}, "dependencies": ["step1"]},
        {"id": "step3", "tool": "commit_changes", "args": {}, "dependencies": ["step2"], "requires_approval": True}
    ]
    
    wf_id = engine.create_workflow("Daily Summary", steps)
    asyncio.run(engine.execute_workflow(wf_id))
