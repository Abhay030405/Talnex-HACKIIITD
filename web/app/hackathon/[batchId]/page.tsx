import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "Events" };

export default async function HackathonBatch({ params }: { params: Promise<{ batchId: string }> }) {
  const { batchId } = await params;
  return <Workspace side="hackathon" batchId={batchId} />;
}
