import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "Hackathon" };

export default function HackathonPage() {
  return <Workspace side="hackathon" />;
}
