use sysinfo::{System, SystemExt};
use tauri::AppHandle;

pub fn get_system() -> System {
    let mut sys = System::new_all();
    sys.refresh_all();
    sys
}

pub fn monitor_loop(app_handle: AppHandle) {
    let mut sys = System::new_all();
    
    loop {
        std::thread::sleep(std::time::Duration::from_secs(2));
        
        sys.refresh_all();
        
        let cpu_usage = sys.cpu_usage();
        let memory_used = sys.used_memory();
        let memory_total = sys.total_memory();
        
        // Emit event to frontend if memory is critical
        if memory_used as f32 / memory_total as f32 > 0.9 {
            let _ = app_handle.emit("system://low_memory", serde_json::json!({
                "cpu_usage": cpu_usage,
                "memory_used": memory_used,
                "memory_total": memory_total,
                "available": memory_total - memory_used
            }));
            
            log::warn!("Low memory warning: {}% used", (memory_used as f32 / memory_total as f32) * 100.0);
        }
    }
}
