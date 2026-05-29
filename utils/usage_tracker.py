"""
QwenOS Usage Tracking & Analytics Module
Tracks task duration, call volume, token usage, costs, and performance metrics.
Provides global, project, and conversation-level statistics.
"""

import time
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)

@dataclass
class MetricPoint:
    timestamp: str
    value: float
    labels: Dict[str, str] = field(default_factory=dict)

class UsageTracker:
    def __init__(self, lmdb_env):
        self.lmdb_env = lmdb_env
        self.metrics: Dict[str, List[MetricPoint]] = defaultdict(list)
        self.current_task_start: Optional[float] = None
        self.task_count = 0
        self.total_tokens = 0
        self.total_calls = 0
        self.failed_calls = 0
        self.total_cost_estimate = 0.0
        
    def start_task(self, task_id: str, task_type: str):
        """Mark the start of a task."""
        self.current_task_start = time.time()
        logger.debug(f"Task {task_id} started")
        
    def end_task(self, task_id: str, success: bool = True):
        """Mark the end of a task and record duration."""
        if self.current_task_start:
            duration = time.time() - self.current_task_start
            self._record_metric("task_duration", duration, {"task_id": task_id, "success": str(success)})
            self.task_count += 1
            self.current_task_start = None
            logger.info(f"Task {task_id} completed in {duration:.2f}s")
    
    def record_call(self, tokens_in: int, tokens_out: int, model: str, cost_per_token: float):
        """Record an LLM API call."""
        total_tokens = tokens_in + tokens_out
        self.total_calls += 1
        self.total_tokens += total_tokens
        
        cost = total_tokens * cost_per_token
        self.total_cost_estimate += cost
        
        self._record_metric("llm_calls", 1, {"model": model})
        self._record_metric("tokens_in", tokens_in, {"model": model})
        self._record_metric("tokens_out", tokens_out, {"model": model})
        self._record_metric("cost", cost, {"model": model})
        
        logger.debug(f"Call recorded: {total_tokens} tokens, ${cost:.6f}")
    
    def record_failure(self, error_type: str, endpoint: str):
        """Record a failed call."""
        self.failed_calls += 1
        self._record_metric("failures", 1, {"error_type": error_type, "endpoint": endpoint})
        logger.warning(f"Failure recorded: {error_type} at {endpoint}")
    
    def _record_metric(self, name: str, value: float, labels: Dict[str, str]):
        """Internal method to record a metric point."""
        point = MetricPoint(
            timestamp=datetime.now().isoformat(),
            value=value,
            labels=labels
        )
        self.metrics[name].append(point)
        
        # TODO: Persist to LMDB with time-series bucketing
    
    def get_stats(self, scope: str = "global", project_id: Optional[str] = None, 
                  conversation_id: Optional[str] = None) -> Dict:
        """
        Get aggregated statistics.
        Scope: 'global', 'project', or 'conversation'
        """
        # Filter metrics based on scope (implementation requires LMDB queries)
        # For now, return global stats
        
        avg_duration = 0
        if self.task_count > 0:
            durations = [p.value for p in self.metrics.get("task_duration", [])]
            avg_duration = sum(durations) / len(durations) if durations else 0
        
        avg_tokens_per_call = self.total_tokens / self.total_calls if self.total_calls > 0 else 0
        failure_rate = (self.failed_calls / self.total_calls * 100) if self.total_calls > 0 else 0
        
        return {
            "scope": scope,
            "total_tasks": self.task_count,
            "total_calls": self.total_calls,
            "total_tokens": self.total_tokens,
            "avg_tokens_per_call": avg_tokens_per_call,
            "total_failures": self.failed_calls,
            "failure_rate_percent": failure_rate,
            "avg_task_duration_s": avg_duration,
            "estimated_cost_usd": round(self.total_cost_estimate, 4),
            "metrics_available": list(self.metrics.keys())
        }
    
    def get_throughput(self, window_seconds: int = 60) -> Dict:
        """Calculate throughput metrics (RPS, RPM, etc.) over a time window."""
        now = datetime.now()
        cutoff = now - timedelta(seconds=window_seconds)
        
        calls_in_window = sum(
            1 for p in self.metrics.get("llm_calls", [])
            if datetime.fromisoformat(p.timestamp) > cutoff
        )
        
        rps = calls_in_window / window_seconds if window_seconds > 0 else 0
        rpm = rps * 60
        rph = rpm * 60
        rpd = rph * 24
        
        return {
            "window_seconds": window_seconds,
            "calls_in_window": calls_in_window,
            "rps": round(rps, 2),
            "rpm": round(rpm, 2),
            "rph": round(rph, 2),
            "rpd": round(rpd, 2)
        }

# Example Usage
if __name__ == "__main__":
    tracker = UsageTracker(lmdb_env=None)
    
    # Simulate some activity
    tracker.start_task("task-1", "code_generation")
    time.sleep(0.5)
    tracker.record_call(tokens_in=1000, tokens_out=500, model="qwen-72b", cost_per_token=0.00001)
    tracker.end_task("task-1", success=True)
    
    tracker.start_task("task-2", "analysis")
    time.sleep(0.3)
    tracker.record_call(tokens_in=800, tokens_out=200, model="qwen-72b", cost_per_token=0.00001)
    tracker.end_task("task-2", success=True)
    
    tracker.record_failure("rate_limit", "api.github.com")
    
    # Get stats
    stats = tracker.get_stats()
    print("\n=== Usage Statistics ===")
    for key, value in stats.items():
        print(f"{key}: {value}")
    
    throughput = tracker.get_throughput(window_seconds=60)
    print("\n=== Throughput (last 60s) ===")
    for key, value in throughput.items():
        print(f"{key}: {value}")
