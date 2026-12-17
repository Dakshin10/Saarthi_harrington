// Shapes returned by the Saarthi backend's family API (backend/app/api/v1/family.py and
// backend/app/companion/family/router.py). Derived data only: no transcripts, no screen text.

/** Every language the family website speaks. The codes match the backend's. */
export const LANG_CODES = ["en", "ta", "hi", "kn", "te", "ml"] as const;

export type Lang = (typeof LANG_CODES)[number];

export function isLang(x: unknown): x is Lang {
  return typeof x === "string" && (LANG_CODES as readonly string[]).includes(x);
}

/** One parent this browser has paired with. The token is the caregiver token from pairing. */
export type Parent = {
  familyId: string;
  token: string;
  elderName: string;
  caregiverName: string;
};

export type DoseStatus = "due" | "taken" | "skipped" | "snoozed" | "missed";

export type DoseRing = { label: string; scheduled_hhmm: string; status: DoseStatus };

export type Day = {
  family_id: string;
  caregiver_name: string;
  consent_family_status: boolean;
  members: { name: string; age?: number | null; language: string; tasks_completed: number; dose_status: string }[];
  dose_rings: DoseRing[];
  task_outcomes: { category: string; outcome: string; count: number }[];
  safety_alerts: { scam_warnings_blocked: number; sensitive_holds: number };
  pending_poke_label: string | null;
  caregiver_language: Lang;
  caregiver_relation: string | null;
};

export type Brief = { summary: string; learned_week: string; lang: Lang };

export type Severity = "info" | "warn" | "high";

export type FamilyEvent = {
  id: string;
  ts: string;
  kind: string;
  severity: Severity;
  summary_key: string;
  params: Record<string, unknown>;
};

export type Nudge = {
  kind: string;
  severity: Severity;
  text: string;
  evidence: { id: string; kind: string; ts: string }[];
};

export type Letter = { day: string; summary: string; learned: string[] };

export type Member = { id: string; name: string; relation: string | null; you: boolean };

export type Task = {
  task_id: string;
  skill_id: string;
  status: string;
  created_at: string;
  answered_at: string | null;
};

export type Skill = { id: string; title: string };

export type AskAnswer = { verdict: string; answer: string; rows: { id: string; text: string }[] };

export type MedPurpose = "bp" | "sugar" | "thyroid" | "heart" | "pain" | "other";

/** One medicine saved on the parent's phone, as the phone last reported it. */
export type PhoneMedicine = {
  id: string;
  label: string;
  times: string[];
  purpose: MedPurpose | null;
  source: "local" | "family";
  active: boolean;
};

/** Sent from this website; the phone has not collected it yet. */
export type WaitingMedicine = { id: string; label: string; times: string[]; purpose?: MedPurpose };

export type MedicineList = { medicines: PhoneMedicine[]; waiting: WaitingMedicine[]; updated_at: string | null };
