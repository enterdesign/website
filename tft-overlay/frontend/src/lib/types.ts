export type Role = 'carry' | 'core' | 'flex' | 'early';
export type Verdict = 'buy' | 'maybe' | 'skip' | 'sold';

export interface CompUnit { id: string; role: Role; items: string[]; star: number }
export interface Comp {
  id: string; name: string; tier: 'S' | 'A' | 'B' | 'C'; playstyle: string;
  avg_place: number; top4: number; score: number; reasons: string[]; units: CompUnit[];
}
export interface ShopSlot { slot: number; unit: string | null; verdict: Verdict; reason: string; affordable: boolean }
export interface ItemTip { kind: 'craft' | 'hold'; item: string; parts: string[]; unit: string; missing?: string[] }
export interface EconTip { tone: 'info' | 'warn'; text: string }
export interface CatalogUnit { name: string; cost: number | null; icon: string | null }
export interface CatalogItem { name: string; icon: string | null }

export interface Snapshot {
  type: 'snapshot';
  source: 'cdragon' | 'snapshot' | 'demo';
  ingest_connected: boolean;
  match: { in_match: boolean; stage: string; gold: number; level: number; xp: number; xp_max: number; hp: number; streak: number };
  active: string | null;
  recommended: string | null;
  basis: string | null;
  provisional: boolean;
  switch_hint: { to: string; gain: number } | null;
  comps: Comp[];
  shop: ShopSlot[];
  items: ItemTip[];
  econ: EconTip[];
  catalog: { units: Record<string, CatalogUnit>; items: Record<string, CatalogItem> };
}
