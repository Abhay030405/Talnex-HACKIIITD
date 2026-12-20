import Link from "next/link";

import { Logo } from "@/components/ui/Logo";
import { ShellNav, type ShellNavItem } from "@/components/ui/ShellNav";
import { SIDE_NAMES, homePath, newPath, type Side } from "@/lib/types";

const NAV: Record<Side, ShellNavItem[]> = {
  recruiter: [
    { href: homePath("recruiter"), label: "Candidates", icon: "users" },
    { href: newPath("recruiter"), label: "New check", icon: "plus" },
  ],
  hackathon: [
    { href: homePath("hackathon"), label: "Events", icon: "calendar" },
    { href: newPath("hackathon"), label: "New event", icon: "plus" },
  ],
};

/** The workspace frame: a sidebar with the side's own pages and a top bar. There is no sign-in. */
export function Shell({ side, children }: { side: Side; children: React.ReactNode }) {
  const other: Side = side === "recruiter" ? "hackathon" : "recruiter";
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="shell__side">
        <Logo href="/" label="TalNex home" />
        <span className="shell__section">{SIDE_NAMES[side]}</span>
        <ShellNav items={NAV[side]} />
        <p className="shell__note">Humans decide. TalNex shows the evidence.</p>
      </aside>

      <div className="shell__body">
        <header className="shell__top">
          <span className="shell__crumb">{SIDE_NAMES[side]} workspace</span>
          <Link href={homePath(other)} className="button button--ghost button--sm">
            Switch to {SIDE_NAMES[other].toLowerCase()}
          </Link>
        </header>
        <main className="shell__main" id="main">
          {children}
        </main>
      </div>
    </div>
  );
}
