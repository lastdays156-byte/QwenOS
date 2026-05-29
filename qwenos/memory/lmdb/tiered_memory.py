"""
QwenOS LMDB Memory Manager - Tiered Architecture
Implements the multi-layer database system with Lightning Memory-Mapped Database
"""
import lmdb
import json
import pickle
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import hashlib


@dataclass
class MemoryEntry:
    """Base memory entry structure"""
    id: str
    timestamp: datetime
    layer: str  # base, hourly, daily, weekly, monthly, yearly
    content: Any
    metadata: Dict[str, Any]
    child_entries: List[str]  # IDs of entries from lower layers used in summarization
    parent_entry: Optional[str] = None  # ID of summary entry in higher layer


class LMDBTieredMemory:
    """
    Multi-layer LMDB memory system with automatic tiering
    Layers: base -> hourly -> daily -> weekly -> monthly -> yearly
    """
    
    LAYERS = ['base', 'hourly', 'daily', 'weekly', 'monthly', 'yearly']
    
    def __init__(self, db_path: str, map_size: int = 10*1024*1024*1024):
        """
        Initialize LMDB with multiple named databases for each layer
        
        Args:
            db_path: Path to LMDB database directory
            map_size: Maximum database size in bytes (default 10GB)
        """
        self.db_path = Path(db_path)
        self.db_path.mkdir(parents=True, exist_ok=True)
        
        # Open LMDB environment
        self.env = lmdb.open(
            str(self.db_path),
            map_size=map_size,
            max_dbs=len(self.LAYERS) + 2,  # layers + index + metadata
            max_readers=128
        )
        
        # Open named databases for each layer
        self.dbs = {}
        with self.env.begin(write=True) as txn:
            for layer in self.LAYERS:
                self.dbs[layer] = self.env.open_db(layer.encode(), txn=txn)
            
            # Index DB for fast lookups by ID across all layers
            self.index_db = self.env.open_db(b'index', txn=txn)
            # Metadata DB for configuration and stats
            self.metadata_db = self.env.open_db(b'metadata', txn=txn)
    
    def _generate_id(self, content: Any, timestamp: datetime) -> str:
        """Generate unique ID for an entry"""
        content_str = json.dumps(content, sort_keys=True, default=str)
        time_str = timestamp.isoformat()
        hash_input = f"{content_str}{time_str}"
        return hashlib.sha256(hash_input.encode()).hexdigest()[:16]
    
    def add_entry(self, layer: str, content: Any, metadata: Dict = None, 
                  child_entries: List[str] = None) -> str:
        """
        Add an entry to the specified layer
        
        Args:
            layer: Target layer (base, hourly, daily, etc.)
            content: Entry content (will be pickled)
            metadata: Optional metadata dictionary
            child_entries: List of child entry IDs from lower layers
            
        Returns:
            Entry ID
        """
        if layer not in self.LAYERS:
            raise ValueError(f"Invalid layer: {layer}. Must be one of {self.LAYERS}")
        
        timestamp = datetime.now()
        entry_id = self._generate_id(content, timestamp)
        
        entry = MemoryEntry(
            id=entry_id,
            timestamp=timestamp,
            layer=layer,
            content=content,
            metadata=metadata or {},
            child_entries=child_entries or []
        )
        
        # Serialize entry
        serialized = pickle.dumps(entry)
        
        with self.env.begin(write=True) as txn:
            # Store in layer-specific DB
            txn.put(
                f"{layer}:{entry_id}".encode(),
                serialized,
                db=self.dbs[layer]
            )
            
            # Update index for cross-layer lookup
            txn.put(
                entry_id.encode(),
                layer.encode(),
                db=self.index_db
            )
        
        return entry_id
    
    def get_entry(self, entry_id: str) -> Optional[MemoryEntry]:
        """Retrieve an entry by ID from any layer"""
        with self.env.begin() as txn:
            # Look up layer in index
            layer_bytes = txn.get(entry_id.encode(), db=self.index_db)
            if not layer_bytes:
                return None
            
            layer = layer_bytes.decode()
            if layer not in self.dbs:
                return None
            
            # Retrieve from layer-specific DB
            data = txn.get(f"{layer}:{entry_id}".encode(), db=self.dbs[layer])
            if not data:
                return None
            
            return pickle.loads(data)
    
    def get_entries_by_layer(self, layer: str, limit: int = 100) -> List[MemoryEntry]:
        """Get recent entries from a specific layer"""
        entries = []
        prefix = f"{layer}:".encode()
        
        with self.env.begin() as txn:
            cursor = txn.cursor(db=self.dbs[layer])
            count = 0
            
            # Iterate in reverse order (most recent first)
            if cursor.last():
                while count < limit:
                    key, value = cursor.item()
                    if not key.startswith(prefix):
                        if not cursor.prev():
                            break
                        continue
                    
                    entry = pickle.loads(value)
                    entries.append(entry)
                    count += 1
                    
                    if not cursor.prev():
                        break
        
        return entries
    
    def get_child_entries(self, entry_id: str) -> List[MemoryEntry]:
        """Get all child entries referenced by an entry"""
        entry = self.get_entry(entry_id)
        if not entry or not entry.child_entries:
            return []
        
        children = []
        for child_id in entry.child_entries:
            child = self.get_entry(child_id)
            if child:
                children.append(child)
        
        return children
    
    def delete_entry(self, entry_id: str) -> bool:
        """Delete an entry and update references"""
        with self.env.begin(write=True) as txn:
            # Get entry to find its layer
            layer_bytes = txn.get(entry_id.encode(), db=self.index_db)
            if not layer_bytes:
                return False
            
            layer = layer_bytes.decode()
            
            # Remove from layer DB
            txn.delete(f"{layer}:{entry_id}".encode(), db=self.dbs[layer])
            # Remove from index
            txn.delete(entry_id.encode(), db=self.index_db)
        
        return True
    
    def compact_to_higher_layer(self, source_layer: str, target_layer: str,
                                 entry_ids: List[str], summary_content: Any) -> str:
        """
        Create a summary entry in a higher layer from multiple lower layer entries
        
        Args:
            source_layer: Layer of entries being summarized
            target_layer: Layer for the summary
            entry_ids: IDs of entries being summarized
            summary_content: The summarized content
            
        Returns:
            ID of the new summary entry
        """
        # Verify layer hierarchy
        source_idx = self.LAYERS.index(source_layer)
        target_idx = self.LAYERS.index(target_layer)
        
        if target_idx <= source_idx:
            raise ValueError("Target layer must be higher than source layer")
        
        # Create summary entry with references to children
        summary_id = self.add_entry(
            layer=target_layer,
            content=summary_content,
            metadata={'compacted_from': source_layer},
            child_entries=entry_ids
        )
        
        # Update parent references in children
        with self.env.begin(write=True) as txn:
            for child_id in entry_ids:
                child_data = txn.get(f"{source_layer}:{child_id}".encode(), 
                                    db=self.dbs[source_layer])
                if child_data:
                    child = pickle.loads(child_data)
                    child.parent_entry = summary_id
                    txn.put(
                        f"{source_layer}:{child_id}".encode(),
                        pickle.dumps(child),
                        db=self.dbs[source_layer]
                    )
        
        return summary_id
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        stats = {'layers': {}}
        
        with self.env.begin() as txn:
            for layer in self.LAYERS:
                stat = txn.stat(db=self.dbs[layer])
                stats['layers'][layer] = {
                    'entries': stat['entries'],
                    'pages': stat['leaf_pages'] + stat['overflow_pages'] + stat['branch_pages']
                }
            
            # Overall env stats
            env_info = self.env.info()
            stats['total_entries'] = sum(
                s['entries'] for s in stats['layers'].values()
            )
            stats['map_size'] = env_info['map_size']
            stats['last_pgno'] = env_info.get('last_pgno', 0)
        
        return stats
    
    def close(self):
        """Close the LMDB environment"""
        self.env.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Convenience functions for global usage
_memory_instance: Optional[LMDBTieredMemory] = None

def get_tiered_memory(db_path: str = "qwenos_memory", 
                      map_size: int = 10*1024*1024*1024) -> LMDBTieredMemory:
    """Get or create the global tiered memory instance"""
    global _memory_instance
    if _memory_instance is None:
        _memory_instance = LMDBTieredMemory(db_path, map_size)
    return _memory_instance
