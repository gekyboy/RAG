"use client";

import * as React from "react";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";

type Profile = "HIGH" | "HIGH Gemma" | "MEDIUM" | "MEDIUM Gemma" | "SMALL" | "SMALL Gemma";
type Scenario = "ok" | "with_sources" | "controlled_error";

export interface ChatControlsProps {
  input: string;
  setInput: (v: string) => void;
  profile: Profile;
  setProfile: (p: Profile) => void;
  scenario: Scenario;
  setScenario: (s: Scenario) => void;
  streaming: boolean;
  canSend: boolean;
  onSend: () => void;
  onStop: () => void;
  onToggleTheme: () => void;
  onToggleSettings?: () => void;
  showProfile?: boolean;
  showScenario?: boolean;
}

export function ChatControls(props: ChatControlsProps) {
  const {
    input,
    setInput,
    profile,
    setProfile,
    scenario,
    setScenario,
    streaming,
    canSend,
    onSend,
    onStop,
    onToggleTheme,
    onToggleSettings,
    showProfile = true,
    showScenario = true,
  } = props;

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey && canSend) {
      e.preventDefault();
      onSend();
    } else if (e.key === "Escape" && streaming) {
      e.preventDefault();
      onStop();
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">RAG Local UI</h1>
        <div className="flex items-center gap-3">
          {showProfile && (
            <div className="flex items-center gap-2">
              <Label htmlFor="profile" className="text-sm">
                Profile
              </Label>
              <select
                id="profile"
                className="border rounded px-2 py-1 bg-white dark:bg-slate-900"
                value={profile}
                onChange={(e) => setProfile(e.target.value as Profile)}
                disabled={streaming}
              >
                <option value="HIGH">HIGH</option>
                <option value="HIGH Gemma">HIGH Gemma</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="MEDIUM Gemma">MEDIUM Gemma</option>
                <option value="SMALL">SMALL</option>
                <option value="SMALL Gemma">SMALL Gemma</option>
              </select>
            </div>
          )}

          {showScenario && (
            <div className="flex items-center gap-2">
              <Label htmlFor="scenario" className="text-sm">
                Mock
              </Label>
              <select
                id="scenario"
                className="border rounded px-2 py-1 bg-white dark:bg-slate-900"
                value={scenario}
                onChange={(e) => setScenario(e.target.value as Scenario)}
                disabled={streaming}
                title="Only used when DEV_MODE_MOCKS=1"
              >
                <option value="ok">ok</option>
                <option value="with_sources">with_sources</option>
                <option value="controlled_error">controlled_error</option>
              </select>
            </div>
          )}

          <Button variant="outline" type="button" onClick={onToggleTheme}>
            Theme
          </Button>
          <Button variant="outline" type="button" onClick={onToggleSettings} title="Open settings">
            Settings
          </Button>
        </div>
      </div>

      <div className="flex gap-2">
        <Input
          className="flex-1"
          placeholder="Type your question..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={streaming}
          aria-label="Your question"
          onKeyDown={onKeyDown}
        />
        <Button onClick={onSend} disabled={!canSend} aria-disabled={!canSend}>
          Send
        </Button>
        <Button variant="secondary" onClick={onStop} disabled={!streaming} aria-disabled={!streaming}>
          Stop
        </Button>
      </div>
    </div>
  );
}
