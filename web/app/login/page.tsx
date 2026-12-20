import { ArrowRight, BriefcaseBusiness, Trophy, type LucideIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { AuthFrame } from "@/components/ui/AuthFrame";

export const metadata: Metadata = { title: "Check a project" };

const DOORS: { href: string; Icon: LucideIcon; title: string; text: string }[] = [
  {
    href: "/recruiter",
    Icon: BriefcaseBusiness,
    title: "I am a recruiter",
    text: "Turn a resume into a proof report: which projects really work.",
  },
  {
    href: "/organizer",
    Icon: Trophy,
    title: "I run a hackathon",
    text: "Check every submission before judging, with proof behind each score.",
  },
];

// Picks a side of the website. There is no sign-in: both sides open straight away, for everyone.
export default function SideChooserPage() {
  return (
    <AuthFrame back={{ href: "/", label: "Back to home" }}>
      <div className="auth__head">
        <h1 className="auth__title">Who are you?</h1>
        <p className="auth__lead">Pick the side that matches your work. Each has its own workspace.</p>
      </div>

      <div className="doors">
        {DOORS.map((door) => (
          <Link key={door.href} href={door.href} className="door">
            <span className="door__icon">
              <door.Icon size={20} strokeWidth={1.5} aria-hidden="true" />
            </span>
            <span className="door__text">
              <span className="door__title">{door.title}</span>
              <span className="door__sub">{door.text}</span>
            </span>
            <ArrowRight className="door__go" size={18} aria-hidden="true" />
          </Link>
        ))}
      </div>
    </AuthFrame>
  );
}
