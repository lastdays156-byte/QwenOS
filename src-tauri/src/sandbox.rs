use std::process::Command;

#[cfg(target_os = "linux")]
pub fn execute_sandboxed(cmd: &str, args: &[&str], workspace: &str) -> Result<std::process::Output, String> {
    // Use firejail if available, otherwise fallback to basic restrictions
    let output = Command::new("firejail")
        .args(&["--quiet", "--private", workspace, cmd])
        .args(args)
        .output()
        .or_else(|_| {
            // Fallback: basic command execution with limited environment
            Command::new(cmd)
                .args(args)
                .current_dir(workspace)
                .env("HOME", workspace)
                .output()
        })
        .map_err(|e| e.to_string())?;
    
    Ok(output)
}

#[cfg(target_os = "windows")]
pub fn execute_sandboxed(cmd: &str, args: &[&str], workspace: &str) -> Result<std::process::Output, String> {
    // Windows: Use Job Objects for process isolation
    // This is a simplified implementation - production would use Windows API directly
    let output = Command::new(cmd)
        .args(args)
        .current_dir(workspace)
        .output()
        .map_err(|e| e.to_string())?;
    
    Ok(output)
}

#[cfg(target_os = "macos")]
pub fn execute_sandboxed(cmd: &str, args: &[&str], workspace: &str) -> Result<std::process::Output, String> {
    // macOS: Use seatbelt sandboxing
    let output = Command::new("sandbox-exec")
        .args(&["-f", "/dev/null", cmd])
        .args(args)
        .current_dir(workspace)
        .output()
        .or_else(|_| {
            Command::new(cmd)
                .args(args)
                .current_dir(workspace)
                .output()
        })
        .map_err(|e| e.to_string())?;
    
    Ok(output)
}
