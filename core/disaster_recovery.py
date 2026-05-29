"""
QwenOS Disaster Recovery Manager
Handles Write-Ahead Logging, snapshots, and auto-repair mechanisms.
"""
import json
import os
import shutil
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import logging
import hashlib

logger = logging.getLogger(__name__)

@dataclass
class WAL_Entry:
    id: str
    timestamp: float
    operation: str
    target: str
    data: Dict[str, Any]
    checksum: str
    committed: bool = False

class DisasterRecoveryManager:
    def __init__(self, workspace_dir: str, lmdb_env=None):
        self.workspace_dir = workspace_dir
        self.lmdb_env = lmdb_env
        self.wal_dir = os.path.join(workspace_dir, ".qwenos", "wal")
        self.snapshot_dir = os.path.join(workspace_dir, ".qwenos", "snapshots")
        self.wal_log_file = os.path.join(self.wal_dir, "wal.log")
        
        os.makedirs(self.wal_dir, exist_ok=True)
        os.makedirs(self.snapshot_dir, exist_ok=True)
        
        self.pending_operations: List[WAL_Entry] = []
        
    def _calculate_checksum(self, data: Dict[str, Any]) -> str:
        """Calculate SHA256 checksum for data integrity"""
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.sha256(json_str.encode()).hexdigest()
        
    def log_operation(self, operation: str, target: str, data: Dict[str, Any]) -> str:
        """Log an operation to the Write-Ahead Log before execution"""
        entry_id = f"op_{int(time.time() * 1000)}"
        entry = WAL_Entry(
            id=entry_id,
            timestamp=time.time(),
            operation=operation,
            target=target,
            data=data,
            checksum=self._calculate_checksum(data)
        )
        
        # Append to WAL file
        with open(self.wal_log_file, "a") as f:
            f.write(json.dumps({
                "id": entry.id,
                "timestamp": entry.timestamp,
                "operation": entry.operation,
                "target": entry.target,
                "data": entry.data,
                "checksum": entry.checksum,
                "committed": False
            }) + "\n")
            
        self.pending_operations.append(entry)
        logger.debug(f"WAL: Logged operation {entry.id} - {operation} on {target}")
        return entry.id
        
    def commit_operation(self, entry_id: str):
        """Mark an operation as successfully committed"""
        entry = next((e for e in self.pending_operations if e.id == entry_id), None)
        if entry:
            entry.committed = True
            # Update WAL file
            self._rewrite_wal()
            logger.debug(f"WAL: Committed operation {entry_id}")
            
    def _rewrite_wal(self):
        """Rewrite WAL file removing committed entries older than threshold"""
        cutoff_time = time.time() - 3600  # Keep 1 hour of uncommitted ops
        
        active_entries = [
            e for e in self.pending_operations 
            if not e.committed or (time.time() - e.timestamp) < cutoff_time
        ]
        
        with open(self.wal_log_file, "w") as f:
            for entry in active_entries:
                f.write(json.dumps({
                    "id": entry.id,
                    "timestamp": entry.timestamp,
                    "operation": entry.operation,
                    "target": entry.target,
                    "data": entry.data,
                    "checksum": entry.checksum,
                    "committed": entry.committed
                }) + "\n")
                
        self.pending_operations = active_entries
        
    def create_snapshot(self, snapshot_name: str) -> str:
        """Create a full snapshot of critical system state"""
        snapshot_path = os.path.join(self.snapshot_dir, snapshot_name)
        
        if os.path.exists(snapshot_path):
            raise ValueError(f"Snapshot {snapshot_name} already exists")
            
        try:
            # Copy LMDB files
            if self.lmdb_env:
                lmdb_files = [f for f in os.listdir(self.workspace_dir) if f.endswith('.lmdb')]
                for f in lmdb_files:
                    src = os.path.join(self.workspace_dir, f)
                    dst = os.path.join(snapshot_path, f)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                    
            # Copy config
            config_src = os.path.join(self.workspace_dir, "config.json")
            if os.path.exists(config_src):
                shutil.copy2(config_src, os.path.join(snapshot_path, "config.json"))
                
            # Save metadata
            metadata = {
                "name": snapshot_name,
                "created_at": time.time(),
                "files_count": len(lmdb_files) if self.lmdb_env else 0
            }
            with open(os.path.join(snapshot_path, "metadata.json"), "w") as f:
                json.dump(metadata, f)
                
            logger.info(f"Created snapshot: {snapshot_name}")
            return snapshot_path
        except Exception as e:
            logger.error(f"Failed to create snapshot: {e}")
            raise
            
    def restore_snapshot(self, snapshot_name: str) -> bool:
        """Restore system state from a snapshot"""
        snapshot_path = os.path.join(self.snapshot_dir, snapshot_name)
        
        if not os.path.exists(snapshot_path):
            logger.error(f"Snapshot {snapshot_name} not found")
            return False
            
        try:
            # Restore LMDB files
            if self.lmdb_env:
                lmdb_files = [f for f in os.listdir(snapshot_path) if f.endswith('.lmdb')]
                for f in lmdb_files:
                    src = os.path.join(snapshot_path, f)
                    dst = os.path.join(self.workspace_dir, f)
                    shutil.copy2(src, dst)
                    
            # Restore config
            config_src = os.path.join(snapshot_path, "config.json")
            if os.path.exists(config_src):
                shutil.copy2(config_src, os.path.join(self.workspace_dir, "config.json"))
                
            logger.info(f"Restored snapshot: {snapshot_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to restore snapshot: {e}")
            return False
            
    def recover_from_wal(self) -> int:
        """Replay uncommitted operations from WAL after crash"""
        if not os.path.exists(self.wal_log_file):
            return 0
            
        recovered_count = 0
        with open(self.wal_log_file, "r") as f:
            for line in f:
                try:
                    entry_data = json.loads(line.strip())
                    if not entry_data.get("committed", False):
                        # Verify checksum
                        expected_checksum = entry_data["checksum"]
                        actual_checksum = self._calculate_checksum(entry_data["data"])
                        
                        if expected_checksum != actual_checksum:
                            logger.warning(f"Checksum mismatch for operation {entry_data['id']}")
                            continue
                            
                        # Replay operation (application-specific logic needed here)
                        logger.info(f"Replaying operation {entry_data['id']}: {entry_data['operation']}")
                        recovered_count += 1
                except Exception as e:
                    logger.error(f"Error parsing WAL entry: {e}")
                    
        return recovered_count
        
    def check_integrity(self) -> Dict[str, Any]:
        """Check database and file integrity"""
        issues = []
        
        # Check LMDB files
        if self.lmdb_env:
            try:
                # Basic LMDB health check
                with self.lmdb_env.begin() as txn:
                    cursor = txn.cursor()
                    next(cursor.first(), None)
            except Exception as e:
                issues.append(f"LMDB corruption detected: {str(e)}")
                
        # Check WAL consistency
        if os.path.exists(self.wal_log_file):
            with open(self.wal_log_file, "r") as f:
                for i, line in enumerate(f):
                    try:
                        json.loads(line.strip())
                    except:
                        issues.append(f"WAL line {i+1} is corrupted")
                        
        return {
            "healthy": len(issues) == 0,
            "issues": issues,
            "timestamp": time.time()
        }
        
    def auto_repair(self) -> bool:
        """Attempt automatic repair of minor issues"""
        integrity = self.check_integrity()
        
        if integrity["healthy"]:
            return True
            
        for issue in integrity["issues"]:
            if "WAL line" in issue:
                # Truncate corrupted WAL
                logger.warning("Truncating corrupted WAL")
                with open(self.wal_log_file, "r+") as f:
                    lines = f.readlines()
                    f.truncate(0)
                    f.writelines(lines[:int(issue.split()[2])-1])
                return True
                
        return False

# Example usage
if __name__ == "__main__":
    dr = DisasterRecoveryManager("/workspace")
    
    # Log an operation
    op_id = dr.log_operation("write_file", "test.txt", {"content": "hello"})
    
    # Simulate success
    dr.commit_operation(op_id)
    
    # Create snapshot
    dr.create_snapshot("backup_001")
    
    # Check integrity
    status = dr.check_integrity()
    print(f"System healthy: {status['healthy']}")
