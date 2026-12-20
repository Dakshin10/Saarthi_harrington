"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// "Today across the family": merged chronological list of today's events from every linked parent.
import Link from "next/link";
import { BookOpen, HeartPulse, ShieldAlert, Smartphone } from "lucide-react";
import { familyTimeline, type EventTag, type ParentEvents } from "@/lib/timeline";
import { clockOf } from "./bits";

const TAG_ICON: Record<EventTag, typeof HeartPulse> = {
  Health: HeartPulse,
  Safety: ShieldAlert,
  Lesson: BookOpen,
  Phone: Smartphone,
};

export function FamilyTimeline({
  perParent,
  now,
  showAllParentId,
}: {
  perParent: readonly ParentEvents[];
  now: Date;
  showAllParentId: string | null;
}) {
  const rows = familyTimeline(perParent, now, 8);
  return (
    <section aria-labelledby="family-timeline-heading" className="mt-8">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="family-timeline-heading" className="font-display text-2xl italic font-normal text-charcoal">
          Today across the family
        </h2>
        {showAllParentId && (
          <Link
            href={`/parent/${encodeURIComponent(showAllParentId)}#history`}
            className="text-xs font-medium text-muted hover:text-charcoal hover:underline"
          >
            Show all
          </Link>
        )}
      </div>

      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-muted">A quiet day across the family so far.</p>
      ) : (
        <ul className="mt-3 divide-y divide-line border-t border-line">
          {rows.map((row) => {
            const Icon = TAG_ICON[row.tag];
            return (
              <li key={`${row.familyId}-${row.event.id}`} className="flex items-center gap-3 py-2.5 text-sm">
                <span className="tnum w-16 shrink-0 text-xs text-muted">{clockOf(row.event.ts)}</span>
                <span className="grid size-6 shrink-0 place-items-center rounded-full border border-line bg-card text-muted" aria-hidden>
                  <Icon className="size-3.5" />
                </span>
                <span className="min-w-0 flex-1 text-charcoal">
                  <strong className="font-medium">{row.elderName}:</strong> {row.words}
                </span>
                <span className="shrink-0 rounded-md border border-line bg-card px-2 py-0.5 text-xs text-muted">
                  {row.tag}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
