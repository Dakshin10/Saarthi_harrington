// Navigation items for the family website sidebar (Home, Memory, Settings) plus one entry per parent.
import type { Parent } from "./types";

export type NavHref = "/" | "/memory" | "/settings";

export type NavItem = {
  href: NavHref;
  label: string;
};

export const NAV: readonly NavItem[] = [
  { href: "/", label: "Home" },
  { href: "/memory", label: "Memory" },
  { href: "/settings", label: "Settings" },
];

export type SidebarEntry =
  | { kind: "nav"; href: NavHref; label: string }
  | { kind: "parent"; href: string; label: string; familyId: string };

export function sidebarEntries(parents: readonly Parent[]): SidebarEntry[] {
  return [
    { kind: "nav", href: "/", label: "Home" },
    ...parents.map((p) => ({
      kind: "parent" as const,
      href: `/parent/${encodeURIComponent(p.familyId)}`,
      label: p.elderName,
      familyId: p.familyId,
    })),
    { kind: "nav", href: "/memory", label: "Memory" },
    { kind: "nav", href: "/settings", label: "Settings" },
  ];
}
