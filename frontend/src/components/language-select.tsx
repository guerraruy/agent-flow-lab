"use client";

import { Check, ChevronDown } from "lucide-react";
import Image from "next/image";
import { useEffect, useId, useRef, useState } from "react";

import { setLocale } from "../app/actions";
import { languageNames, type Locale } from "../lib/catalogue";

const flags = { en: "gb", it: "it", "pt-BR": "br" } satisfies Record<Locale, string>;
const codes = Object.keys(flags) as Locale[];

function Flag({ code }: { code: Locale }) {
  return <Image src={`/flags/${flags[code]}.svg`} alt="" width={24} height={16} />;
}

export function LanguageSelect({ locale, label }: { locale: Locale; label: string }) {
  const [open, setOpen] = useState(false);
  const mobile = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && !mobile.current?.contains(event.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  function close() {
    setOpen(false);
    trigger.current?.focus();
  }

  return <>
    <form action={setLocale} className="language-desktop" role="group" aria-label={label}>
      {codes.map((code) => <button key={code} name="locale" value={code}
        lang={code} title={languageNames[code]} aria-label={languageNames[code]}
        aria-pressed={locale === code}>
        <Flag code={code} />
      </button>)}
    </form>
    <div className="language-mobile" ref={mobile} onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }} onKeyDown={(event) => {
      if (event.key === "Escape" && open) {
        event.preventDefault();
        close();
      }
    }}>
      <button type="button" ref={trigger} className="language-trigger"
        title={languageNames[locale]} aria-label={`${label} · ${languageNames[locale]}`}
        aria-expanded={open} aria-controls={listId} onClick={() => setOpen(!open)}>
        <Flag code={locale} /><ChevronDown size={13} aria-hidden="true" />
      </button>
      <form id={listId} hidden={!open} action={async (data) => {
        close();
        await setLocale(data);
      }} className="language-options" role="group" aria-label={label}>
        {codes.map((code) => <button key={code} name="locale" value={code}
          lang={code} title={languageNames[code]} aria-pressed={locale === code}>
          <Flag code={code} /><span>{languageNames[code]}</span>
          {locale === code && <Check size={16} aria-hidden="true" />}
        </button>)}
      </form>
    </div>
  </>;
}
