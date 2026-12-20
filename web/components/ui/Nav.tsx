import Link from "next/link";

import { ButtonLink } from "@/components/ui/Button";
import { Logo } from "@/components/ui/Logo";

/** The top bar on public pages. The workspace pages have their own navigation. */
export function Nav() {
  return (
    <header className="site-nav">
      <div className="wrap site-nav__inner">
        <Logo />
        <nav className="site-nav__links" aria-label="Main">
          <a className="site-nav__link" href="/#how">
            How it works
          </a>
          <Link className="site-nav__link" href="/about">
            About
          </Link>
          <Link className="site-nav__link" href="/docs">
            Docs
          </Link>
          <ButtonLink href="/login" variant="primary">
            Check Project
          </ButtonLink>
        </nav>
      </div>
    </header>
  );
}
