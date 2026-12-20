import Link from "next/link";

import { Logo } from "@/components/ui/Logo";
import { SIDES, SIDE_NAMES, homePath, type Side } from "@/lib/types";

/** The frame of the two-pane pages: a slim top bar, then the whole width for the chat and the projects. There is no sign-in. */
export function FocusShell({ side, children }: { side: Side; children: React.ReactNode }) {
  return (
    <div className="ws-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="ws-shell__top">
        <Logo href="/" label="TalNex home" />
        <nav className="ws-shell__sides" aria-label="Sides">
          {SIDES.map((s) => (
            <Link
              key={s}
              href={homePath(s)}
              className={s === side ? "ws-shell__side ws-shell__side--active" : "ws-shell__side"}
              aria-current={s === side ? "page" : undefined}
            >
              {SIDE_NAMES[s]}
            </Link>
          ))}
        </nav>
      </header>
      <main className="ws-shell__main" id="main">
        {children}
      </main>
    </div>
  );
}
