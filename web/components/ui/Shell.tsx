import Link from "next/link";

import { ShellFrame } from "@/components/ui/ShellFrame";
import { Logo } from "@/components/ui/Logo";
import { ShellNav, type ShellNavItem } from "@/components/ui/ShellNav";
import { ROLE_NAMES, homePath, type Role } from "@/lib/types";

const NAV: Record<Role, ShellNavItem[]> = {
  recruiter: [
    { href: "/recruiter", label: "Candidates", icon: "users", also: ["/candidates"] },
    { href: "/new/recruiter", label: "New check", icon: "plus" },
    { href: "/docs", label: "Docs", icon: "docs" },
  ],
  organizer: [
    { href: "/organizer", label: "Events", icon: "calendar", also: ["/events"] },
    { href: "/new/hackathon", label: "New event", icon: "plus" },
    { href: "/docs", label: "Docs", icon: "docs" },
  ],
};

/** The workspace frame: a sidebar with the side's own pages and a top bar. There is no sign-in. */
export function Shell({ role, children }: { role: Role; children: React.ReactNode }) {
  return (
    <ShellFrame>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="shell__side">
        <Logo href={homePath(role)} label="TalNex workspace home" />
        <span className="shell__section">{ROLE_NAMES[role]}</span>
        <ShellNav items={NAV[role]} />
        <p className="shell__note">Humans decide. TalNex shows the evidence.</p>
      </aside>

      <div className="shell__body">
        <header className="shell__top">
          <span className="shell__crumb">{ROLE_NAMES[role]} workspace</span>
          <Link href={homePath(role === "recruiter" ? "organizer" : "recruiter")} className="button button--ghost button--sm">
            Switch to {role === "recruiter" ? ROLE_NAMES.organizer.toLowerCase() : ROLE_NAMES.recruiter.toLowerCase()}
          </Link>
        </header>
        <main className="shell__main" id="main">
          {children}
        </main>
      </div>
    </ShellFrame>
  );
}
