// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// Lesson packs (Maga's expert cards) as the website sees them, and small helpers for the page.
import { isLang } from "./types";

// kn, te and ml are optional: packs written before those languages may not carry them yet.
export type Texts = { en: string; ta: string; hi: string; kn?: string; te?: string; ml?: string };
export type PackSummary = { name: string; title: Texts; goal: string; enabled: boolean; uses: number };
export type PackSkill = { id: string; title: Texts; recipe: string | null; tips: { en: string[]; ta: string[]; hi: string[]; kn?: string[]; te?: string[]; ml?: string[] } | null };
export type PackDetail = { name: string; title: Texts; goal: string; skills: PackSkill[]; never: { rule: string }[]; enabled: boolean };
export type Draft = { yaml: string; published: false };

export const MAX_RULES = 8;

/** The text in her family member's language, English when the pack has no text in it. */
export function inLang(t: Texts, lang: string | null | undefined): string {
  return (isLang(lang) && t[lang]) || t.en;
}

/** One never-rule per non-empty line, trimmed, at most MAX_RULES. */
export function ruleLines(text: string): string[] {
  return text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .slice(0, MAX_RULES);
}

export function lessonsAndTips(skills: PackSkill[]): { lessons: PackSkill[]; tips: PackSkill[] } {
  return { lessons: skills.filter((s) => s.recipe), tips: skills.filter((s) => s.tips) };
}
