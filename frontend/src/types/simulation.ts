export type ActionType =
  | 'idle'
  | 'move'
  | 'work'
  | 'talk'
  | 'trade'
  | 'help'
  | 'rest';

export interface AgentPersonality {
  id: string;
  name: string;
  occupation: string;
  avatar: string;
  color: string;
  personality: string;
  goals: string;
  conflict: string;
  homeLocation: string;
  workLocation: string;
}

export interface RelationshipInfo {
  name: string;
  occupation: string;
  trust: number;
  friendship: number;
  last_interaction?: string;
}

export interface MemoryItem {
  id: number;
  agent_id: string;
  text: string;
  importance: number;
  event_type: string;
  related_agent?: string | null;
  location?: string;
  day?: number;
  is_promise?: boolean;
  created_at?: string;
  similarity?: number;
}

export interface PromiseItem {
  id: number;
  agent_id: string;
  target_agent_id: string;
  content: string;
  day_made: number;
  deadline_day: number;
  status: 'active' | 'fulfilled' | 'broken' | 'expired';
  created_at?: string;
}

export interface AgentState {
  id: string;
  name: string;
  occupation: string;
  color: string;
  energy: number;
  happiness: number;
  currentAction: ActionType;
  actionDetail: string;
  currentLocation: string;
  x: number;
  y: number;
  inventory: Record<string, number>;
  relationships: Record<string, RelationshipInfo>;
  recentMemories: string[];
}

export interface VillageLocation {
  id: string;
  name: string;
  x: number;
  y: number;
  type: 'farm' | 'shop' | 'square' | 'house' | 'nature' | 'work';
  description: string;
  ownerId?: string;
}

export interface SimulationEvent {
  id: string;
  time: string;
  agentId: string;
  agentName: string;
  type: string;
  description: string;
}

export interface ConversationTurn {
  speaker: string;
  speaker_name: string;
  text: string;
}

export interface ConversationEvent {
  initiator_id: string;
  initiator_name: string;
  receiver_id: string;
  receiver_name: string;
  location: string;
  topic: string;
  dialogue: ConversationTurn[];
  outcome: string;
  trust_delta: number;
  friendship_delta: number;
  relationship: { trust: number; friendship: number; last_interaction?: string };
  time: string;
}

export interface WorldState {
  day: number;
  timeString: string;
  period: 'Morning' | 'Afternoon' | 'Evening' | 'Night';
  weather: 'Sunny' | 'Breezy' | 'Cloudy' | 'Rainy';
  isRunning: boolean;
  speed: number;
}

export interface BackendAgentDTO {
  id: string;
  name: string;
  occupation: string;
  color: string;
  energy: number;
  happiness: number;
  location: string;
  current_action: ActionType;
  action_detail: string;
  inventory: Record<string, number>;
  relationships: Record<string, RelationshipInfo>;
  recent_memories: string[];
}

export interface BackendWorldDTO {
  day: number;
  time_minutes: number;
  weather: 'Sunny' | 'Breezy' | 'Cloudy' | 'Rainy';
  is_running: boolean;
  speed: number;
  timeString?: string;
  period?: 'Morning' | 'Afternoon' | 'Evening' | 'Night';
  isRunning?: boolean;
}

export interface BackendEventDTO {
  id: string | number;
  agent_id: string;
  agent_name: string;
  type: string;
  description: string;
  location?: string;
  time: string;
}

export interface SaveLoadResponse {
  status: string;
  message?: string;
  save_name?: string;
  saved_at?: string;
  restored_at?: string;
  world?: BackendWorldDTO;
  agents?: BackendAgentDTO[];
}
