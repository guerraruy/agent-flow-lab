"use client";

import { ThemeProvider, useTheme } from "next-themes";
import { useSyncExternalStore, type ReactNode } from "react";

type ThemeLabels = Record<"theme" | "system" | "light" | "dark", string>;
const defaultTheme = "dark";
const subscribe = () => () => {};

export function Themes({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme={defaultTheme} storageKey="agentflow_theme">
      {children}
    </ThemeProvider>
  );
}

export function ThemeSelect({ labels }: { labels: ThemeLabels }) {
  const mounted = useSyncExternalStore(subscribe, () => true, () => false);
  const { theme, setTheme } = useTheme();

  return (
    <label className="theme">
      {labels.theme}
      <select
        aria-label={labels.theme}
        value={(mounted ? theme : undefined) ?? defaultTheme}
        disabled={!mounted}
        onChange={(event) => setTheme(event.target.value)}
      >
        <option value="system">{labels.system}</option>
        <option value="light">{labels.light}</option>
        <option value="dark">{labels.dark}</option>
      </select>
    </label>
  );
}
