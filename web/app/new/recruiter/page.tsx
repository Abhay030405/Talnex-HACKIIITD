import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "New recruiter check" };

export default function NewRecruiterCheck() {
  return <Workspace side="recruiter" />;
}
