"use client";
// Collapsed "This week" section (#week) on /parent/[id] holding daily letters.
import { useEffect, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { Card, ErrorNote, Loading } from "@/components/bits";
import { api, familyPath } from "@/lib/api";
import type { Letter, Parent } from "@/lib/types";

function longDate(day: string): string {
  return new Date(`${day}T12:00:00+05:30`).toLocaleDateString("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

export function ParentWeek({ parent }: { parent: Parent }) {
  const [open, setOpen] = useState(false);
  const [letters, setLetters] = useState<Letter[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.hash === "#week") {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setOpen(true);
    }
  }, []);

  useEffect(() => {
    if (!open || letters !== null) return;
    const ctl = new AbortController();
    api<{ letters: Letter[] }>(parent, familyPath(parent, "letters"), { signal: ctl.signal })
      .then((r) => setLetters(r.letters))
      .catch((e: Error) => !ctl.signal.aborted && setError(e.message));
    return () => ctl.abort();
  }, [open, letters, parent]);

  return (
    <section id="week" aria-labelledby="week-heading" className="scroll-mt-6">
      <Card>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="flex w-full items-center justify-between gap-3 text-left"
        >
          <span>
            <h2 id="week-heading" className="font-display text-2xl italic font-normal text-charcoal">
              This week
            </h2>
            <span className="mt-0.5 block text-sm text-muted">
              Daily summaries for {parent.elderName}&apos;s finished days
            </span>
          </span>
          {open ? (
            <ChevronDown className="size-5 shrink-0 text-muted" aria-hidden />
          ) : (
            <ChevronRight className="size-5 shrink-0 text-muted" aria-hidden />
          )}
        </button>

        {open && (
          <div className="mt-5 space-y-4 border-t border-line pt-4">
            {error && <ErrorNote message={error} />}
            {!letters && !error && <Loading />}
            {letters && letters.length === 0 && (
              <p className="text-sm text-muted">
                No letters yet. A letter is written for each finished day that had activity.
              </p>
            )}
            {letters && letters.length > 0 && (
              <ul className="space-y-4">
                {letters.map((l) => (
                  <li key={l.day} className="rounded-2xl border border-line bg-ivory p-4">
                    <p className="text-xs font-medium uppercase tracking-wider text-muted">{longDate(l.day)}</p>
                    <p className="mt-1.5 font-display text-xl italic font-normal text-charcoal">{l.summary}</p>
                    {l.learned.length > 0 && (
                      <p className="mt-1.5 text-xs text-muted">Learned: {l.learned.join(", ")}</p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>
    </section>
  );
}
