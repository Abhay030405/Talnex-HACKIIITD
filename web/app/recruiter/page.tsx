import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "Recruiter" };

export default function RecruiterPage() {
  return <Workspace side="recruiter" />;
}
