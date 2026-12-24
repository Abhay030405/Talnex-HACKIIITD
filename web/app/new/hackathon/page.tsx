import type { Metadata } from "next";

import { Workspace } from "@/components/workspace/Workspace";

export const metadata: Metadata = { title: "New event" };

// `?link=` comes from the box on the home page: that link starts the list, ready to add.
export default async function NewHackathonCheck({ searchParams }: { searchParams: Promise<{ link?: string | string[] }> }) {
  const { link } = await searchParams;
  const first = (Array.isArray(link) ? link[0] : link)?.trim().slice(0, 500) ?? "";
  return <Workspace side="hackathon" startLines={first} />;
}
