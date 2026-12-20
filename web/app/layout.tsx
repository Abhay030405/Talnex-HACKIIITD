import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { Metadata } from "next";
import { Archivo } from "next/font/google";

import { Chrome } from "@/components/ui/Chrome";
import { INTRO_GATE, IntroSplash } from "@/components/ui/IntroSplash";

import "./globals.css";

// Condensed Archivo for display type: the stylesheet narrows it with font-stretch, so the width axis is loaded too.
const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-archivo", display: "swap" });

export const metadata: Metadata = {
  title: {
    default: "TalNex: proof of what actually works",
    template: "%s · TalNex",
  },
  description:
    "TalNex opens a project like a real person would and shows what actually works, so organizers and recruiters do not have to check by hand.",
};

/** Workspace pages get their side's frame and everything else the public one; the page address decides (Chrome). */
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${GeistSans.variable} ${GeistMono.variable} ${archivo.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: INTRO_GATE }} />
      </head>
      <body>
        <IntroSplash />
        <Chrome>{children}</Chrome>
      </body>
    </html>
  );
}
