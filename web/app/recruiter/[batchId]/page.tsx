import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "Candidates" };

export default async function RecruiterBatch({ params }: { params: Promise<{ batchId: string }> }) {
  const { batchId } = await params;
  return <Workspace side="recruiter" batchId={batchId} />;
}
