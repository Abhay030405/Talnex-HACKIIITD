import { Logo } from "@/components/ui/Logo";
import type { Side } from "@/lib/types";

/** The frame of the two-pane pages: a slim top bar with the logo, then the whole width for the chat and the projects. */
export function FocusShell({ children }: { side: Side; children: React.ReactNode }) {
  return (
    <div className="ws-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="ws-shell__top">
        <Logo href="/" label="TalNex home" />
      </header>
      <main className="ws-shell__main" id="main">
        {children}
      </main>
    </div>
  );
}
