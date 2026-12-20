"use client";

import { usePathname } from "next/navigation";

import { Nav } from "@/components/ui/Nav";
import { Shell } from "@/components/ui/Shell";
import { SiteFooter } from "@/components/ui/SiteFooter";
import { SmoothScroll } from "@/components/ui/SmoothScroll";
import { sideOfPath } from "@/lib/types";

/**
 * Picks the frame from the page address: the recruiter or organizer workspace, or the public pages. There is no
 * sign-in, so the address alone decides. It runs in the browser so it changes as people move between pages.
 */
export function Chrome({ children }: { children: React.ReactNode }) {
  const side = sideOfPath(usePathname() ?? "/");
  if (side) return <Shell role={side}>{children}</Shell>;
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
