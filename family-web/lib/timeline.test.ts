import { describe, expect, it } from "vitest";
import { dayMarks, eventTag, familyTimeline, pathFraction } from "./timeline";
import { eventWords } from "./words";
import type { FamilyEvent } from "./types";

const NOW = new Date("2026-12-11T10:30:00Z"); // 4:00 PM IST
const ev = (kind: string, iso: string, params: Record<string, unknown> = {}): FamilyEvent => ({
  id: iso,
  ts: iso,
  kind,
  severity: "info",
  summary_key: "x.y",
  params,
});

describe("day path marks", () => {
  it("places today's events by India time and skips other days", () => {
    const marks = dayMarks(
      [],
      [ev("dose_taken", "2026-12-11T02:30:00Z", { label: "BP" }), ev("dose_taken", "2026-12-10T02:30:00Z", { label: "BP" })],
      NOW,
    );
    expect(marks).toEqual([{ min: 480, kind: "taken", label: "Took BP" }]);
  });

  it("adds a due mark only for doses not taken yet, in time order", () => {
    const marks = dayMarks(
      [
        { label: "BP", scheduled_hhmm: "08:00", status: "taken" },
        { label: "Sugar", scheduled_hhmm: "20:00", status: "due" },
      ],
      [ev("scam_flagged", "2026-12-11T06:30:00Z", { source: "sms" })],
      NOW,
    );
    expect(marks.map((m) => m.kind)).toEqual(["scam", "due"]);
  });

  it("clamps positions to the path", () => {
    expect(pathFraction(0)).toBe(0);
    expect(pathFraction(23 * 60 + 30)).toBe(1);
    expect(pathFraction(14 * 60 + 30)).toBe(0.5);
  });
});

describe("event words", () => {
  it("never shows raw text, only closed values", () => {
    expect(eventWords(ev("scam_flagged", "x", { source: "whatsapp" }))).toBe("Stopped a scam in a WhatsApp message");
    expect(eventWords(ev("task_done", "x", { skill_id: "wa.video_call" }))).toBe("Lesson finished: video call");
    expect(eventWords(ev("unknown_kind", "x", { text: "secret" }))).toBe("Something happened");
  });
});

describe("eventTag", () => {
  it("maps event kinds to Health, Safety, Lesson, or Phone without Media", () => {
    expect(eventTag("dose_taken")).toBe("Health");
    expect(eventTag("dose_snoozed")).toBe("Health");
    expect(eventTag("missed_dose")).toBe("Health");
    expect(eventTag("red_flag")).toBe("Health");
    expect(eventTag("scam_flagged")).toBe("Safety");
    expect(eventTag("scam_high")).toBe("Safety");
    expect(eventTag("task_sent")).toBe("Lesson");
    expect(eventTag("task_done")).toBe("Lesson");
    expect(eventTag("skill_learned")).toBe("Lesson");
    expect(eventTag("read_done")).toBe("Phone");
    expect(eventTag("pairing_connected")).toBe("Phone");
    expect(eventTag("consent_changed")).toBe("Phone");
    expect(eventTag("other_unknown")).toBe("Phone");
  });
});

describe("familyTimeline", () => {
  it("merges today's IST events across parents, sorts newest first, drops other days, and limits rows", () => {
    const rows = familyTimeline(
      [
        {
          familyId: "fam_1",
          elderName: "Meena",
          events: [
            ev("dose_taken", "2026-12-11T02:30:00Z", { label: "BP" }),
            ev("read_done", "2026-12-10T10:00:00Z"), // yesterday IST -> excluded
            ev("scam_flagged", "2026-12-11T05:00:00Z", { source: "sms" }),
          ],
        },
        {
          familyId: "fam_2",
          elderName: "Rajan",
          events: [
            ev("task_done", "2026-12-11T04:00:00Z", { skill_id: "wa.video_call" }),
            ev("missed_dose", "2026-12-11T06:00:00Z", { label: "Sugar" }),
          ],
        },
      ],
      NOW,
      3,
    );

    expect(rows.map((r) => ({ elder: r.elderName, tag: r.tag, ts: r.event.ts }))).toEqual([
      { elder: "Rajan", tag: "Health", ts: "2026-12-11T06:00:00Z" },
      { elder: "Meena", tag: "Safety", ts: "2026-12-11T05:00:00Z" },
      { elder: "Rajan", tag: "Lesson", ts: "2026-12-11T04:00:00Z" },
    ]);
  });
});
