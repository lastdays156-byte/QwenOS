"""
QwenOS Usage Analytics Aggregator
Tracks costs, tokens, and performance metrics with hierarchical aggregation.
"""
import time
import json
import os
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

@dataclass
class MetricEntry:
    timestamp: float
    event_type: str  # "token_usage", "api_call", "tool_execution", "task_complete"
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    success: bool = True
    cost_usd: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

class UsageAnalytics:
    def __init__(self, workspace_dir: str, lmdb_env=None):
        self.workspace_dir = workspace_dir
        self.lmdb_env = lmdb_env
        self.metrics_file = os.path.join(workspace_dir, ".qwenos", "analytics.jsonl")
        
        os.makedirs(os.path.dirname(self.metrics_file), exist_ok=True)
        
        # In-memory cache for recent metrics
        self.recent_metrics: List[MetricEntry] = []
        self.max_cache_size = 1000
        
        # Pricing table (update with current rates)
        self.pricing = {
            "qwen-72b": {"input": 0.0004, "output": 0.0012},  # per 1K tokens
            "qwen-32b": {"input": 0.0003, "output": 0.0009},
            "qwen-14b": {"input": 0.0002, "output": 0.0006},
            "qwen-7b": {"input": 0.0001, "output": 0.0003},
            "default": {"input": 0.0001, "output": 0.0003}
        }
        
    def log_metric(self, entry: MetricEntry):
        """Log a metric entry to file and cache"""
        # Calculate cost if not provided
        if entry.cost_usd == 0 and entry.model:
            pricing = self.pricing.get(entry.model, self.pricing["default"])
            entry.cost_usd = (
                (entry.tokens_in * pricing["input"] / 1000) +
                (entry.tokens_out * pricing["output"] / 1000)
            )
            
        # Append to file
        with open(self.metrics_file, "a") as f:
            f.write(json.dumps({
                "timestamp": entry.timestamp,
                "event_type": entry.event_type,
                "model": entry.model,
                "tokens_in": entry.tokens_in,
                "tokens_out": entry.tokens_out,
                "latency_ms": entry.latency_ms,
                "success": entry.success,
                "cost_usd": entry.cost_usd,
                "metadata": entry.metadata
            }) + "\n")
            
        # Add to cache
        self.recent_metrics.append(entry)
        if len(self.recent_metrics) > self.max_cache_size:
            self.recent_metrics.pop(0)
            
    def log_token_usage(self, model: str, tokens_in: int, tokens_out: int, 
                       latency_ms: float, metadata: Dict[str, Any] = None):
        """Convenience method for logging token usage"""
        entry = MetricEntry(
            timestamp=time.time(),
            event_type="token_usage",
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            metadata=metadata or {}
        )
        self.log_metric(entry)
        
    def log_api_call(self, model: str, success: bool, latency_ms: float, 
                    error: Optional[str] = None):
        """Log an API call attempt"""
        entry = MetricEntry(
            timestamp=time.time(),
            event_type="api_call",
            model=model,
            latency_ms=latency_ms,
            success=success,
            metadata={"error": error} if error else {}
        )
        self.log_metric(entry)
        
    def get_stats(self, timeframe_hours: int = 24, 
                  project_id: Optional[str] = None,
                  conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Get aggregated statistics for a given timeframe and scope"""
        cutoff_time = time.time() - (timeframe_hours * 3600)
        
        # Filter metrics
        filtered = [
            m for m in self._load_metrics()
            if m.timestamp >= cutoff_time
        ]
        
        # Apply scope filters
        if project_id:
            filtered = [m for m in filtered if m.metadata.get("project_id") == project_id]
        if conversation_id:
            filtered = [m for m in filtered if m.metadata.get("conversation_id") == conversation_id]
            
        if not filtered:
            return {"error": "No data found"}
            
        # Calculate aggregates
        total_tokens_in = sum(m.tokens_in for m in filtered)
        total_tokens_out = sum(m.tokens_out for m in filtered)
        total_cost = sum(m.cost_usd for m in filtered)
        successful_calls = sum(1 for m in filtered if m.success)
        failed_calls = len(filtered) - successful_calls
        
        latencies = [m.latency_ms for m in filtered if m.latency_ms > 0]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0
        max_latency = max(latencies) if latencies else 0
        
        # Calculate rates (RPS, RPM, RPH, RPD)
        time_span_seconds = timeframe_hours * 3600
        rps = len(filtered) / time_span_seconds if time_span_seconds > 0 else 0
        rpm = rps * 60
        rph = rps * 3600
        rpd = rps * 86400
        
        # Tokens per second
        tps = (total_tokens_in + total_tokens_out) / time_span_seconds if time_span_seconds > 0 else 0
        
        # Model breakdown
        model_stats = defaultdict(lambda: {"tokens": 0, "cost": 0, "calls": 0})
        for m in filtered:
            model_stats[m.model]["tokens"] += m.tokens_in + m.tokens_out
            model_stats[m.model]["cost"] += m.cost_usd
            model_stats[m.model]["calls"] += 1
            
        return {
            "timeframe_hours": timeframe_hours,
            "scope": {
                "project_id": project_id,
                "conversation_id": conversation_id
            },
            "totals": {
                "tokens_in": total_tokens_in,
                "tokens_out": total_tokens_out,
                "total_tokens": total_tokens_in + total_tokens_out,
                "cost_usd": round(total_cost, 4),
                "successful_calls": successful_calls,
                "failed_calls": failed_calls,
                "total_calls": len(filtered)
            },
            "performance": {
                "avg_latency_ms": round(avg_latency, 2),
                "max_latency_ms": round(max_latency, 2),
                "rps": round(rps, 4),
                "rpm": round(rpm, 2),
                "rph": round(rph, 2),
                "rpd": round(rpd, 2),
                "tps": round(tps, 2)
            },
            "models": dict(model_stats),
            "efficiency": {
                "avg_tokens_per_call": round((total_tokens_in + total_tokens_out) / len(filtered), 2) if filtered else 0,
                "success_rate": round(successful_calls / len(filtered) * 100, 2) if filtered else 0
            }
        }
        
    def _load_metrics(self, limit: int = 10000) -> List[MetricEntry]:
        """Load metrics from file (most recent first)"""
        metrics = []
        
        if not os.path.exists(self.metrics_file):
            return self.recent_metrics
            
        try:
            with open(self.metrics_file, "r") as f:
                lines = f.readlines()[-limit:]  # Load last N lines
                
            for line in reversed(lines):
                try:
                    data = json.loads(line.strip())
                    metrics.append(MetricEntry(
                        timestamp=data["timestamp"],
                        event_type=data["event_type"],
                        model=data.get("model", "unknown"),
                        tokens_in=data.get("tokens_in", 0),
                        tokens_out=data.get("tokens_out", 0),
                        latency_ms=data.get("latency_ms", 0),
                        success=data.get("success", True),
                        cost_usd=data.get("cost_usd", 0),
                        metadata=data.get("metadata", {})
                    ))
                except:
                    continue
        except Exception as e:
            logger.error(f"Error loading metrics: {e}")
            
        return metrics + self.recent_metrics
        
    def get_cost_estimate(self, timeframe_hours: int = 24) -> float:
        """Get estimated cost for timeframe"""
        stats = self.get_stats(timeframe_hours)
        return stats.get("totals", {}).get("cost_usd", 0)
        
    def export_report(self, output_path: str, timeframe_hours: int = 24):
        """Export analytics report to JSON file"""
        stats = self.get_stats(timeframe_hours)
        stats["generated_at"] = time.time()
        
        with open(output_path, "w") as f:
            json.dump(stats, f, indent=2)
            
        logger.info(f"Exported analytics report to {output_path}")

# Example usage
if __name__ == "__main__":
    analytics = UsageAnalytics("/workspace")
    
    # Log some sample metrics
    analytics.log_token_usage(
        model="qwen-72b",
        tokens_in=1500,
        tokens_out=800,
        latency_ms=2340,
        metadata={"project_id": "proj_001", "conversation_id": "conv_123"}
    )
    
    analytics.log_api_call(
        model="qwen-72b",
        success=True,
        latency_ms=1200
    )
    
    # Get stats
    stats = analytics.get_stats(timeframe_hours=24, project_id="proj_001")
    print("Analytics Summary:")
    print(json.dumps(stats, indent=2))
    
    # Export report
    analytics.export_report("/workspace/analytics_report.json")
