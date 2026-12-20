import { createMDX } from "fumadocs-mdx/next";
import type { NextConfig } from "next";

// The API takes a resume of up to 5 MB plus 1 MB for the rest of the form (backend/internal/http/resume.go).
// Next.js refuses form submits over 1 MB unless told otherwise.
export const FORM_BODY_LIMIT = "6mb";

const config: NextConfig = {
  // Builds one small self-contained folder for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  experimental: { serverActions: { bodySizeLimit: FORM_BODY_LIMIT } },
  // The docs API reference reads the spec copy when its pages are built (lib/docs/openapi.ts).
  outputFileTracingIncludes: { "/docs/**": ["./content/openapi.yaml"] },
  // The old sign-in pages: there is no sign-in any more, so they open the side straight away.
  async redirects() {
    return [
      { source: "/login/recruiter", destination: "/recruiter", permanent: false },
      { source: "/login/organizer", destination: "/organizer", permanent: false },
    ];
  },
};

// The docs section (/docs) is MDX through fumadocs.
export default createMDX()(config);
