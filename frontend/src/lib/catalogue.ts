import type english from "../../messages/en.json";

export type Copy = typeof english;
export type Locale = "en" | "it" | "pt-BR";

export const workspacePath = "/workspace";
export const supportId = "customer_support";
export const launchId = "product_launch";
export type WorkflowId = typeof supportId | typeof launchId;

export function scenarioPath(id: WorkflowId) {
  return id === launchId ? `${workspacePath}?scenario=${launchId}` : workspacePath;
}
export const repository = "https://github.com/guerraruy/agent-flow-lab";
export const source = `${repository}/blob/main`;
