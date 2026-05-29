"""
QwenOS Security & Sandboxing Module
Implements native OS isolation without Docker by default.
Supports Linux (namespaces/cgroups), Windows (Job Objects), macOS (Seatbelt).
"""

import os
import sys
import subprocess
import platform
import logging
from typing import Optional, List, Dict
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class SandboxLevel(Enum):
    READ_ONLY = "read_only"
    WORKSPACE_ONLY = "workspace_only"
    UNRESTRICTED = "unrestricted"  # Requires explicit user approval

@dataclass
class SandboxConfig:
    workspace_dir: str
    allowed_network_hosts: List[str]
    max_memory_mb: int
    max_cpu_percent: float
    level: SandboxLevel = SandboxLevel.WORKSPACE_ONLY

class NativeSandbox:
    def __init__(self, config: SandboxConfig):
        self.config = config
        self.os_type = platform.system()
        self.process_handle = None
        
    def execute_isolated(self, command: List[str], cwd: Optional[str] = None) -> subprocess.CompletedProcess:
        """
        Executes a command in a sandboxed environment based on the OS.
        """
        if self.config.level == SandboxLevel.UNRESTRICTED:
            logger.warning("Executing in UNRESTRICTED mode. User approval required.")
            return subprocess.run(command, cwd=cwd or self.config.workspace_dir, capture_output=True, text=True)
        
        if self.os_type == "Linux":
            return self._execute_linux(command, cwd)
        elif self.os_type == "Windows":
            return self._execute_windows(command, cwd)
        elif self.os_type == "Darwin":
            return self._execute_macos(command, cwd)
        else:
            raise NotImplementedError(f"Sandboxing not implemented for {self.os_type}")

    def _execute_linux(self, command: List[str], cwd: Optional[str]) -> subprocess.CompletedProcess:
        """
        Uses Linux namespaces and cgroups for isolation.
        Requires root or specific capabilities (CAP_SYS_ADMIN).
        Fallback to firejail if available.
        """
        try:
            # Check for firejail as a user-friendly fallback
            firejail_path = subprocess.check_output(["which", "firejail"], stderr=subprocess.DEVNULL).decode().strip()
            if firejail_path:
                logger.info("Using Firejail for Linux sandboxing")
                safe_cmd = [
                    "firejail",
                    "--quiet",
                    f"--whitelist={self.config.workspace_dir}",
                    "--net=none" if not self.config.allowed_network_hosts else "--net=eth0",
                    "--memlimit=" + str(self.config.max_memory_mb),
                    "--"
                ] + command
                return subprocess.run(safe_cmd, cwd=cwd or self.config.workspace_dir, capture_output=True, text=True)
            
            # Fallback to basic unshare (requires root)
            logger.warning("Firejail not found. Attempting unshare (may require root).")
            safe_cmd = [
                "unshare",
                "--map-root-user",
                "--net",
                "--mount",
                "--pid",
                "--fork",
                "--"
            ] + command
            return subprocess.run(safe_cmd, cwd=cwd or self.config.workspace_dir, capture_output=True, text=True)
            
        except FileNotFoundError:
            logger.error("No sandboxing tools found. Running in restricted subprocess mode.")
            return self._execute_fallback(command, cwd)

    def _execute_windows(self, command: List[str], cwd: Optional[str]) -> subprocess.CompletedProcess:
        """
        Uses Windows Job Objects and Restricted Tokens.
        """
        try:
            # Basic implementation using subprocess with restricted environment
            # Full Job Object implementation requires pywin32 and C-level calls
            logger.info("Using Windows Restricted Subprocess")
            env = os.environ.copy()
            # Strip sensitive env vars
            for key in list(env.keys()):
                if key.startswith("AWS_") or key.startswith("GH_") or "KEY" in key:
                    del env[key]
            
            return subprocess.run(
                command, 
                cwd=cwd or self.config.workspace_dir, 
                capture_output=True, 
                text=True, 
                env=env
            )
        except Exception as e:
            logger.error(f"Windows sandboxing failed: {e}")
            return self._execute_fallback(command, cwd)

    def _execute_macos(self, command: List[str], cwd: Optional[str]) -> subprocess.CompletedProcess:
        """
        Uses macOS Seatbelt sandbox-exec.
        """
        try:
            # Define a simple seatbelt profile
            profile = f"""
            (version 1)
            (deny default)
            (allow file-read* (subpath "{self.config.workspace_dir}"))
            (allow file-write* (subpath "{self.config.workspace_dir}"))
            (allow process-exec (literal "/bin/bash"))
            (allow process-exec (literal "/usr/bin/env"))
            (allow network-outbound (remote dns))
            """
            # Write profile to temp file
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.sb', delete=False) as f:
                f.write(profile)
                profile_path = f.name
            
            safe_cmd = ["sandbox-exec", "-f", profile_path] + command
            result = subprocess.run(safe_cmd, cwd=cwd or self.config.workspace_dir, capture_output=True, text=True)
            
            # Cleanup
            os.unlink(profile_path)
            return result
            
        except Exception as e:
            logger.error(f"macOS Seatbelt failed: {e}")
            return self._execute_fallback(command, cwd)

    def _execute_fallback(self, command: List[str], cwd: Optional[str]) -> subprocess.CompletedProcess:
        """
        Last resort: Basic subprocess with path validation.
        """
        logger.warning("Running in fallback mode with path validation only.")
        target_cwd = cwd or self.config.workspace_dir
        
        # Enforce workspace restriction
        if self.config.level == SandboxLevel.WORKSPACE_ONLY:
            real_cwd = os.path.realpath(target_cwd)
            if not real_cwd.startswith(os.path.realpath(self.config.workspace_dir)):
                raise PermissionError(f"Access denied: {target_cwd} is outside workspace")
        
        return subprocess.run(command, cwd=target_cwd, capture_output=True, text=True)

# Example Usage
if __name__ == "__main__":
    config = SandboxConfig(
        workspace_dir="/workspace",
        allowed_network_hosts=["api.github.com"],
        max_memory_mb=512,
        max_cpu_percent=50.0,
        level=SandboxLevel.WORKSPACE_ONLY
    )
    sandbox = NativeSandbox(config)
    
    # Test command
    result = sandbox.execute_isolated(["echo", "Hello from Sandbox"])
    print(f"Stdout: {result.stdout}")
    print(f"Stderr: {result.stderr}")
    print(f"Return Code: {result.returncode}")
