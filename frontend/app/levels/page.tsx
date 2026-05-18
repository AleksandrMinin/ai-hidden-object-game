"use client";

import { useEffect, useState } from "react";
import { Clock, Edit3, Play, Plus, Trash2 } from "lucide-react";

import { LinkButton, Panel, SecondaryButton, StatusBadge } from "@/components/ui";
import { api, getUserId, imageUrl } from "@/lib/api";
import type { Level } from "@/lib/types";

export default function LevelsPage() {
  const [levels, setLevels] = useState<Level[]>([]);
  const [loading, setLoading] = useState(true);
  const [userId, setUserId] = useState("anonymous");
  const [levelToDelete, setLevelToDelete] = useState<Level | null>(null);
  const [deleting, setDeleting] = useState(false);

  async function load() {
    setLoading(true);
    setLevels(await api.levels());
    setLoading(false);
  }

  useEffect(() => {
    setUserId(getUserId());
    load().catch(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!levels.some((level) => level.status === "processing")) return;
    const timer = window.setInterval(() => {
      load().catch(console.error);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [levels]);

  async function removeLevel() {
    if (!levelToDelete) return;
    setDeleting(true);
    try {
      await api.deleteLevel(levelToDelete.id);
      setLevelToDelete(null);
      await load();
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Manage levels</h1>
          <p className="mt-1 text-sm text-[#66736d]">Upload, rename, process, and edit object detections.</p>
        </div>
        <LinkButton href="/levels/new">
          <Plus className="h-4 w-4" />
          New level
        </LinkButton>
      </div>

      {loading ? (
        <Panel className="p-6 text-sm text-[#66736d]">Loading levels...</Panel>
      ) : levels.length === 0 ? (
        <Panel className="p-8 text-center">
          <h2 className="text-lg font-semibold">No levels yet</h2>
          <p className="mt-2 text-sm text-[#66736d]">Start with any image from your Mac.</p>
          <LinkButton href="/levels/new" className="mt-5">
            <Plus className="h-4 w-4" />
            Upload image
          </LinkButton>
        </Panel>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {levels.map((level) => (
            <Panel key={level.id} className="overflow-hidden">
              <a href={`/levels/${level.id}/edit`} className="block">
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
                {level.status === "processing" && (
                  <div className="h-2 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary transition-all"
                      style={{ width: `${Math.max(0, Math.min(100, level.processing_progress))}%` }}
                    />
                  </div>
                )}
                <div className="flex gap-2">
                  <LinkButton
                    href={`/levels/${level.id}/edit`}
                    className="bg-[#1d2522] px-3 text-white hover:bg-[#111815]"
                    aria-label="Edit level"
                  >
                    <Edit3 className="h-4 w-4" />
                    Edit
                  </LinkButton>
                  {level.status === "ready" ? (
                    <LinkButton href={`/play/${level.id}`} className="flex-1">
                      <Play className="h-4 w-4" />
                      Play
                    </LinkButton>
                  ) : level.status === "processing" ? (
                    <button
                      disabled
                      className="inline-flex h-10 flex-1 items-center justify-center gap-2 rounded-md bg-muted px-4 text-sm font-medium text-[#66736d]"
                    >
                      <Clock className="h-4 w-4" />
                      Waiting
                    </button>
                  ) : (
                    <LinkButton href={`/levels/${level.id}/edit`} className="flex-1 bg-[#1d2522] hover:bg-[#111815]">
                      Continue
                    </LinkButton>
                  )}
                  {level.user_id === userId && (
                    <SecondaryButton onClick={() => setLevelToDelete(level)} aria-label="Delete level">
                      <Trash2 className="h-4 w-4" />
                    </SecondaryButton>
                  )}
                </div>
              </div>
            </Panel>
          ))}
        </div>
      )}

      {levelToDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4">
          <div className="w-full max-w-md rounded-lg border border-border bg-white p-5 shadow-soft">
            <h2 className="text-lg font-semibold">Delete level?</h2>
            <p className="mt-2 text-sm text-[#66736d]">
              This will remove "{levelToDelete.title}" and all detected objects for this level.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <SecondaryButton onClick={() => setLevelToDelete(null)} disabled={deleting}>
                Cancel
              </SecondaryButton>
              <button
                type="button"
                onClick={removeLevel}
                disabled={deleting}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-red-600 px-4 text-sm font-medium text-white transition hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Trash2 className="h-4 w-4" />
                {deleting ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
