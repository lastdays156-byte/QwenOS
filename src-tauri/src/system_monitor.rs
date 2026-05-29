use sysinfo::{System, ProcessExt, SystemExt};
use serde::Serialize;

#[derive(Clone, Serialize)]
pub struct SystemStats {
    pub cpu_usage: f32,
    pub memory_total: u64,
    pub memory_used: u64,
    pub memory_available: u64,
    pub llm_memory_reserved: u64,
}

pub struct SystemMonitor {
    system: System,
    llm_reserved: u64,
}

impl SystemMonitor {
    pub fn new() -> Self {
        let mut system = System::new_all();
        system.refresh_all();
        
        // Reserve 80% of available RAM for LLM by default
        let available = system.available_memory();
        let llm_reserved = (available as f32 * 0.8) as u64;
        
        Self {
            system,
            llm_reserved,
        }
    }

    pub fn get_stats(&mut self) -> SystemStats {
        self.system.refresh_all();
        
        let total = self.system.total_memory();
        let used = self.system.used_memory();
        let available = self.system.available_memory();
        
        SystemStats {
            cpu_usage: self.system.global_cpu_usage(),
            memory_total: total,
            memory_used: used,
            memory_available: available,
            llm_memory_reserved: self.llm_reserved,
        }
    }

    pub fn is_memory_pressure_high(&mut self) -> bool {
        let stats = self.get_stats();
        // Trigger pressure mode if available < reserved - 1GB buffer
        stats.memory_available < (self.llm_reserved.saturating_sub(1024 * 1024 * 1024))
    }
}
