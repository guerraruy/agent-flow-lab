import { cookies } from "next/headers";

import en from "../../messages/en.json";
import it from "../../messages/it.json";
import ptBR from "../../messages/pt-BR.json";

export const messages = { en, it, "pt-BR": ptBR };
export const languages = {
  en: "English",
  it: "Italiano",
  "pt-BR": "Português (Brasil)",
} satisfies Record<keyof typeof messages, string>;

export function isLocale(value: unknown): value is keyof typeof messages {
  return typeof value === "string" && Object.hasOwn(messages, value);
}

export async function getLocale() {
  const value = (await cookies()).get("agentflow_locale")?.value;
  return isLocale(value) ? value : "en";
}
