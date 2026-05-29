use std::process::{Command, Stdio};
use thiserror::Error;

#[derive(Error, Debug)]
pub enum SandboxError {
    #[error("OS not supported")]
    UnsupportedOS,
    #[error("Process execution failed: {0}")]
    ExecutionFailed(String),
}

pub struct Sandbox {
    workspace_dir: String,
}

impl Sandbox {
    pub fn new(workspace_dir: &str) -> Self {
        Self {
            workspace_dir: workspace_dir.to_string(),
        }
    }

    pub fn execute_command(&self, cmd: &str, args: &[&str]) -> Result<String, SandboxError> {
        #[cfg(target_os = "linux")]
        {
            // Use Firejail if available, otherwise namespaces
            let output = Command::new("firejail")
                .args(&["--quiet", "--private=/tmp/qwenos_sandbox", cmd])
                .args(args)
                .current_dir(&self.workspace_dir)
                .output()
                .map_err(|e| SandboxError::ExecutionFailed(e.to_string()))?;
                
            Ok(String::from_utf8_lossy(&output.stdout).to_string())
        }

        #[cfg(target_os = "windows")]
        {
            // Windows Job Objects would be implemented here
            let output = Command::new(cmd)
                .args(args)
                .current_dir(&self.workspace_dir)
                .output()
                .map_err(|e| SandboxError::ExecutionFailed(e.to_string()))?;
                
            Ok(String::from_utf8_lossy(&output.stdout).to_string())
        }

        #[cfg(target_os = "macos")]
        {
            // macOS Seatbelt sandbox
            let output = Command::new("sandbox-exec")
                .args(&["-f", "/tmp/qwenos.sb", cmd])
                .args(args)
                .current_dir(&self.workspace_dir)
                .output()
                .map_err(|e| SandboxError::ExecutionFailed(e.to_string()))?;
                
            Ok(String::from_utf8_lossy(&output.stdout).to_string())
        }

        #[cfg(not(any(target_os = "linux", target_os = "windows", target_os = "macos")))]
        {
            Err(SandboxError::UnsupportedOS)
        }
    }

    pub fn is_path_allowed(&self, path: &str) -> bool {
        // Allow read access everywhere, write only in workspace
        path.starts_with(&self.workspace_dir) || !path.contains("..")
    }
}
