import { ArrowRight, ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { getLocale, messages } from "../app/locale";
import { repository, source, workspacePath } from "../lib/catalogue";

export async function InfoPage({ page }: { page: "architecture" | "about" | "privacy" }) {
  const copy = messages[await getLocale()];
  const components = [
    ["Next.js", copy.browserHelp, "frontend/src/features/workspace/use-execution.ts"],
    ["FastAPI", copy.fastapiHelp, "backend/app/api/runs.py"],
    ["LangGraph", copy.langgraphHelp, "backend/app/engine/manager.py"],
    ["PostgreSQL", copy.postgresqlHelp, "backend/app/engine/observation.py"],
    ["MCP", copy.architectureSupport, "backend/app/integrations/support_mcp_server.py"],
    ["OpenAI / SimulationModel", copy.architectureModels, "backend/app/engine/contracts.py"],
  ];
  return (
    <main className="content-width info-page">
      <h1>{copy[page]}</h1>
      {page === "architecture" && <>
        <p>{copy.architectureText}</p>
        <h2>{copy.architectureExecution}</h2>
        <div className="info-grid">
          {components.map(([title, detail, file]) => <section key={title}>
            <h3>{title}</h3><p>{detail}</p>
            <a href={`${source}/${file}`}>{copy.source}<ArrowUpRight size={13} aria-hidden="true" /></a>
          </section>)}
        </div>
        <section className="info-section">
          <h2>{copy.architecturePatterns}</h2>
          <dl className="info-patterns">
            <div><dt>{copy.supportPattern}</dt><dd>{copy.architectureSupport}</dd></div>
            <div><dt>{copy.launchPattern}</dt><dd>{copy.financial_analysisHelp}</dd></div>
            <div><dt>{copy.qualityPattern}</dt><dd>{copy.evaluate_specificationHelp}</dd></div>
            <div><dt>{copy.plannerPattern}</dt><dd>{copy.projectPlanner.supervisorHelp}</dd></div>
          </dl>
        </section>
        <section className="info-section">
          <h2>{copy.architectureAccess}</h2><p>{copy.architectureAccessText}</p>
        </section>
        <Link href={workspacePath} className="button primary">{copy.launch}<ArrowRight size={17} /></Link>
      </>}
      {page === "about" && <>
        <p>{copy.aboutText}</p><p>{copy.aboutAudience}</p>
        <div className="info-actions">
          <Link href="/#scenarios" className="button primary">{copy.explore}<ArrowRight size={17} /></Link>
          <a href="https://github.com/guerraruy" className="button secondary">Ruy Guerra · GitHub<ArrowUpRight size={17} /></a>
          <a href={repository} className="button secondary">{copy.source}<ArrowUpRight size={17} /></a>
        </div>
      </>}
      {page === "privacy" && <>
        <p>{copy.sessionText}</p><p>{copy.preferencesText}</p>
        <section className="info-section"><h2>{copy.retentionTitle}</h2><p>{copy.retentionText}</p></section>
        <section className="info-section"><h2>{copy.accessTitle}</h2><p>{copy.accessPrivacyFields} {copy.accessPrivacy} {copy.accessTelegramRetention}</p></section>
      </>}
    </main>
  );
}
