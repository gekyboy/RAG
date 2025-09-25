"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ChatControls } from "../components/chat/ChatControls";
import { ChatWindow } from "../components/chat/ChatWindow";
import { SettingsPanel } from "../components/settings/SettingsPanel";
import { UploadPanel } from "../components/uploads/UploadPanel";
import { useChatStream, type Profile, type Scenario } from "../hooks/useChatStream";
import { useConfigStore } from "../store/config";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000/api";

export default function Page() {
  const [input, setInput] = useState("");
  const [profile, setProfile] = useState<Profile>("QUALITY");
  const [scenario, setScenario] = useState<Scenario>("ok"); // mock-only
  const [settingsOpen, setSettingsOpen] = useState(false);

  const { streaming, tokens, finalText, sources, error, tokenCount, ttftMs, tokensPerSec, start, stop } = useChatStream(API_BASE);
  const { config, fetchConfig } = useConfigStore();

  useEffect(() => {
    // Theme minimal toggle via localStorage preference
    const stored = typeof window !== "undefined" ? window.localStorage.getItem("theme") || "" : "";
    if (stored === "dark") document.documentElement.classList.add("dark");
  }, []);

  // Fetch public server config on first load
  useEffect(() => {
    fetchConfig();
  }, [fetchConfig]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "/") {
        e.preventDefault();
        setSettingsOpen((v) => !v);
      }
      if (e.key === "Escape") {
        e.preventDefault();
        stop();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [stop]);

  const startStream = useCallback(async () => {
    if (!input.trim()) return;
    await start(input, { profile, scenario });
  }, [input, profile, scenario, start]);

  const stopStream = useCallback(() => {
    stop();
  }, [stop]);

  const toggleTheme = useCallback(() => {
    const el = document.documentElement;
    const isDark = el.classList.toggle("dark");
    window.localStorage.setItem("theme", isDark ? "dark" : "light");
  }, []);

  const canSend = useMemo(() => !!input.trim() && !streaming, [input, streaming]);

  // Feature gates from server config
  const showProfile = config?.profile_switch ?? true;
  const showScenario = config?.dev_mode_mocks ?? false;
  const uploadsEnabled = config?.enable_uploads_placeholder ?? false;

  return (
    <div className="py-4 space-y-6">
      <ChatControls
        input={input}
        setInput={setInput}
        profile={profile}
        setProfile={setProfile}
        scenario={scenario}
        setScenario={setScenario}
        streaming={streaming}
        canSend={canSend}
        onSend={startStream}
        onStop={stopStream}
        onToggleTheme={toggleTheme}
        onToggleSettings={() => setSettingsOpen((v) => !v)}
        showProfile={showProfile}
        showScenario={showScenario}
      />

      <ChatWindow
        tokens={tokens}
        finalText={finalText}
        error={error}
        sources={sources}
        streaming={streaming}
        tokenCount={tokenCount}
        ttftMs={ttftMs}
        tokensPerSec={tokensPerSec}
      />

      <div className="mt-8">
        {uploadsEnabled ? (
          <UploadPanel apiBase={API_BASE} />
        ) : (
          <p className="text-sm text-muted-foreground">
            Uploads disabled by server configuration.
          </p>
        )}
      </div>

      <SettingsPanel open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}
