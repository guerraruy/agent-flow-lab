import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import { Footer, Header } from "../components/shell";
import { getLocale, messages } from "./locale";
import { Themes } from "./theme";

export const metadata: Metadata = { title: "AgentFlow Lab" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();

  return (
    <html lang={locale} suppressHydrationWarning>
      <body>
        <Themes>
          <Header copy={messages[locale]} locale={locale} />
          {children}
          <Footer copy={messages[locale]} />
        </Themes>
      </body>
    </html>
  );
}
