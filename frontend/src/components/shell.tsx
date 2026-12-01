import { Aperture, ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { ThemeSelect } from "../app/theme";
import { repository, type Copy, type Locale } from "../lib/catalogue";

import { LanguageSelect } from "./language-select";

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
          <LanguageSelect locale={locale} label={copy.language} />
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
