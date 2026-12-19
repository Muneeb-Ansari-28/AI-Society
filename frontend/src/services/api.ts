import type {
  BackendAgentDTO,
  BackendEventDTO,
  BackendWorldDTO,
  ConversationEvent,
  MemoryItem,
  PromiseItem,
  RelationshipInfo,
  SaveLoadResponse,
} from '../types/simulation';

const API_HOST = typeof window !== 'undefined' && window.location.hostname
  ? window.location.hostname
  : 'localhost';
const API_PROTOCOL = typeof window !== 'undefined' && window.location.protocol === 'https:'
  ? 'https'
  : 'http';
const API_BASE = `${API_PROTOCOL}://${API_HOST}:8000`;

export interface HealthResponse {
  status: string;
  ollama_model: string;
  ollama_connected: boolean;
  version: string;
}

export interface InteractResponse {
  agent_id: string;
  agent_name: string;
  response: string;
  mood: string;
}

export interface ActionExecutionResult {
  status: string;
  agent_id: string;
  agent_name: string;
  action: string;
  location: string;
  target?: string | null;
  reason: string;
  dialogue?: string | null;
  action_detail: string;
  description: string;
  energy: number;
  happiness: number;
  inventory: Record<string, number>;
  relationships?: Record<string, RelationshipInfo>;
  event_id?: string | number;
  time: string;
}

export interface DecisionResponse {
  agent: string;
  decision: {
    action: string;
    location: string;
    target?: string | null;
    reason: string;
    dialogue?: string | null;
  };
  execution: ActionExecutionResult;
  conversation?: ConversationEvent | null;
}

export const api = {
  async checkHealth(): Promise<HealthResponse | null> {
    try {
      const res = await fetch(`${API_BASE}/health`, { method: 'GET' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async getAgents(): Promise<BackendAgentDTO[]> {
    const res = await fetch(`${API_BASE}/api/agents`);
    if (!res.ok) throw new Error('Failed to fetch agents');
    return await res.json();
  },

  async getAgentMemories(agentId: string, limit: number = 10): Promise<MemoryItem[]> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/memories?limit=${limit}`);
    if (!res.ok) throw new Error(`Failed to fetch memories for ${agentId}`);
    return await res.json();
  },

  async searchAgentMemories(agentId: string, query: string, limit: number = 5): Promise<MemoryItem[]> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/memories/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, limit }),
    });
    if (!res.ok) throw new Error(`Failed to search memories for ${agentId}`);
    return await res.json();
  },

  async getAgentPromises(agentId: string): Promise<PromiseItem[]> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/promises`);
    if (!res.ok) throw new Error(`Failed to fetch promises for ${agentId}`);
    return await res.json();
  },

  async fulfillPromise(promiseId: number): Promise<{ status: string; promise_id: number }> {
    const res = await fetch(`${API_BASE}/api/agents/promises/${promiseId}/fulfill`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Failed to fulfill promise ${promiseId}`);
    return await res.json();
  },

  async moveAgent(agentId: string, location: string): Promise<ActionExecutionResult> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/move`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ location }),
    });
    if (!res.ok) throw new Error(`Failed to move agent ${agentId} to ${location}`);
    return await res.json();
  },

  async triggerConversation(agentId: string, targetId: string): Promise<ConversationEvent> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/converse/${targetId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Failed to trigger conversation between ${agentId} and ${targetId}`);
    return await res.json();
  },

  async triggerDecision(agentId: string): Promise<DecisionResponse> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Failed to trigger decision for ${agentId}`);
    return await res.json();
  },

  async interactWithAgent(agentId: string, message: string): Promise<InteractResponse> {
    const res = await fetch(`${API_BASE}/api/agents/${agentId}/interact`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
    if (!res.ok) throw new Error(`Failed to interact with agent ${agentId}`);
    return await res.json();
  },

  async getWorldState(): Promise<BackendWorldDTO> {
    const res = await fetch(`${API_BASE}/api/simulation/world`);
    if (!res.ok) throw new Error('Failed to fetch world state');
    return await res.json();
  },

  async getEvents(limit: number = 30): Promise<BackendEventDTO[]> {
    const res = await fetch(`${API_BASE}/api/simulation/events?limit=${limit}`);
    if (!res.ok) throw new Error('Failed to fetch events');
    return await res.json();
  },

  async startSimulation(): Promise<{ status: string; is_running: boolean }> {
    const res = await fetch(`${API_BASE}/api/simulation/start`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to start simulation');
    return await res.json();
  },

  async pauseSimulation(): Promise<{ status: string; is_running: boolean }> {
    const res = await fetch(`${API_BASE}/api/simulation/pause`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to pause simulation');
    return await res.json();
  },

  async setSpeed(speed: number): Promise<{ status: string; speed: number }> {
    const res = await fetch(`${API_BASE}/api/simulation/speed`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ speed }),
    });
    if (!res.ok) throw new Error('Failed to update simulation speed');
    return await res.json();
  },

  async resetSimulation(): Promise<SaveLoadResponse> {
    const res = await fetch(`${API_BASE}/api/simulation/reset`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to reset simulation');
    return await res.json();
  },

  async saveSimulation(saveName: string = 'quicksave'): Promise<SaveLoadResponse> {
    const res = await fetch(`${API_BASE}/api/simulation/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ save_name: saveName }),
    });
    if (!res.ok) throw new Error('Failed to save simulation state');
    return await res.json();
  },

  async loadSimulation(saveName: string = 'quicksave'): Promise<SaveLoadResponse> {
    const res = await fetch(`${API_BASE}/api/simulation/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ save_name: saveName }),
    });
    if (!res.ok) {
      if (res.status === 404) {
        throw new Error('NOT_FOUND');
      }
      throw new Error(`HTTP_${res.status}`);
    }
    return await res.json();
  },
};
