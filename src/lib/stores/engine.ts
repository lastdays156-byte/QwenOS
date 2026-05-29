import { writable } from 'svelte/store';

export interface SystemState {
    cpuUsage: number;
    memoryTotal: number;
    memoryUsed: number;
    memoryAvailable: number;
}

export interface ModelStatus {
    loaded: boolean;
    name: string | null;
    contextSize: number;
    usedTokens: number;
}

export const systemState = writable<SystemState>({
    cpuUsage: 0,
    memoryTotal: 0,
    memoryUsed: 0,
    memoryAvailable: 0
});

export const modelStatus = writable<ModelStatus>({
    loaded: false,
    name: null,
    contextSize: 0,
    usedTokens: 0
});

export const agentLogs = writable<Array<{timestamp: number, message: string, type: string}>>([]);

export function updateSystemState(state: SystemState) {
    systemState.set(state);
}

export function updateModelStatus(status: ModelStatus) {
    modelStatus.set(status);
}

export function addAgentLog(message: string, type: string = 'info') {
    agentLogs.update(logs => [...logs, { timestamp: Date.now(), message, type }]);
}
