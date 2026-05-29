"""
QwenOS Configuration Management System
Handles all configuration loading, validation, and persistence
"""
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field, asdict


@dataclass
class ModelConfig:
    """Configuration for inference engine and models"""
    engine_type: str = "llama_cpp"  # llama_cpp, ollama, api
    model_path: Optional[str] = None
    model_url: Optional[str] = None  # HuggingFace URL
    context_size: int = 8192
    gpu_layers: int = -1  # -1 = auto, 0 = CPU only
    n_threads: int = 0  # 0 = auto
    mtp_enabled: bool = True  # Multi-token prediction
    turboquant: bool = True
    download_dir: Optional[str] = None


@dataclass
class MemoryConfig:
    """Configuration for memory systems"""
    lmdb_map_size: int = 10 * 1024 * 1024 * 1024  # 10GB default
    lmdb_max_dbs: int = 64
    lmdb_max_readers: int = 128
    chroma_persist_dir: Optional[str] = None
    document_root: Optional[str] = None
    compaction_threshold_tokens: int = 200
    enable_summarization: bool = True


@dataclass
class SecurityConfig:
    """Security and sandboxing configuration"""
    workspace_root: Optional[str] = None
    allow_host_read: bool = True
    require_approval_write: bool = True
    require_approval_external: bool = True
    sandbox_mode: str = "native"  # native, docker, none
    network_whitelist: list = field(default_factory=list)
    credential_vault_key: Optional[str] = None  # AES-256 key


@dataclass
class ToolConfig:
    """Tool system configuration"""
    tool_registry_path: Optional[str] = None
    mcp_servers: list = field(default_factory=list)
    update_mode: str = "review"  # review, yolo
    base_tools_enabled: list = field(default_factory=lambda: [
        "read", "write", "edit", "search", "websearch"
    ])


@dataclass
class UIConfig:
    """User interface configuration"""
    theme: str = "dark"
    language: str = "en"
    show_context_monitor: bool = True
    enable_ghost_mode: bool = False
    virtual_scroll_threshold: int = 100


@dataclass
class QwenOSConfig:
    """Main configuration container"""
    model: ModelConfig = field(default_factory=ModelConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    tools: ToolConfig = field(default_factory=ToolConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QwenOSConfig':
        config = cls()
        if 'model' in data:
            config.model = ModelConfig(**data['model'])
        if 'memory' in data:
            config.memory = MemoryConfig(**data['memory'])
        if 'security' in data:
            config.security = SecurityConfig(**data['security'])
        if 'tools' in data:
            config.tools = ToolConfig(**data['tools'])
        if 'ui' in data:
            config.ui = UIConfig(**data['ui'])
        return config


class ConfigManager:
    """Manages configuration loading, saving, and validation"""
    
    DEFAULT_CONFIG_FILE = "qwenos_config.json"
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path) if config_path else None
        self.config = QwenOSConfig()
        
    def load(self, path: Optional[Path] = None) -> QwenOSConfig:
        """Load configuration from file"""
        config_file = path or self.config_path
        if not config_file:
            config_file = Path(self.DEFAULT_CONFIG_FILE)
        
        if config_file.exists():
            with open(config_file, 'r') as f:
                data = json.load(f)
                self.config = QwenOSConfig.from_dict(data)
        
        # Apply defaults for critical paths
        if not self.config.security.workspace_root:
            self.config.security.workspace_root = str(Path.cwd() / "workspace")
        if not self.config.memory.document_root:
            self.config.memory.document_root = str(Path.cwd() / "documents")
        if not self.config.model.download_dir:
            self.config.model.download_dir = str(Path.cwd() / "models")
            
        return self.config
    
    def save(self, path: Optional[Path] = None) -> None:
        """Save configuration to file"""
        config_file = path or self.config_path or Path(self.DEFAULT_CONFIG_FILE)
        with open(config_file, 'w') as f:
            json.dump(self.config.to_dict(), f, indent=2)
    
    def validate(self) -> list:
        """Validate configuration and return list of issues"""
        issues = []
        
        # Check workspace exists
        workspace = Path(self.config.security.workspace_root)
        if not workspace.exists():
            try:
                workspace.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                issues.append(f"Cannot create workspace directory: {e}")
        
        # Check model download directory
        download_dir = Path(self.config.model.download_dir)
        if not download_dir.exists():
            try:
                download_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                issues.append(f"Cannot create model download directory: {e}")
        
        # Validate context size
        if self.config.model.context_size < 1024:
            issues.append("Context size must be at least 1024 tokens")
        
        # Validate security settings
        if not self.config.security.allow_host_read and not self.config.security.workspace_root:
            issues.append("Either allow host read or set workspace root")
        
        return issues
    
    def get_workspace_root(self) -> Path:
        """Get the workspace root directory"""
        return Path(self.config.security.workspace_root)
    
    def is_path_allowed(self, path: str, operation: str = "read") -> bool:
        """Check if a path is allowed for the given operation"""
        path_obj = Path(path).resolve()
        workspace = self.get_workspace_root().resolve()
        
        if operation == "read":
            if self.config.security.allow_host_read:
                return True
            # Check if within workspace
            try:
                path_obj.relative_to(workspace)
                return True
            except ValueError:
                return False
        else:  # write or execute
            if not self.config.security.require_approval_write:
                # Still restrict to workspace
                try:
                    path_obj.relative_to(workspace)
                    return True
                except ValueError:
                    return False
            # Requires approval - check later
            return True


# Singleton instance
_config_manager: Optional[ConfigManager] = None

def get_config_manager() -> ConfigManager:
    """Get the global configuration manager instance"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager()
    return _config_manager
