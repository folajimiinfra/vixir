export interface SandboxGraphPoint {
  sn: number;
  x: number;
  y: number;
  xFormatted: string;
  yFormatted: string;
  extraCol?: string;
}

export interface SandboxGraphDataset {
  lab: 'physics' | 'chemistry' | 'electronics' | 'engineering';
  returnRoute: string;
  returnLabel: string;
  title: string;
  subtitle: string;
  xLabel: string;
  yLabel: string;
  xUnit: string;
  yUnit: string;
  extraColHeader?: string;
  xMax: number;
  yMax: number;
  formulaNote: string;
  derivedConstantLabel: string;
  derivedConstantValue: string;
  points: SandboxGraphPoint[];
}

const STORAGE_KEY = 'vixir_sandbox_graph_demo';

export function setSandboxGraphDataset(dataset: SandboxGraphDataset | null): void {
  if (typeof window === 'undefined') return;
  try {
    if (!dataset) {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } else {
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(dataset));
    }
  } catch {
    // ignore storage limits
  }
}

export function getSandboxGraphDataset(): SandboxGraphDataset | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as SandboxGraphDataset;
  } catch {
    return null;
  }
}
