import type { NextConfig } from "next";

const config: NextConfig = {
  // Builds one small self-contained folder for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  // Old addresses: there is no sign-in, and the organizer side is now the hackathon side.
  async redirects() {
    return [
      { source: "/login/recruiter", destination: "/recruiter", permanent: false },
      { source: "/login/organizer", destination: "/hackathon", permanent: false },
      { source: "/organizer", destination: "/hackathon", permanent: false },
    ];
  },
};

export default config;
