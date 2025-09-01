"use client";

import { create } from "zustand";

type SettingsState = {
  showStreamingTokens: boolean;
  setShowStreamingTokens: (v: boolean) => void;
};

const KEY = "ui_settings_v1";

function loadInitial(): SettingsState {
  try {
    const raw = typeof window !== "undefined" ? window.localStorage.getItem(KEY) : null;
    if (raw) {
      const obj = JSON.parse(raw) as Partial<SettingsState>;
      return {
        showStreamingTokens: obj.showStreamingTokens ?? true,
        setShowStreamingTokens: () => {},
      };
    }
  } catch {}
  return { showStreamingTokens: true, setShowStreamingTokens: () => {} };
}

export const useSettingsStore = create<SettingsState>((set, get) => {
  const init = loadInitial();
  return {
    showStreamingTokens: init.showStreamingTokens,
    setShowStreamingTokens: (v: boolean) => {
      set({ showStreamingTokens: v });
      try {
        const next = { showStreamingTokens: v };
        window.localStorage.setItem(KEY, JSON.stringify(next));
      } catch {}
    },
  };
});
