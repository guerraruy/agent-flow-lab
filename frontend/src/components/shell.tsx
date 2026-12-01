import { Aperture, ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { setLocale } from "../app/actions";
import { languages } from "../app/locale";
import { ThemeSelect } from "../app/theme";
import { repository, type Copy, type Locale } from "../lib/catalogue";

export function Header({ copy, locale }: { copy: Copy; locale: Locale }) {
  return (
    <header className="site-header">
      <div className="site-bar">
        <Link href="/" className="brand"><Aperture size={23} />AgentFlow <span>Lab</span></Link>
        <nav className="site-nav">
          <Link href="/#scenarios">{copy.catalogue}</Link>
          <Link href="/architecture">{copy.architecture}</Link>
          <Link href="/about">{copy.about}</Link>
        </nav>
        <div className="preferences">
          <form action={setLocale} className="language" aria-label={copy.language}>
            {Object.entries(languages).map(([code, name]) => (
              <button key={code} name="locale" value={code} lang={code} title={name}
                aria-label={name} aria-pressed={locale === code}>
                {code === "pt-BR" ? "PT" : code.toUpperCase()}
              </button>
            ))}
          </form>
          <ThemeSelect labels={copy} />
        </div>
      </div>
    </header>
  );
}

export function Footer({ copy }: { copy: Copy }) {
  return (
    <footer className="site-footer">
      <span>AgentFlow Lab · Ruy Guerra</span>
      <Link href="/privacy">{copy.privacy}</Link>
      <a href={repository}>GitHub <ArrowUpRight size={14} /></a>
    </footer>
  );
}
