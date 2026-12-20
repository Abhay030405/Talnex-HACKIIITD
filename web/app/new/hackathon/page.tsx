import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "New event" };

export default function NewHackathonCheck() {
  return <Workspace side="hackathon" />;
}
