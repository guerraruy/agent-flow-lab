import type english from "../../messages/en.json";

export type Copy = typeof english;
export function textLabel(copy: Copy, key: string) {
  const value = copy[key as keyof Copy];
  return typeof value === "string" ? value : undefined;
}

export const languageNames = { en: "English", it: "Italiano", "pt-BR": "Português (Brasil)" } as const;
export type Locale = keyof typeof languageNames;

export const workspacePath = "/workspace";
export const supportId = "customer_support";
export const launchId = "product_launch";
export const qualityId = "quality_review";
export const plannerId = "project_planner";
export type WorkflowId = typeof supportId | typeof launchId | typeof qualityId | typeof plannerId;

export function scenarioId(value?: string): WorkflowId {
  return value === launchId || value === qualityId || value === plannerId ? value : supportId;
}

export function scenarioPath(id: WorkflowId) {
  return id === supportId ? workspacePath : `${workspacePath}?scenario=${id}`;
}
export const repository = "https://github.com/guerraruy/agent-flow-lab";
export const source = `${repository}/blob/main`;
