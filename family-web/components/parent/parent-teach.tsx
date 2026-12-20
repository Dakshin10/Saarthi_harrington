"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// Teach section (#teach): send a lesson, sent lesson statuses, and lesson packs + pack maker.
import { useCallback, useEffect, useState } from "react";
import { Card, ErrorNote, Loading, SectionTitle, clockOf, dateOf } from "@/components/bits";
import { PackMaker } from "@/components/packs/maker";
import { PackRow } from "@/components/packs/pack-row";
import { api, familyPath } from "@/lib/api";
import type { PackSummary } from "@/lib/packs";
import type { Parent, Skill, Task } from "@/lib/types";
import { useCaregiverLang } from "@/lib/use-memory";
import { packWords } from "@/lib/words";

const STATUS: Record<string, string> = {
  sent: "Waiting for a yes",
  accepted: "Learning now",
  declined: "Said not now",
  stopped: "Stopped partway",
  done: "Finished",
  expired: "No answer in 2 hours",
};

export function ParentTeach({ parent }: { parent: Parent }) {
  const lang = useCaregiverLang(parent);
  const words = packWords(lang);
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [packs, setPacks] = useState<PackSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const fetchTasks = useCallback(async () => {
    const t = await api<{ tasks: Task[] }>(parent, familyPath(parent, "tasks"));
    setTasks(t.tasks);
  }, [parent]);

  useEffect(() => {
    const ctl = new AbortController();
    const q = lang ? `?lang=${lang}` : "";
    Promise.all([
      api<{ skills: Skill[] }>(parent, familyPath(parent, "skills", q), { signal: ctl.signal }),
      api<{ tasks: Task[] }>(parent, familyPath(parent, "tasks"), { signal: ctl.signal }),
      api<{ experts: PackSummary[] }>(parent, familyPath(parent, "experts"), { signal: ctl.signal }),
    ])
      .then(([s, t, p]) => {
        setSkills(s.skills);
        setTasks(t.tasks);
        setPacks(p.experts);
      })
      .catch((e: unknown) => {
        if (!ctl.signal.aborted) setError(e instanceof Error ? e.message : "Something went wrong.");
      });
    return () => ctl.abort();
  }, [parent, lang]);

  const send = async (skill: Skill) => {
    setNote(null);
    try {
      await api(parent, familyPath(parent, "tasks"), { method: "POST", body: { skill_id: skill.id } });
      setNote(`Sent. ${parent.elderName} will be asked "${skill.title}?" and chooses yes or no.`);
      await fetchTasks();
    } catch (e) {
      setNote((e as Error).message);
    }
  };

  const title = (id: string) => skills?.find((s) => s.id === id)?.title ?? id;

  return (
    <section id="teach" aria-labelledby="teach-heading" className="space-y-4 pt-4 scroll-mt-20">
      <h2 id="teach-heading" className="font-display text-3xl italic font-normal text-charcoal">
        Teach {parent.elderName}
      </h2>

      {error && <ErrorNote message={error} />}
      {!skills && !error && <Loading />}

      {skills && (
        <>
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
            <Card>
              <SectionTitle>Send a lesson</SectionTitle>
              <p className="mt-1 text-sm text-muted">
                Saarthi asks first. Nothing starts unless {parent.elderName} says yes, and every tap is theirs.
              </p>
              <ul className="mt-4 grid gap-2 sm:grid-cols-2 2xl:grid-cols-3">
                {skills.map((s) => (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => void send(s)}
                      className="w-full rounded-2xl bg-ivory px-4 py-3 text-left text-sm text-charcoal ring-1 ring-line hover:bg-peach"
                    >
                      {s.title}
                    </button>
                  </li>
                ))}
              </ul>
              {note && <p role="status" className="mt-4 text-sm text-sage">{note}</p>}
            </Card>

            <Card>
              <SectionTitle>Sent lessons</SectionTitle>
              {tasks.length === 0 ? (
                <p className="mt-3 text-sm text-muted">None yet.</p>
              ) : (
                <ul className="mt-3 divide-y divide-line">
                  {tasks.map((t) => (
                    <li key={t.task_id} className="py-2.5">
                      <p className="text-sm text-charcoal">{title(t.skill_id)}</p>
                      <p className="text-xs text-muted">
                        {STATUS[t.status] ?? t.status} · {dateOf(t.created_at)}, {clockOf(t.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <div className="space-y-4">
            <SectionTitle>{words.title}</SectionTitle>
            <p className="text-sm text-muted">{words.intro(parent.elderName)}</p>
            {packs && packs.length === 0 && <p className="text-sm text-muted">{words.empty}</p>}
            {packs && packs.length > 0 && (
              <div className="grid items-start gap-4 lg:grid-cols-2 lg:[&>*:last-child:nth-child(odd)]:col-span-2">
                {packs.map((p) => <PackRow key={p.name} parent={parent} pack={p} lang={lang} words={words} />)}
              </div>
            )}
            <PackMaker parent={parent} skills={skills} words={words} />
          </div>
        </>
      )}
    </section>
  );
}
