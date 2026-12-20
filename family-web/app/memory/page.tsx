"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// Memory: graph view + "What Saarthi keeps" tab on one page.
import dynamic from "next/dynamic";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Card, Loading, PageTitle } from "@/components/bits";
import { ForParent } from "@/components/for-parent";
import { RemembersPanel } from "@/components/memory/remembers-panel";
import { EmptyNote, MemoryGate } from "@/components/memory/states";
import { factLine, KIND_COLORS, KIND_ORDER, kindOf, type GNode, type Graph } from "@/lib/memory";
import type { Parent } from "@/lib/types";
import { useMemoryRoute, useMemoryWords } from "@/lib/use-memory";
import type { MemoryWords } from "@/lib/words";

const GraphCanvas = dynamic(() => import("@/components/memory/graph-canvas"), { ssr: false, loading: () => <Loading /> });

const GRAPH_HEIGHT = 600;

function Legend({ words }: { words: MemoryWords }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      {KIND_ORDER.map((k) => (
        <li key={k} className="flex items-center gap-1.5">
          <span aria-hidden className="inline-block h-3 w-3 rounded-full" style={{ background: KIND_COLORS[k] }} />
          {words.kinds[k] ?? k}
        </li>
      ))}
    </ul>
  );
}

/** The same nodes as buttons: the canvas cannot be reached by keyboard or a screen reader. */
function NodeButtons({ g, picked, onPick }: { g: Graph; picked: GNode | null; onPick: (n: GNode) => void }) {
  return (
    <ul className="flex flex-wrap gap-2">
      {g.nodes
        .filter((n) => n.id !== g.center)
        .map((n) => (
          <li key={n.id}>
            <button
              type="button"
              aria-pressed={picked?.id === n.id}
              onClick={() => onPick(n)}
              className="flex items-center gap-1.5 rounded-2xl border border-line px-3 py-1 text-sm text-charcoal hover:bg-peach/60 aria-pressed:bg-sage-soft"
            >
              <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: KIND_COLORS[kindOf(n.kind)] }} />
              {n.label}
            </button>
          </li>
        ))}
    </ul>
  );
}

function Picked({ node, words }: { node: GNode; words: MemoryWords }) {
  const label = words.kinds[kindOf(node.kind)] ?? node.kind;
  return (
    <Card>
      <p className="text-sm font-medium text-muted">{label}</p>
      <h2 className="mt-1 font-display text-2xl italic font-normal text-charcoal">{node.label}</h2>
      <ul className="mt-3 space-y-2">
        {node.facts.map((f) => (
          <li key={f.id} className="text-charcoal">{factLine(f.text)}</li>
        ))}
      </ul>
    </Card>
  );
}

function MemoryGraph({ parent, words }: { parent: Parent; words: MemoryWords }) {
  const { state } = useMemoryRoute<Graph>(parent, "memory/graph");
  const [picked, setPicked] = useState<GNode | null>(null);
  return (
    <MemoryGate state={state} words={words} name={parent.elderName}>
      {(g) =>
        g.nodes.length <= 1 ? (
          <EmptyNote text={words.empty(parent.elderName)} />
        ) : (
          <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
            <Card className="p-3 sm:p-4">
              <GraphCanvas g={g} height={GRAPH_HEIGHT} centerLabel={parent.elderName} onPick={(n) => setPicked(n.id === g.center ? { ...n, label: parent.elderName } : n)} />
            </Card>
            <div className="space-y-5">
              {picked ? <Picked node={picked} words={words} /> : <Card><p className="text-muted">{words.graphHint}</p></Card>}
              <Card className="space-y-5">
                <Legend words={words} />
                <NodeButtons g={g} picked={picked} onPick={setPicked} />
              </Card>
            </div>
          </div>
        )
      }
    </MemoryGate>
  );
}

function MemoryTabs({ parent }: { parent: Parent }) {
  const params = useSearchParams();
  const router = useRouter();
  const words = useMemoryWords(parent);
  const tab = params.get("tab") === "keeps" ? "keeps" : "graph";

  const pickTab = (next: "graph" | "keeps") => {
    router.replace(next === "keeps" ? "/memory?tab=keeps" : "/memory");
  };

  return (
    <>
      <PageTitle
        title={tab === "keeps" ? words.remembersTitle : words.memoryTitle}
        sub={words.memorySub(parent.elderName)}
      />
      <div role="tablist" aria-label="Memory views" className="mb-6 flex flex-wrap gap-2">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "graph"}
          onClick={() => pickTab("graph")}
          className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
            tab === "graph" ? "bg-terracotta text-white" : "bg-peach text-brown hover:bg-peach-deep"
          }`}
        >
          Memory graph
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "keeps"}
          onClick={() => pickTab("keeps")}
          className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
            tab === "keeps" ? "bg-terracotta text-white" : "bg-peach text-brown hover:bg-peach-deep"
          }`}
        >
          What Saarthi keeps
        </button>
      </div>
      {tab === "keeps" ? <RemembersPanel parent={parent} /> : <MemoryGraph parent={parent} words={words} />}
    </>
  );
}

export default function MemoryPage() {
  return (
    <ForParent>
      {(p) => (
        <Suspense fallback={<div className="mt-10"><Loading /></div>}>
          <MemoryTabs parent={p} />
        </Suspense>
      )}
    </ForParent>
  );
}
