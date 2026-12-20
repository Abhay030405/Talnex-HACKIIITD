import type { Metadata } from "next";

import { BatchList } from "@/components/workspace/BatchList";

export const metadata: Metadata = { title: "Candidates" };
export const dynamic = "force-dynamic";

export default function RecruiterHome() {
  return <BatchList side="recruiter" />;
}
