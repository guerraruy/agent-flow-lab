import { ArrowRight, ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { getLocale, messages } from "../app/locale";
import { repository, workspacePath } from "../lib/catalogue";

export async function InfoPage({ page }: { page: "architecture" | "about" | "privacy" }) {
  const copy = messages[await getLocale()];
  return (
    <main className="content-width info-page">
      <h1>{copy[page]}</h1>
      {page === "architecture" && <>
        <p>{copy.architectureText}</p>
        <div className="info-grid">
          {[
            ["Next.js", copy.browserHelp],
            ["FastAPI", copy.fastapiHelp],
            ["LangGraph", copy.langgraphHelp],
            [copy.simulation_model, copy.simulation_modelHelp],
            [copy.python_tools, copy.python_toolsHelp],
            ["PostgreSQL", copy.postgresqlHelp],
          ].map(([title, detail]) => <section key={title}><h2>{title}</h2><p>{detail}</p></section>)}
        </div>
        <Link href={workspacePath} className="button primary">{copy.launch}<ArrowRight size={17} /></Link>
      </>}
      {page === "about" && <>
        <p>{copy.aboutText}</p>
        <a href={repository} className="button secondary">{copy.source}<ArrowUpRight size={17} /></a>
      </>}
      {page === "privacy" && <><p>{copy.sessionText}</p><p>{copy.preferencesText}</p><p>{copy.accessPrivacy} {copy.accessTelegramRetention}</p></>}
    </main>
  );
}
