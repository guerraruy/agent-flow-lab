import "@xyflow/react/dist/style.css";
import "../../features/workspace/workspace.css";

import { scenarioId } from "../../lib/catalogue";
import { Workspace } from "../../features/workspace/workspace";
import { getLocale, messages } from "../locale";

export default async function Page({ searchParams }: { searchParams: Promise<{ scenario?: string }> }) {
  const locale = await getLocale();
  const id = scenarioId((await searchParams).scenario);
  return <Workspace key={id} id={id} copy={messages[locale]} locale={locale} />;
}
