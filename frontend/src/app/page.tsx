import {
  ArrowDown, ArrowRight, ArrowUpRight, Boxes, Cpu, Database, GitBranch,
  Headphones, LockKeyhole, Network, Repeat2, Send, Workflow,
} from "lucide-react";
import Link from "next/link";

import { launchId, qualityId, scenarioPath, supportId, workspacePath, type Copy } from "../lib/catalogue";
import { getLocale, messages } from "./locale";

const scenarios = [
  { title: "support", description: "supportText", pattern: "supportPattern", icon: Headphones, tone: "violet", id: supportId },
  { title: "launchTitle", description: "launchText", pattern: "launchPattern", icon: Boxes, tone: "cyan", id: launchId },
  { title: "quality", description: "qualityText", pattern: "qualityPattern", icon: Repeat2, tone: "teal", id: qualityId },
  { title: "planner", description: "plannerText", pattern: "plannerPattern", icon: Network, tone: "amber" },
] as const;

function Illustration({ copy }: { copy: Copy }) {
  return (
    <figure className="hero-figure">
      <div className="figure-top"><span><Workflow size={15} />{copy.topology}</span><span>LANGGRAPH</span></div>
      <div className="signal-map" aria-hidden="true">
        <div className="signal-flow">
          <div className="signal-node request"><Send size={19} /><span>{copy.request}</span></div>
          <div className="signal-wire" />
          <div className="signal-node agent"><Cpu size={21} /><span>{copy.classify}</span></div>
          <div className="signal-wire" />
          <div className="signal-node reply"><GitBranch size={19} /><span>{copy.response}</span></div>
          <div className="signal-branch" />
          <div className="signal-node data"><Database size={18} /><span>PostgreSQL</span></div>
        </div>
      </div>
      <figcaption>{copy.illustration}</figcaption>
    </figure>
  );
}

export default async function Home() {
  const copy = messages[await getLocale()];
  return (
    <main className="home content-width">
      <section className="hero">
        <div className="hero-copy">
          <div className="sim-badge"><span />{copy.simulation}</div>
          <h1>{copy.heroA}<br /><em>{copy.heroB}</em></h1>
          <p>{copy.heroText}</p>
          <div className="hero-actions">
            <Link href={workspacePath} className="button primary">{copy.launch}<ArrowRight size={18} /></Link>
            <a href="#scenarios" className="button secondary">{copy.explore}<ArrowDown size={16} /></a>
          </div>
        </div>
        <Illustration copy={copy} />
      </section>

      <section id="scenarios" className="scenarios">
        <div className="catalogue-heading">
          <div><p className="eyebrow">{copy.catalogue}</p><h2>{copy.scenarios}</h2></div>
          <span className="mode-lock"><LockKeyhole size={15} />{copy.live}</span>
        </div>
        <div className="scenario-grid">
          {scenarios.map(({ title, description, pattern, icon: Icon, tone, ...availability }) => {
            const ready = "id" in availability;
            const body = <>
              <div className="card-top"><span className="tile-icon"><Icon size={22} /></span>
                <span className={ready ? "availability ready" : "availability"}>{ready ? copy.available : copy.upcoming}</span>
              </div>
              <h3>{copy[title]}</h3><p>{copy[description]}</p>
              <div className="card-bottom"><span>{copy[pattern]}</span>{ready && <ArrowUpRight size={17} />}</div>
            </>;
            return ready
              ? <Link className={`scenario-card runnable ${tone}`} key={title} href={scenarioPath(availability.id)}>{body}</Link>
              : <article className={`scenario-card ${tone}`} key={title}>{body}</article>;
          })}
        </div>
      </section>
    </main>
  );
}
