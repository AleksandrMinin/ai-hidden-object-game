"use client";

import { ArrowLeft, Flag, RotateCcw, SkipForward, Timer, Trophy, X } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { LinkButton, Panel, SecondaryButton } from "@/components/ui";
import { api, imageUrl } from "@/lib/api";
import type { GameSession, Level, LevelObject } from "@/lib/types";

type Feedback = { x: number; y: number; hit: boolean; id: number };

export default function PlayPage() {
  const params = useParams<{ levelId: string }>();
  const router = useRouter();
  const imageRef = useRef<HTMLImageElement>(null);
  const [level, setLevel] = useState<Level | null>(null);
  const [session, setSession] = useState<GameSession | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmGiveUp, setConfirmGiveUp] = useState(false);
  const [skippedIds, setSkippedIds] = useState<Set<string>>(new Set());

  const objectById = useMemo(
    () => new Map((level?.objects ?? []).map((object) => [object.id, object])),
    [level?.objects]
  );
  const foundTargetIds = useMemo(
    () => (session?.object_order.slice(0, session.current_index) ?? []).filter((id) => !skippedIds.has(id)),
    [session, skippedIds]
  );
  const foundGroupNames = useMemo(
    () => new Set(foundTargetIds.map((id) => objectById.get(id)?.display_name).filter(Boolean)),
    [foundTargetIds, objectById]
  );
  const skippedGroupNames = useMemo(
    () => new Set([...skippedIds].map((id) => objectById.get(id)?.display_name).filter(Boolean)),
    [skippedIds, objectById]
  );
  const sessionObjects = useMemo(
    () => session?.object_order.map((id) => objectById.get(id)).filter((object): object is LevelObject => Boolean(object)) ?? [],
    [objectById, session?.object_order]
  );
  const foundObjects = useMemo(
    () => level?.objects.filter((object) => foundGroupNames.has(object.display_name)) ?? [],
    [foundGroupNames, level?.objects]
  );
  const skippedObjects = useMemo(
    () => level?.objects.filter((object) => skippedGroupNames.has(object.display_name)) ?? [],
    [skippedGroupNames, level?.objects]
  );

  async function start() {
    setBusy(true);
    const created = await api.startSession(params.levelId);
    setSession(created);
    setElapsed(0);
    setBusy(false);
    setFeedback(null);
    setConfirmGiveUp(false);
    setSkippedIds(new Set());
  }

  useEffect(() => {
    api.level(params.levelId).then(setLevel).catch(console.error);
  }, [params.levelId]);

  useEffect(() => {
    if (!level || level.status !== "ready" || session) return;
    start().catch(() => setBusy(false));
  }, [level, session]);

  useEffect(() => {
    if (!session || session.status !== "active") return;
    const timer = window.setInterval(() => {
      const createdAt = session.created_at.endsWith("Z") ? session.created_at : `${session.created_at}Z`;
      setElapsed(Math.max(0, Math.floor((Date.now() - new Date(createdAt).getTime()) / 1000)));
    }, 500);
    return () => window.clearInterval(timer);
  }, [session]);

  async function handleClick(event: React.MouseEvent<HTMLImageElement>) {
    if (!level || !session?.current_object || session.status !== "active") return;
    const rect = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * level.image_width;
    const y = ((event.clientY - rect.top) / rect.height) * level.image_height;
    const result = await api.click(session.id, {
      object_id: session.current_object.id,
      x,
      y,
      time_spent_ms: elapsed * 1000
    });
    setFeedback({
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
      hit: result.hit,
      id: Date.now()
    });
    setSession((prev) =>
      prev
        ? {
            ...prev,
            score: result.score,
            found_count: result.found_count,
            mistakes_count: result.mistakes_count,
            status: result.completed ? "completed" : prev.status,
            current_index: result.hit ? prev.current_index + 1 : prev.current_index,
            current_object: result.next_object
          }
        : prev
    );
    setConfirmGiveUp(false);
  }

  async function skipObject() {
    if (!session?.current_object || session.status !== "active") return;
    const skippedId = session.current_object.id;
    setBusy(true);
    const result = await api.skip(session.id);
    setSkippedIds((current) => new Set([...current, skippedId]));
    setSession((prev) =>
      prev
        ? {
            ...prev,
            score: result.score,
            found_count: result.found_count,
            mistakes_count: result.mistakes_count,
            status: result.completed ? "completed" : prev.status,
            current_index: prev.current_index + 1,
            current_object: result.next_object
          }
        : prev
    );
    setBusy(false);
    setConfirmGiveUp(false);
  }

  async function giveUp() {
    if (!session || session.status !== "active") {
      router.push(`/levels/${params.levelId}`);
      return;
    }
    setBusy(true);
    await api.finish(session.id);
    router.push(`/levels/${params.levelId}`);
  }

  function polygonPoints(object: LevelObject) {
    return object.mask_polygon.map(([x, y]) => `${x},${y}`).join(" ");
  }

  if (!level) {
    return <Panel className="p-6 text-sm text-[#66736d]">Loading game...</Panel>;
  }

  if (level.status !== "ready") {
    return (
      <Panel className="p-6">
        <div className="text-lg font-semibold">Level is not ready yet</div>
        <p className="mt-2 text-sm text-[#66736d]">
          Detection is still running. You can return to the level page and edit objects once processing finishes.
        </p>
        <LinkButton href={`/levels/${level.id}`} className="mt-5">
          <ArrowLeft className="h-4 w-4" />
          Back to level
        </LinkButton>
      </Panel>
    );
  }

  const target = session?.current_object;

  return (
    <div className="space-y-4">
      <Panel className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <div className="text-sm text-[#66736d]">Find</div>
          <div className="text-2xl font-semibold">{target ? target.display_name : "Level complete"}</div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <div className="rounded-md bg-muted px-3 py-2">
            <Timer className="mr-1 inline h-4 w-4" />
            {elapsed}s
          </div>
          <div className="rounded-md bg-muted px-3 py-2">Score {session?.score ?? 0}</div>
          <div className="rounded-md bg-muted px-3 py-2">Mistakes {session?.mistakes_count ?? 0}</div>
          <div className="rounded-md bg-muted px-3 py-2">
            Found {session?.found_count ?? 0}/{session?.object_order.length ?? 0}
          </div>
          {session?.status === "active" && (
            <SecondaryButton disabled={busy} onClick={skipObject} className="bg-white">
              <SkipForward className="h-4 w-4" />
              Skip
            </SecondaryButton>
          )}
          {session?.status === "active" &&
            (confirmGiveUp ? (
              <div className="flex items-center gap-1 rounded-md border border-border bg-white p-1">
                <SecondaryButton disabled={busy} onClick={() => setConfirmGiveUp(false)} className="h-8 px-2">
                  <X className="h-4 w-4" />
                </SecondaryButton>
                <button
                  disabled={busy}
                  onClick={giveUp}
                  className="inline-flex h-8 items-center gap-2 rounded-md bg-[#a33a2d] px-3 text-sm font-medium text-white hover:bg-[#8f3025] disabled:opacity-60"
                >
                  <Flag className="h-4 w-4" />
                  Confirm
                </button>
              </div>
            ) : (
              <SecondaryButton disabled={busy} onClick={() => setConfirmGiveUp(true)} className="bg-white">
                <Flag className="h-4 w-4" />
                Give up
              </SecondaryButton>
            ))}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <Panel className="overflow-hidden bg-white">
          <div className="flex justify-center bg-white">
            <div className="relative w-fit max-w-full">
              <img
                ref={imageRef}
                src={imageUrl(level.image_url)}
                alt={level.title}
                draggable={false}
                className="block max-h-[72vh] max-w-full cursor-crosshair select-none"
                onClick={handleClick}
                onDragStart={(event) => event.preventDefault()}
              />
              {(foundObjects.length > 0 || skippedObjects.length > 0) && (
                <svg
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  viewBox={`0 0 ${level.image_width} ${level.image_height}`}
                  preserveAspectRatio="none"
                >
                  {skippedObjects.map((object) => (
                    <polygon
                      key={`skipped-${object.id}`}
                      points={polygonPoints(object)}
                      className="fill-red-500/20 stroke-red-600"
                      strokeWidth="4"
                    />
                  ))}
                  {foundObjects.map((object) => (
                    <polygon
                      key={`found-${object.id}`}
                      points={polygonPoints(object)}
                      className="fill-emerald-400/20 stroke-emerald-500"
                      strokeWidth="4"
                    />
                  ))}
                </svg>
              )}
              {feedback && (
                <div
                  key={feedback.id}
                  className={`pointer-events-none absolute h-12 w-12 -translate-x-1/2 -translate-y-1/2 rounded-full border-4 ${
                    feedback.hit ? "border-emerald-500 bg-emerald-400/25" : "border-red-500 bg-red-400/20"
                  }`}
                  style={{ left: feedback.x, top: feedback.y }}
                />
              )}
            </div>
          </div>
        </Panel>

        <Panel className="h-fit p-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-semibold">Objects</h2>
            <SecondaryButton disabled={busy} onClick={start} aria-label="Restart">
              <RotateCcw className="h-4 w-4" />
            </SecondaryButton>
          </div>
          <div className="mt-4 space-y-2">
            {sessionObjects.map((object) => (
              <div
                key={object.id}
                className={`rounded-md border border-border p-3 text-sm ${
                  foundGroupNames.has(object.display_name)
                    ? "bg-emerald-50 text-emerald-900"
                    : skippedGroupNames.has(object.display_name)
                      ? "bg-red-50 text-red-900"
                      : "bg-white"
                }`}
              >
                {foundGroupNames.has(object.display_name)
                  ? object.display_name
                  : skippedGroupNames.has(object.display_name)
                    ? `Skipped: ${object.display_name}`
                    : "Hidden target"}
              </div>
            ))}
          </div>
          {session?.status === "completed" && (
            <div className="mt-5 rounded-md bg-emerald-50 p-4 text-emerald-900">
              <div className="flex items-center gap-2 font-semibold">
                <Trophy className="h-4 w-4" />
                Completed
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
                <div className="rounded-md bg-white/70 p-3">
                  <div className="text-emerald-700">Score</div>
                  <div className="text-lg font-semibold">{session.score}</div>
                </div>
                <div className="rounded-md bg-white/70 p-3">
                  <div className="text-emerald-700">Mistakes</div>
                  <div className="text-lg font-semibold">{session.mistakes_count}</div>
                </div>
              </div>
              <div className="mt-4 flex flex-col gap-2">
                <button
                  onClick={start}
                  className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-white hover:bg-[#0d655f]"
                >
                  <RotateCcw className="h-4 w-4" />
                  Play again
                </button>
                <LinkButton href="/dashboard" className="bg-white !text-[#1d2522] hover:bg-muted">
                  <ArrowLeft className="h-4 w-4" />
                  Back to levels
                </LinkButton>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
