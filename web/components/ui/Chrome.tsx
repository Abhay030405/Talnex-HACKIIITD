"use client";

import { usePathname } from "next/navigation";

import { FocusShell } from "@/components/ui/FocusShell";
import { Nav } from "@/components/ui/Nav";
import { Shell } from "@/components/ui/Shell";
import { SiteFooter } from "@/components/ui/SiteFooter";
import { SmoothScroll } from "@/components/ui/SmoothScroll";
import { homePath, sideOfPath } from "@/lib/types";

/**
 * Picks the frame from the page address: the recruiter or hackathon workspace, or the public pages. There is no
 * sign-in, so the address alone decides. It runs in the browser so it changes as people move between pages.
 */
export function Chrome({ children }: { children: React.ReactNode }) {
  const path = usePathname() ?? "/";
  const side = sideOfPath(path);
  // A side's list page has the sidebar; a new check and an opened upload use the whole width for the two panes.
  if (side) {
    return path === homePath(side) ? <Shell side={side}>{children}</Shell> : <FocusShell side={side}>{children}</FocusShell>;
  }
  return (
    <SmoothScroll>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Nav />
      <main id="main">{children}</main>
      <SiteFooter />
    </SmoothScroll>
  );
}
