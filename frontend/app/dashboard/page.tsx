"use client";

import { useEffect, useState } from "react";
import { Clock, Play } from "lucide-react";

import { LinkButton, Panel, StatusBadge } from "@/components/ui";
import { api, getUsername, imageUrl } from "@/lib/api";
import type { Level, Stats } from "@/lib/types";

export default function DashboardPage() {
  const [levels, setLevels] = useState<Level[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [username, setUsername] = useState("");

  async function load() {
    setLoading(true);
    const [levelData, statData] = await Promise.all([api.levels(), api.stats()]);
    setLevels(levelData);
    setStats(statData);
    setLoading(false);
  }

  useEffect(() => {
    setUsername(getUsername());
    load().catch(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!levels.some((level) => level.status === "processing")) return;
    const timer = window.setInterval(() => {
      load().catch(console.error);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [levels]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Play levels</h1>
          <p className="mt-1 text-sm text-[#66736d]">
            {username ? `Playing as ${username}` : "Choose a username before playing."}
          </p>
        </div>
        <div className="flex gap-2">
          <LinkButton href="/login" className="border border-[#aeb8b2] bg-white !text-[#1d2522] hover:bg-muted">
            Switch user
          </LinkButton>
          <LinkButton href="/levels">Manage / edit levels</LinkButton>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-4">
        {[
          ["All levels", stats?.levels_count ?? 0],
          ["Playable", stats?.ready_levels_count ?? 0],
          ["Completed", stats?.completed_sessions_count ?? 0],
          ["Score", stats?.total_score ?? 0]
        ].map(([label, value]) => (
          <Panel key={label} className="p-4">
            <div className="text-sm text-[#66736d]">{label}</div>
            <div className="mt-2 text-2xl font-semibold">{value}</div>
          </Panel>
        ))}
      </div>

      {loading ? (
        <Panel className="p-6 text-sm text-[#66736d]">Loading levels...</Panel>
      ) : levels.filter((level) => level.status === "ready").length === 0 ? (
        <Panel className="p-8 text-center">
          <h2 className="text-lg font-semibold">No playable levels yet</h2>
          <p className="mt-2 text-sm text-[#66736d]">Upload or finish processing a level in Manage.</p>
          <LinkButton href="/levels" className="mt-5">Open manage</LinkButton>
        </Panel>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {levels.filter((level) => level.status === "ready").map((level) => (
            <Panel key={level.id} className="overflow-hidden">
              <a href={`/levels/${level.id}`} className="block">
                <div className="image-checker aspect-[4/3] overflow-hidden bg-muted">
                  <img src={imageUrl(level.image_url)} alt={level.title} className="h-full w-full object-cover" />
                </div>
              </a>
              <div className="space-y-4 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="font-semibold">{level.title}</h2>
                    <p className="mt-1 text-sm text-[#66736d]">
                      {level.status === "processing"
                        ? `${level.processing_stage} ${level.processing_progress}%`
                        : `${level.objects.length} objects`}
                    </p>
                  </div>
                  <StatusBadge status={level.status} />
                </div>
                <div className="flex gap-2">
                  {level.status === "ready" ? (
                    <LinkButton href={`/play/${level.id}`} className="flex-1">
                      <Play className="h-4 w-4" />
                      Play
                    </LinkButton>
                  ) : (
                    <button
                      disabled
                      className="inline-flex h-10 flex-1 items-center justify-center gap-2 rounded-md bg-muted px-4 text-sm font-medium text-[#66736d]"
                    >
                      <Clock className="h-4 w-4" />
                      Waiting
                    </button>
                  )}
                </div>
              </div>
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
