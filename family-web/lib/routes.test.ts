import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { NAV, sidebarEntries } from "./nav";
import type { Parent } from "./types";

const ROOT = fileURLToPath(new URL("..", import.meta.url));

const REMOVED_ROUTES = [
  "today",
  "medicines",
  "alerts",
  "history",
  "letters",
  "lessons",
  "lessons/packs",
  "ask",
  "remembers",
] as const;

function walkFiles(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) out.push(...walkFiles(full));
    else if (/\.(ts|tsx)$/.test(name)) out.push(full);
  }
  return out;
}

describe("sidebar NAV", () => {
  it("contains only Home, Memory, and Settings", () => {
    expect(NAV.map((item) => ({ href: item.href, label: item.label }))).toEqual([
      { href: "/", label: "Home" },
      { href: "/memory", label: "Memory" },
      { href: "/settings", label: "Settings" },
    ]);
  });

  it("places one entry per linked parent between Home and Memory/Settings", () => {
    const parents: Parent[] = [
      { familyId: "fam_1", token: "t1", elderName: "Meena", caregiverName: "Kavya" },
      { familyId: "fam_2", token: "t2", elderName: "Rajan", caregiverName: "Kavya" },
    ];
    expect(sidebarEntries(parents)).toEqual([
      { kind: "nav", href: "/", label: "Home" },
      { kind: "parent", href: "/parent/fam_1", label: "Meena", familyId: "fam_1" },
      { kind: "parent", href: "/parent/fam_2", label: "Rajan", familyId: "fam_2" },
      { kind: "nav", href: "/memory", label: "Memory" },
      { kind: "nav", href: "/settings", label: "Settings" },
    ]);
  });

  it("is wired into components/shell.tsx", () => {
    const shell = readFileSync(join(ROOT, "components", "shell.tsx"), "utf8");
    expect(shell).toContain("from \"@/lib/nav\"");
    expect(shell).toContain("export { NAV }");
  });
});

describe("removed routes", () => {
  it.each(REMOVED_ROUTES)("keeps app/%s/page.tsx as a client redirect page", (route) => {
    const file = join(ROOT, "app", ...route.split("/"), "page.tsx");
    expect(existsSync(file)).toBe(true);
    const src = readFileSync(file, "utf8");
    expect(src).toContain('"use client"');
    expect(src).toContain("router.replace");
  });
});

describe("UI branding", () => {
  it("never shows Maga in UI code outside attribution comments", () => {
    const uiFiles = [
      ...walkFiles(join(ROOT, "app")),
      ...walkFiles(join(ROOT, "components")),
    ];
    for (const file of uiFiles) {
      const lines = readFileSync(file, "utf8").split(/\r?\n/);
      for (const line of lines) {
        const trimmed = line.trim();
        if (trimmed.startsWith("//")) continue;
        expect(line, `${file} should not show Maga in UI`).not.toMatch(/\bMaga\b/);
      }
    }
  });
});

describe("mobile visual identity", () => {
  it("renders SaarthiWordmark, LeafSprig, and LandscapeFooter in components/shell.tsx", () => {
    const shell = readFileSync(join(ROOT, "components", "shell.tsx"), "utf8");
    expect(shell).toContain("<SaarthiWordmark");
    expect(shell).toContain("<LeafSprig");
    expect(shell).toContain("<LandscapeFooter");
  });

  it("marks all decorative SVGs in components/saarthi-art.tsx as aria-hidden", () => {
    const art = readFileSync(join(ROOT, "components", "saarthi-art.tsx"), "utf8");
    const svgs = art.match(/<svg[\s\S]*?>/g) ?? [];
    expect(svgs.length).toBeGreaterThanOrEqual(3);
    for (const tag of svgs) {
      expect(tag).toContain('aria-hidden="true"');
    }
  });
});
