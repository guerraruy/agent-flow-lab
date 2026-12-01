import "@xyflow/react/dist/style.css";
import "../../features/workspace/workspace.css";

import { Workspace } from "../../features/workspace/workspace";
import { getLocale, messages } from "../locale";

export default async function Page() {
  const locale = await getLocale();
  return <Workspace copy={messages[locale]} locale={locale} />;
}
