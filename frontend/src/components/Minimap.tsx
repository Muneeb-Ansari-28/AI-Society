import React, { useState } from 'react';
import type { AgentState } from '../types/simulation';
import { AGENT_PERSONALITIES } from '../game/personalities';
import { VILLAGE_LOCATIONS } from '../game/VillageLocations';
import { Map, ChevronDown, ChevronUp } from 'lucide-react';

interface MinimapProps {
  agents: AgentState[];
  selectedAgentId: string | null;
  onSelectAgent: (agentId: string) => void;
}

// World bounds in Phaser are 794 x 630 (aspect ratio ~1.26)
const WORLD_WIDTH = 794;
const WORLD_HEIGHT = 630;
const MAP_WIDTH = 176;
const MAP_HEIGHT = 140;

const LANDMARK_META: Record<string, { label: string; icon: string }> = {
  town_square: { label: 'Plaza', icon: '⛲' },
  alex_farm: { label: 'Farm', icon: '🐄' },
  wheat_field: { label: 'Wheat', icon: '🌾' },
  noah_shop: { label: 'Shop', icon: '🪙' },
  mia_bakery: { label: 'Bakery', icon: '🍞' },
  emma_healer: { label: 'Clinic', icon: '🌿' },
  leo_workshop: { label: 'Craft', icon: '🪵' },
  lake_dock: { label: 'Lake', icon: '🚣' },
};

const LANDMARKS = Object.entries(LANDMARK_META)
  .map(([id, meta]) => {
    const loc = VILLAGE_LOCATIONS[id];
    if (!loc) return null;
    return { id, name: meta.label, icon: meta.icon, x: loc.x, y: loc.y };
  })
  .filter((item): item is { id: string; name: string; icon: string; x: number; y: number } => item !== null);

export const Minimap: React.FC<MinimapProps> = ({ agents, selectedAgentId, onSelectAgent }) => {
  const [collapsed, setCollapsed] = useState(false);

  const scaleX = (x: number) => Math.max(8, Math.min(MAP_WIDTH - 8, (x / WORLD_WIDTH) * MAP_WIDTH));
  const scaleY = (y: number) => Math.max(8, Math.min(MAP_HEIGHT - 8, (y / WORLD_HEIGHT) * MAP_HEIGHT));

  return (
    <div className="bg-gray-950/90 backdrop-blur border border-gray-800 rounded-xl overflow-hidden shadow-xl select-none">
      {/* Header */}
      <button
        type="button"
        className="w-full px-2.5 py-1.5 bg-gray-900/80 border-b border-gray-800 flex items-center justify-between cursor-pointer text-left"
        onClick={() => setCollapsed(!collapsed)}
        aria-expanded={!collapsed}
        aria-label="Toggle village radar minimap"
      >
        <span className="text-[11px] font-bold text-gray-300 flex items-center gap-1.5 uppercase tracking-wider">
          <Map size={12} className="text-emerald-400" />
          <span>Village Radar</span>
        </span>
        <span className="text-gray-400 hover:text-white">
          {collapsed ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
        </span>
      </button>

      {!collapsed && (
        <div className="p-2 flex flex-col items-center">
          {/* Radar Screen */}
          <div
            className="relative bg-emerald-950/30 rounded-lg border border-emerald-900/40 overflow-hidden shadow-inner"
            style={{ width: `${MAP_WIDTH}px`, height: `${MAP_HEIGHT}px` }}
          >
            {/* Grid Lines */}
            <div className="absolute inset-0 bg-[linear-gradient(to_right,#064e3b15_1px,transparent_1px),linear-gradient(to_bottom,#064e3b15_1px,transparent_1px)] bg-[size:32px_32px]" />

            {/* Landmarks */}
            {LANDMARKS.map((lm) => (
              <div
                key={lm.id}
                className="absolute transform -translate-x-1/2 -translate-y-1/2 flex flex-col items-center pointer-events-none opacity-65"
                style={{ left: `${scaleX(lm.x)}px`, top: `${scaleY(lm.y)}px` }}
              >
                <span className="text-[10px] leading-none">{lm.icon}</span>
                <span className="text-[7px] text-gray-400 font-mono scale-90 -mt-0.5">{lm.name}</span>
              </div>
            ))}

            {/* Live Villager Blips */}
            {agents.map((ag) => {
              const personality = AGENT_PERSONALITIES[ag.id];
              const isSelected = ag.id === selectedAgentId;
              const posX = scaleX(ag.x);
              const posY = scaleY(ag.y);

              return (
                <div
                  key={ag.id}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectAgent(ag.id);
                  }}
                  className={`absolute transform -translate-x-1/2 -translate-y-1/2 cursor-pointer transition-transform duration-200 z-10 group ${
                    isSelected ? 'scale-125 z-20' : 'hover:scale-125'
                  }`}
                  style={{ left: `${posX}px`, top: `${posY}px` }}
                  title={`${ag.name} (${ag.currentAction})`}
                >
                  {/* Blip dot */}
                  <div
                    className={`w-3.5 h-3.5 rounded-full flex items-center justify-center text-[8px] font-bold shadow-md border ${
                      isSelected ? 'ring-2 ring-white border-transparent' : 'border-black/50'
                    }`}
                    style={{ backgroundColor: personality?.color || '#3b82f6' }}
                  >
                    <span className="text-white drop-shadow">{ag.name[0]}</span>
                  </div>

                  {/* Ping animation for selected */}
                  {isSelected && (
                    <span
                      className="absolute -inset-1 rounded-full animate-ping opacity-60 pointer-events-none"
                      style={{ backgroundColor: personality?.color || '#3b82f6' }}
                    />
                  )}
                </div>
              );
            })}
          </div>

          {/* Legend */}
          <div className="flex items-center justify-between w-full mt-2 text-[9px] text-gray-400 px-0.5">
            <span>{agents.length || 5} Active Villagers</span>
            <span className="text-emerald-400 font-mono">Live Sync</span>
          </div>
        </div>
      )}
    </div>
  );
};
