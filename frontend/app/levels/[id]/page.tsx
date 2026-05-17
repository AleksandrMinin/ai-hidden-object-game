"use client";

import { useEffect, useMemo, useState } from "react";
import { Loader2, Play, SlidersHorizontal } from "lucide-react";
import { useParams } from "next/navigation";

import { LinkButton, Panel, StatusBadge } from "@/components/ui";
import { api, imageUrl } from "@/lib/api";
import type { Level } from "@/lib/types";

export default function LevelPage() {
  const params = useParams<{ id: string }>();
  const [level, setLevel] = useState<Level | null>(null);

  async function load() {
    setLevel(await api.level(params.id));
  }

  useEffect(() => {
    load().catch(console.error);
  }, [params.id]);

  useEffect(() => {
    if (level?.status !== "processing") return;
    const timer = window.setInterval(() => {
      load().catch(console.error);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [level?.status, params.id]);

  const activeCount = useMemo(() => level?.objects.filter((object) => object.is_active).length ?? 0, [level]);

  if (!level) {
    return <Panel className="p-6 text-sm text-[#66736d]">Loading level...</Panel>;
  }

  const canPlay = level.status === "ready" && activeCount > 0;

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{level.title}</h1>
          <p className="mt-1 text-sm text-[#66736d]">
            {level.status === "ready"
              ? `${activeCount} playable objects`
              : level.processing_message || "Preparing this level"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={level.status} />
          <LinkButton href={`/levels/${level.id}/edit`} className="border border-[#aeb8b2] bg-white !text-[#1d2522] hover:bg-muted">
            <SlidersHorizontal className="h-4 w-4" />
            Workbench
          </LinkButton>
        </div>
      </div>

      <Panel className="overflow-hidden bg-white">
        <div className="flex justify-center bg-white">
          <img
            src={imageUrl(level.image_url)}
            alt={level.title}
            draggable={false}
            className="block max-h-[72vh] max-w-full select-none object-contain"
            onDragStart={(event) => event.preventDefault()}
          />
        </div>
      </Panel>

      <div className="flex justify-center">
        {canPlay ? (
          <LinkButton href={`/play/${level.id}`} className="h-12 min-w-56 text-base">
            <Play className="h-5 w-5" />
            Play
          </LinkButton>
        ) : (
          <button
            disabled
            className="inline-flex h-12 min-w-56 items-center justify-center gap-2 rounded-md bg-muted px-5 text-base font-medium text-[#66736d]"
          >
            <Loader2 className={`h-5 w-5 ${level.status === "processing" ? "animate-spin" : ""}`} />
            {level.status === "processing" ? "Processing" : "Not playable"}
          </button>
        )}
      </div>
    </div>
  );
}
