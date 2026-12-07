// Must be <= the max_length of selected_text in backend/main.py (10,000).
export const MAX_SELECTION_CHARS = 9_000;
export const MODES = ["explain", "summarize", "simplify", "ask"] as const;

export type Mode = (typeof MODES)[number];

export const MODE_LABELS: Record<Mode, string> = {
  explain: "Explain",
  summarize: "Summarize",
  simplify: "Simplify",
  ask: "Ask",
};