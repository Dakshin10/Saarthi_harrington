"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// Everything that happened (#history): live alerts + paged event history with category filters.
import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, ErrorNote, Loading, clockOf, dateOf } from "@/components/bits";
import { api, familyPath } from "@/lib/api";
import { HISTORY_FILTERS, byDay, type HistoryFilter } from "@/lib/history";
import { eventTag } from "@/lib/timeline";
import type { FamilyEvent, Parent } from "@/lib/types";
import { useCaregiverLang } from "@/lib/use-memory";
import { eventWords, historyWords } from "@/lib/words";

const PAGE = 50;
const TONE = { high: "border-l-bad", warn: "border-l-warn", info: "border-l-line" };

export function ParentHistory({ parent, liveEvents }: { parent: Parent; liveEvents: FamilyEvent[] }) {
  const words = historyWords(useCaregiverLang(parent));
  const [paged, setPaged] = useState<FamilyEvent[] | null>(null);
  const [more, setMore] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<HistoryFilter>("all");

  const load = useCallback(
    async (before?: string) => {
      const q = `?limit=${PAGE}${before ? `&before=${encodeURIComponent(before)}` : ""}`;
      try {
        const { events: page } = await api<{ events: FamilyEvent[] }>(parent, familyPath(parent, "events", q));
        setPaged((old) => [...(old ?? []), ...page]);
        setMore(page.length === PAGE);
      } catch (e) {
        setError((e as Error).message);
      }
    },
    [parent],
  );

  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => void load(), [load]);

  const merged = useMemo(() => {
    const byId = new Map<string, FamilyEvent>();
    for (const e of liveEvents) byId.set(e.id, e);
    for (const e of paged ?? []) if (!byId.has(e.id)) byId.set(e.id, e);
    return [...byId.values()].sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts));
  }, [liveEvents, paged]);

  const days = byDay(merged, filter);
  const older = () => {
    const tail = paged?.length ? paged[paged.length - 1] : merged[merged.length - 1];
    if (tail) void load(tail.ts);
  };

  return (
    <section id="history" aria-labelledby="history-heading" className="scroll-mt-24 xl:h-full">
      <Card className="xl:flex xl:h-full xl:flex-col">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="history-heading" className="font-display text-2xl italic font-normal text-charcoal">
            Everything that happened
          </h2>
          <span className="flex items-center gap-1.5 text-xs text-muted">
            <span className="size-2 animate-pulse rounded-full bg-sage motion-reduce:animate-none" aria-hidden />
            Live
          </span>
        </div>
        <p className="mt-1 text-sm text-muted">{words.sub(parent.elderName)}</p>

        <div role="radiogroup" aria-label={words.filterLabel} className="mt-4 flex flex-wrap gap-2">
          {HISTORY_FILTERS.map((f) => (
            <button
              key={f}
              type="button"
              role="radio"
              aria-checked={filter === f}
              onClick={() => setFilter(f)}
              className={`rounded-full px-4 py-1.5 text-sm transition ${
                filter === f ? "bg-terracotta text-white" : "bg-peach text-brown hover:bg-peach-deep"
              }`}
            >
              {words.filters[f]}
            </button>
          ))}
        </div>

        {error && <div className="mt-4"><ErrorNote message={error} /></div>}
        {!paged && !error && liveEvents.length === 0 && <div className="mt-4"><Loading /></div>}
        {(paged || liveEvents.length > 0) && days.length === 0 && (
          <p className="mt-4 text-sm text-muted">{words.empty(parent.elderName)}</p>
        )}

        <div className="mt-4 space-y-5 xl:min-h-0 xl:flex-1 xl:overflow-y-auto xl:pr-2" tabIndex={0} role="region" aria-labelledby="history-heading">
          {days.map((d) => (
            <div key={d.day}>
              <h3 className="text-sm font-semibold text-charcoal">
                {dateOf(d.events[0].ts)}
              </h3>
              <ul className="mt-2 divide-y divide-line">
                {d.events.map((e) => (
                  <li key={e.id} className={`flex items-center gap-3 border-l-2 py-2.5 pl-3 text-sm ${TONE[e.severity] ?? TONE.info}`}>
                    <span className="tnum w-16 shrink-0 text-xs text-muted">{clockOf(e.ts)}</span>
                    <span className="min-w-0 flex-1 text-charcoal">{eventWords(e)}</span>
                    <span className="shrink-0 rounded-md border border-line bg-ivory px-2 py-0.5 text-xs text-muted">
                      {eventTag(e.kind)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        {merged.length > 0 && (
          more ? (
            <button
              type="button"
              onClick={older}
              className="mt-5 self-start rounded-full border border-line bg-card px-5 py-2 text-sm text-charcoal hover:bg-peach"
            >
              {words.older}
            </button>
          ) : (
            <p className="mt-4 text-xs text-muted">{words.noMore}</p>
          )
        )}
      </Card>
    </section>
  );
}
