"use client";

import { VerdictBadge } from "@/components/ui/VerdictBadge";
import type { RunningTest } from "@/lib/types";
import { SIDE_NAMES } from "@/lib/types";
import { fileUrl } from "@/lib/workspace";

/** The test running now (only one runs at a time), with the remote browser's newest frame while there is one. */
export function LiveScreen({ running }: { running: RunningTest }) {
  return (
    <div className="live-screen">
      <div className="live-screen__bar">
        <VerdictBadge kind="testing">Testing now</VerdictBadge>
        <span className="live-screen__name">
          {running.project_name} <span className="meta">({SIDE_NAMES[running.side]})</span>
        </span>
      </div>
      {running.live_key ? (
        // eslint-disable-next-line @next/next/no-img-element -- a frame of the remote browser, served through the API
        <img className="live-screen__frame" src={fileUrl(running.live_key)} alt="The tested site, as the agent sees it" />
      ) : (
        <p className="live-screen__wait">The browser is starting…</p>
      )}
    </div>
  );
}
