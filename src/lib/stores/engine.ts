import { writable } from 'svelte/store';

export interface SystemStats {
  cpu_usage: number;
  memory_total: number;
  memory_used: number;
  memory_available: number;
  llm_memory_reserved: number;
}

export interface DownloadProgress {
  downloaded: number;
  total: number;
  percentage: number;
}

export const systemStats = writable<SystemStats | null>(null);
export const downloadProgress = writable<DownloadProgress | null>(null);
export const contextUsage = writable({
  total: 32768,
  used: 0,
  available: 32768
});

export const agentThoughts = writable<string[]>([]);
export const activeAgents = writable<any[]>([]);
