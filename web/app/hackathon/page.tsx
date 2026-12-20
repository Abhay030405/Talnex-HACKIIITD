import type { Metadata } from "next";

import { BatchList } from "@/components/workspace/BatchList";

export const metadata: Metadata = { title: "Events" };
export const dynamic = "force-dynamic";

export default function HackathonHome() {
  return <BatchList side="hackathon" />;
}
