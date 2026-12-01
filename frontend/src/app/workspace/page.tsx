import "@xyflow/react/dist/style.css";
import "../../features/workspace/workspace.css";

import { launchId, supportId } from "../../lib/catalogue";
import { Workspace } from "../../features/workspace/workspace";
import { getLocale, messages } from "../locale";

export default async function Page({ searchParams }: { searchParams: Promise<{ scenario?: string }> }) {
  const locale = await getLocale();
  const id = (await searchParams).scenario === launchId ? launchId : supportId;
  return <Workspace key={id} id={id} copy={messages[locale]} locale={locale} />;
}
