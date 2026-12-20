// The one place in the website that reads environment settings (AGENTS.md section 5).
// Values are read when first used, not when the file loads, so `next build` works without any secrets.
// Nothing here reaches the browser.
import "server-only";

function required(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`Missing required setting ${name} (see .env.example)`);
  return value;
}

function optional(name: string): string {
  return process.env[name]?.trim() ?? "";
}

export const env = {
  /** Address the website server uses to reach the TalNex API, for example http://api:8080. */
  get apiBaseUrl(): string {
    const value = required("API_BASE_URL").replace(/\/+$/, "");
    if (!/^https?:\/\/[^\s/]+/.test(value)) throw new Error("API_BASE_URL must start with http:// or https://");
    return value;
  },
  /** Address shown on the contact page. Empty hides it. */
  get contactEmail(): string {
    return optional("CONTACT_EMAIL");
  },
};
