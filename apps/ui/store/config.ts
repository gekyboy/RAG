"use client";

import { create } from "zustand";

export type PublicConfig = {
  profile_switch: boolean;
  enable_sources_panel: boolean;
  enable_conv_sidebar: boolean;
  dev_mode_mocks: boolean;
  enable_local_telemetry: boolean;
  enable_uploads_placeholder: boolean;
  uploads: {
    maxFiles: number;
    maxPdfSizeBytes: number;
    allowedMimeTypes: string[];
  };
  server: {
    host: string;
    port: number;
    cors: string[];
    baseUrl: string; // e.g. http://127.0.0.1:8000
    apiBase: string; // e.g. /api
  };
};

type ConfigState = {
  config: PublicConfig | null;
  loading: boolean;
  error: string | null;
  fetchConfig: () => Promise<void>;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000/api";

export const useConfigStore = create<ConfigState>((set) => ({
  config: null,
  loading: false,
  error: null,
  fetchConfig: async () => {
    set({ loading: true, error: null });
    try {
      const res = await fetch(`${API_BASE}/config`, { method: "GET" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = (await res.json()) as PublicConfig;
      set({ config: data, loading: false, error: null });
    } catch (e: any) {
      set({ error: String(e?.message || e), loading: false });
    }
  },
}));
