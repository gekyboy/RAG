"use client";

import * as React from "react";
import { Button } from "../../components/ui/button";
import { Separator } from "../../components/ui/separator";
import { useSettingsStore } from "../../store/settings";

export interface SettingsPanelProps {
  open: boolean;
  onClose: () => void;
}

export function SettingsPanel({ open, onClose }: SettingsPanelProps) {
  if (!open) return null;

  const showStreamingTokens = useSettingsStore((s) => s.showStreamingTokens);
  const setShowStreamingTokens = useSettingsStore((s) => s.setShowStreamingTokens);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Settings"
      className="fixed inset-0 z-50"
    >
      <div
        className="absolute inset-0 bg-black/40"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="absolute right-0 top-0 h-full w-full max-w-md bg-background border-l shadow-lg">
        <div className="flex items-center justify-between px-4 py-3 border-b">
          <h2 className="text-base font-semibold">Settings</h2>
          <Button variant="outline" onClick={onClose} aria-label="Close settings">
            Close
          </Button>
        </div>

        <div className="p-4 space-y-6">
          <section>
            <h3 className="text-sm font-medium">General</h3>
            <div className="mt-2 flex items-center justify-between">
              <label htmlFor="show-streaming" className="text-sm">
                Mostra streaming token
              </label>
              <input
                id="show-streaming"
                type="checkbox"
                className="h-4 w-4"
                checked={showStreamingTokens}
                onChange={(e) => setShowStreamingTokens(e.target.checked)}
                aria-label="Mostra streaming token"
              />
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              Se disattivato, mostra solo un indicatore compatto (TTFT/tps/tokens) e il risultato finale.
            </p>
          </section>

          <Separator />

          <section>
            <h3 className="text-sm font-medium">Appearance</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Theme toggle is available in the header controls.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
