"use client";
// Shared day state across all paired parents so the sidebar dots and home page stay in sync
// without duplicate API calls. Uses existing family endpoints only.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, familyPath } from "./api";
import { useParents } from "./parents-context";
import type { Brief, Day, FamilyEvent, Nudge, Parent } from "./types";
import type { ParentDay } from "./use-parent-day";

const HISTORY = 200;
const LOADING_DAY: ParentDay = { day: null, brief: null, events: [], nudges: [], error: null, loading: true };

type Ctx = {
  days: Record<string, ParentDay>;
  refresh: (familyId?: string) => void;
};

const FamilyDaysContext = createContext<Ctx>({ days: {}, refresh: () => undefined });

async function fetchOne(parent: Parent, signal: AbortSignal): Promise<{ state: ParentDay; elder?: string }> {
  try {
    const [day, brief, history, nudges] = await Promise.all([
      api<Day>(parent, familyPath(parent, "day"), { signal }),
      api<Brief>(parent, familyPath(parent, "brief"), { signal }),
      api<{ events: FamilyEvent[] }>(parent, familyPath(parent, "events", `?limit=${HISTORY}`), { signal }),
      api<{ nudges: Nudge[] }>(parent, familyPath(parent, "nudges"), { signal }),
    ]);
    return {
      state: { day, brief, events: history.events, nudges: nudges.nudges, error: null, loading: false },
      elder: day.members[0]?.name,
    };
  } catch (e) {
    return {
      state: { day: null, brief: null, events: [], nudges: [], error: (e as Error).message, loading: false },
    };
  }
}

export function FamilyDaysProvider({ children }: { children: ReactNode }) {
  const { ready, parents, rename } = useParents();
  const [days, setDays] = useState<Record<string, ParentDay>>({});
  const [nonce, setNonce] = useState(0);

  const refresh = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!ready) return;
    if (parents.length === 0) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setDays({});
      return;
    }
    const ctl = new AbortController();
    setDays((prev) => {
      const next: Record<string, ParentDay> = {};
      for (const p of parents) next[p.familyId] = prev[p.familyId] ?? LOADING_DAY;
      return next;
    });
    void Promise.all(
      parents.map(async (p) => {
        const res = await fetchOne(p, ctl.signal);
        return { p, res };
      }),
    ).then((results) => {
      if (ctl.signal.aborted) return;
      const next: Record<string, ParentDay> = {};
      for (const { p, res } of results) {
        next[p.familyId] = res.state;
        if (res.elder && res.elder !== p.elderName) rename(p.familyId, res.elder);
      }
      setDays(next);
    });
    return () => ctl.abort();
  }, [ready, parents, rename, nonce]);

  return <FamilyDaysContext.Provider value={{ days, refresh }}>{children}</FamilyDaysContext.Provider>;
}

export function useFamilyDays(): Ctx {
  return useContext(FamilyDaysContext);
}
