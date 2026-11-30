import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import { getLocale } from "./locale";
import { Themes } from "./theme";

export const metadata: Metadata = { title: "AgentFlow Lab" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();

  return (
    <html lang={locale} suppressHydrationWarning>
      <body>
        <Themes>{children}</Themes>
      </body>
    </html>
  );
}
