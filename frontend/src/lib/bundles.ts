export interface Bundle {
  kind: "cli" | "skill";
  name: string;
  version: string;
  platform: "macOS" | "Windows" | "all";
  arch: string;
  filename: string;
  url: string;
  bytes: number;
  sha256: string;
}

const catalog = import.meta.glob<Bundle[]>("../generated/bundles.json", {
  eager: true,
  import: "default",
});
export const bundles: Bundle[] = Object.values(catalog).flat();
const files = import.meta.glob<string>("../skills/*/SKILL.md", {
  eager: true,
  query: "?raw",
  import: "default",
});
export const skillSource: Record<string, string> = Object.fromEntries(
  Object.entries(files).map(([file, body]) => [file.split("/").at(-2), body]),
);
