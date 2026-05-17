"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, Eye, EyeOff, Loader2, Play, RefreshCw, Save, StopCircle } from "lucide-react";
import { useParams } from "next/navigation";

import { LinkButton, Panel, SecondaryButton, StatusBadge } from "@/components/ui";
import { api, getUserId, imageUrl } from "@/lib/api";
import type { Level, LevelObject } from "@/lib/types";

type Tab = "progress" | "objects";

const SEGMENT_COLORS = [
  "#e11d48",
  "#2563eb",
  "#16a34a",
  "#f59e0b",
  "#7c3aed",
  "#0891b2",
  "#db2777",
  "#65a30d",
  "#ea580c",
  "#4f46e5",
  "#0f766e",
  "#be123c"
];

function segmentColor(index: number, object: LevelObject, width: number, height: number) {
  const centerX = (object.bbox[0] + object.bbox[2]) / 2;
  const centerY = (object.bbox[1] + object.bbox[3]) / 2;
  const cellX = Math.min(3, Math.floor((centerX / Math.max(1, width)) * 4));
  const cellY = Math.min(2, Math.floor((centerY / Math.max(1, height)) * 3));
  return SEGMENT_COLORS[(index * 5 + cellX * 3 + cellY) % SEGMENT_COLORS.length];
}

function objectCropStyle(object: LevelObject, level: Level) {
  const [x1, y1, x2, y2] = object.bbox;
  const width = Math.max(1, x2 - x1);
  const height = Math.max(1, y2 - y1);
  const scale = Math.min(5, 360 / width, 224 / height);
  const previewWidth = Math.round(width * scale);
  const previewHeight = Math.round(height * scale);

  return {
    width: `${previewWidth}px`,
    height: `${previewHeight}px`,
    maxWidth: "100%",
    maxHeight: "14rem",
    aspectRatio: `${width} / ${height}`,
    backgroundImage: `url(${imageUrl(level.image_url)})`,
    backgroundPosition: `${(x1 / Math.max(1, level.image_width - width)) * 100}% ${(y1 / Math.max(1, level.image_height - height)) * 100}%`,
    backgroundSize: `${(level.image_width / width) * 100}% ${(level.image_height / height) * 100}%`,
    backgroundRepeat: "no-repeat"
  };
}

export default function LevelEditPage() {
  const params = useParams<{ id: string }>();
  const [level, setLevel] = useState<Level | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [draftNames, setDraftNames] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState<string | null>(null);
  const [savingTitle, setSavingTitle] = useState(false);
  const [activeTab, setActiveTab] = useState<Tab>("progress");
  const [requestedSegments, setRequestedSegments] = useState(10);
  const [processAllSegments, setProcessAllSegments] = useState(false);
  const [userId, setUserId] = useState("anonymous");

  async function load() {
    const nextLevel = await api.level(params.id);
    setLevel(nextLevel);
    setTitleDraft((current) => current ?? nextLevel.title);
    if (nextLevel.status === "ready" && nextLevel.objects.length > 0) {
      setActiveTab((current) => (current === "progress" ? "objects" : current));
    }
    setRequestedSegments(nextLevel.requested_segments || 10);
    setProcessAllSegments(nextLevel.process_all_segments);
    setDraftNames((current) => {
      const next = { ...current };
      nextLevel.objects.forEach((object) => {
        if (!(object.id in next)) next[object.id] = object.display_name;
      });
      return next;
    });
  }

  useEffect(() => {
    setUserId(getUserId());
    setTitleDraft(null);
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
  const canManage = level.user_id === userId;
  const progress = Math.max(0, Math.min(100, level.processing_progress || 0));
  const selectedObject = level.objects.find((object) => object.id === selectedId) ?? null;
  const hoveredObject = level.objects.find((object) => object.id === hoveredId) ?? null;
  const currentTitleDraft = titleDraft ?? level.title;
  const levelId = level.id;
  const levelTitle = level.title;

  async function saveLevelTitle() {
    if (!canManage) return;
    const nextTitle = currentTitleDraft.trim();
    if (!nextTitle || nextTitle === levelTitle) return;
    setSavingTitle(true);
    try {
      const updated = await api.patchLevel(levelId, { title: nextTitle });
      setLevel(updated);
      setTitleDraft(updated.title);
    } finally {
      setSavingTitle(false);
    }
  }

  async function toggleObject(object: LevelObject) {
    if (!canManage) return;
    setSavingId(object.id);
    const updated = await api.patchObject(object.id, { is_active: !object.is_active });
    setLevel((current) =>
      current
        ? { ...current, objects: current.objects.map((item) => (item.id === updated.id ? updated : item)) }
        : current
    );
    setSavingId(null);
  }

  async function saveName(object: LevelObject) {
    if (!canManage) return;
    const nextName = (draftNames[object.id] ?? object.display_name).trim();
    if (!nextName || nextName === object.display_name) return;
    setSavingId(object.id);
    const updated = await api.patchObject(object.id, { display_name: nextName });
    setLevel((current) =>
      current
        ? { ...current, objects: current.objects.map((item) => (item.id === updated.id ? updated : item)) }
        : current
    );
    setSavingId(null);
  }

  async function reprocessLevel() {
    if (!canManage) return;
    const nextLevel = await api.processLevel(params.id, {
      requested_segments: requestedSegments,
      process_all_segments: processAllSegments
    });
    setLevel(nextLevel);
    setActiveTab("progress");
  }

  async function stopProcessing() {
    if (!canManage) return;
    const nextLevel = await api.stopLevel(params.id, true);
    setLevel(nextLevel);
    setActiveTab("progress");
  }

  function polygonPoints(object: LevelObject) {
    return object.mask_polygon.map(([x, y]) => `${x},${y}`).join(" ");
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          {canManage ? (
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={currentTitleDraft}
                onChange={(event) => setTitleDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") saveLevelTitle().catch(console.error);
                }}
                className="h-11 min-w-0 flex-1 rounded-md border border-border bg-white px-3 text-xl font-semibold outline-none focus:border-primary sm:max-w-[460px]"
                aria-label="Level title"
              />
              <SecondaryButton
                onClick={saveLevelTitle}
                disabled={savingTitle || !currentTitleDraft.trim() || currentTitleDraft.trim() === level.title}
              >
                <Save className="h-4 w-4" />
                Save title
              </SecondaryButton>
            </div>
          ) : (
            <h1 className="text-2xl font-semibold">{level.title}</h1>
          )}
          <p className="mt-1 text-sm text-[#66736d]">
            {level.image_width} x {level.image_height} · {activeCount}/{level.objects.length} active objects
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={level.status} />
          <button
            disabled={!canManage || level.status === "processing"}
            onClick={reprocessLevel}
            className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-[#1d2522] px-4 text-sm font-medium text-white hover:bg-[#111815] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${level.status === "processing" ? "animate-spin" : ""}`} />
            Reprocess
          </button>
          <LinkButton href={`/levels/${level.id}`} className="border border-[#aeb8b2] bg-white !text-[#1d2522] hover:bg-muted">
            <ArrowLeft className="h-4 w-4" />
            Level
          </LinkButton>
          {canPlay ? (
            <LinkButton href={`/play/${level.id}`}>
              <Play className="h-4 w-4" />
              Play
            </LinkButton>
          ) : (
            <button
              disabled
              className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-muted px-4 text-sm font-medium text-[#66736d]"
            >
              <Loader2 className={`h-4 w-4 ${level.status === "processing" ? "animate-spin" : ""}`} />
              Play
            </button>
          )}
        </div>
      </div>

      <div className="inline-flex rounded-md border border-border bg-white p-1">
        {(["progress", "objects"] as Tab[]).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`h-9 rounded px-4 text-sm font-medium capitalize ${
              activeTab === tab ? "bg-[#1d2522] text-white" : "text-[#66736d] hover:bg-muted"
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === "progress" ? (
        <Panel className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-semibold">Processing progress</h2>
              <p className="mt-1 text-sm text-[#66736d]">{level.processing_message || "Waiting for backend"}</p>
              {!canManage && <p className="mt-1 text-xs text-[#8a5b18]">Only the author can process this level.</p>}
            </div>
            <div className="rounded-md bg-muted px-3 py-2 text-sm font-medium capitalize">{level.processing_stage}</div>
          </div>

          <div className="mt-5 grid gap-3 rounded-md border border-border bg-white p-4 sm:grid-cols-[1fr_180px_auto]">
            <div>
              <label className="block text-sm font-medium">Qwen segments</label>
              <div className="mt-2 inline-flex rounded-md border border-border bg-muted p-1">
                <button
                  type="button"
                  disabled={!canManage || level.status === "processing"}
                  onClick={() => setProcessAllSegments(false)}
                  className={`h-9 rounded px-4 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60 ${
                    !processAllSegments ? "bg-[#1d2522] text-white" : "text-[#66736d] hover:bg-white"
                  }`}
                >
                  Count
                </button>
                <button
                  type="button"
                  disabled={!canManage || level.status === "processing"}
                  onClick={() => setProcessAllSegments(true)}
                  className={`h-9 rounded px-4 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60 ${
                    processAllSegments ? "bg-[#1d2522] text-white" : "text-[#66736d] hover:bg-white"
                  }`}
                >
                  All
                </button>
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium">Count</label>
              <input
                type="number"
                min={1}
                max={250}
                value={requestedSegments}
                disabled={!canManage || processAllSegments || level.status === "processing"}
                onChange={(event) => setRequestedSegments(Math.max(1, Number(event.target.value) || 1))}
                className="mt-2 h-11 w-full rounded-md border border-border bg-white px-3 outline-none focus:border-primary disabled:bg-muted"
              />
            </div>
            <div className="flex items-end">
              {level.status === "processing" ? (
                <button
                  disabled={!canManage || level.processing_stop_requested}
                  onClick={stopProcessing}
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-[#9f2f24] px-4 text-sm font-medium text-white hover:bg-[#84261e] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <StopCircle className="h-4 w-4" />
                  {level.processing_stop_requested ? "Stopping" : "Stop"}
                </button>
              ) : (
                <button
                  disabled={!canManage}
                  onClick={reprocessLevel}
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-[#1d2522] px-4 text-sm font-medium text-white hover:bg-[#111815] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <RefreshCw className="h-4 w-4" />
                  {level.status === "stopped" ? "Continue" : "Run"}
                </button>
              )}
            </div>
          </div>

          <div className="mt-5 h-3 overflow-hidden rounded-full bg-muted">
            <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${progress}%` }} />
          </div>
          <div className="mt-3 flex flex-wrap justify-between gap-2 text-sm text-[#66736d]">
            <span>{progress}%</span>
            <span>
              {level.processing_total > 0
                ? `${level.processing_done}/${level.processing_total} segments`
                : level.status === "processing"
                  ? "Preparing SAM2"
                  : `${level.objects.length} objects`}
            </span>
          </div>
          <div className="mt-5 grid gap-3 md:grid-cols-3">
            <div className="rounded-md bg-muted p-4">
              <div className="text-xs uppercase text-[#66736d]">SAM</div>
              <div className="mt-2 text-lg font-semibold">
                {progress >= 35 ? `${level.processing_total} segments` : level.processing_stage === "sam" ? "Running" : "Waiting"}
              </div>
            </div>
            <div className="rounded-md bg-muted p-4">
              <div className="text-xs uppercase text-[#66736d]">Qwen</div>
              <div className="mt-2 text-lg font-semibold">
                {progress >= 96
                  ? `${level.processing_done} objects`
                  : level.processing_stage === "qwen"
                    ? `${level.processing_done}/${level.processing_total}`
                    : "Waiting"}
              </div>
            </div>
            <div className="rounded-md bg-muted p-4">
              <div className="text-xs uppercase text-[#66736d]">Playable</div>
              <div className="mt-2 text-lg font-semibold">{activeCount}</div>
            </div>
          </div>
        </Panel>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[1fr_420px]">
          <Panel className="overflow-hidden bg-white">
            <div className="flex justify-center bg-white">
              <div className="relative w-fit max-w-full">
                <img
                  src={imageUrl(level.image_url)}
                  alt={level.title}
                  draggable={false}
                  className="block max-h-[78vh] max-w-full select-none"
                  onDragStart={(event) => event.preventDefault()}
                />
                {level.status === "ready" && level.objects.length > 0 && (
                  <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox={`0 0 ${level.image_width} ${level.image_height}`} preserveAspectRatio="none">
                    {level.objects.map((object, index) => {
                      const selected = selectedId === object.id;
                      const hovered = hoveredId === object.id;
                      const color = segmentColor(index, object, level.image_width, level.image_height);
                      return (
                        <g key={object.id}>
                          <polygon points={polygonPoints(object)} fill="none" stroke="#ffffff" strokeOpacity={0.95} strokeWidth={selected ? 11 : hovered ? 9 : 7} />
                          <polygon points={polygonPoints(object)} fill="none" stroke="#000000" strokeOpacity={0.85} strokeWidth={selected ? 7 : hovered ? 5 : 3} />
                          <polygon
                            points={polygonPoints(object)}
                            onClick={() => setSelectedId(object.id)}
                            onMouseEnter={() => setHoveredId(object.id)}
                            onMouseMove={() => setHoveredId(object.id)}
                            onMouseLeave={() => setHoveredId(null)}
                            onPointerEnter={() => setHoveredId(object.id)}
                            onPointerMove={() => setHoveredId(object.id)}
                            onPointerLeave={() => setHoveredId(null)}
                            className="pointer-events-auto cursor-pointer transition"
                            fill={object.is_active ? color : "#dc2626"}
                            fillOpacity={object.is_active ? (selected ? 0.28 : hovered ? 0.2 : 0.08) : 0.46}
                            stroke={object.is_active ? color : "#dc2626"}
                            strokeOpacity={1}
                            strokeWidth={selected ? 3 : hovered ? 2 : 1.5}
                          />
                          {!object.is_active && (
                            <line
                              x1={object.bbox[0]}
                              y1={object.bbox[1]}
                              x2={object.bbox[2]}
                              y2={object.bbox[3]}
                              className="pointer-events-none stroke-white"
                              strokeWidth={5}
                              strokeOpacity={0.9}
                            />
                          )}
                          <text x={object.bbox[0] + 8} y={Math.max(18, object.bbox[1] + 18)} className="pointer-events-none fill-white text-[18px] font-bold [paint-order:stroke] [stroke:#111815] [stroke-width:4px]">
                            {index + 1}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                )}
                {hoveredObject && (
                  <div
                    className="pointer-events-none absolute z-10 max-w-60 rounded-md bg-[#111815] px-3 py-2 text-sm font-medium text-white shadow-soft"
                    style={{
                      left: `${Math.min(94, (hoveredObject.bbox[0] / level.image_width) * 100)}%`,
                      top: `${Math.max(2, (hoveredObject.bbox[1] / level.image_height) * 100)}%`,
                      transform: "translate(8px, -110%)"
                    }}
                  >
                    {hoveredObject.display_name}
                  </div>
                )}
              </div>
            </div>
          </Panel>

          <Panel className="h-fit p-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">Object editor</h2>
                <p className="mt-1 text-xs text-[#66736d]">Hover a segment to see its name. Click a segment to edit it.</p>
                {!canManage && <p className="mt-1 text-xs text-[#8a5b18]">Read-only: this level belongs to another user.</p>}
              </div>
              <div className="rounded-md bg-muted px-2.5 py-1 text-xs font-medium">
                {activeCount}/{level.objects.length}
              </div>
            </div>

            {level.status === "processing" ? (
              <div className="mt-4 rounded-md border border-border bg-muted p-4 text-sm text-[#66736d]">Objects will appear here when processing finishes.</div>
            ) : level.objects.length === 0 ? (
              <div className="mt-4 rounded-md border border-border bg-muted p-4 text-sm text-[#66736d]">No objects detected yet.</div>
            ) : !selectedObject ? (
              <div className="mt-4 rounded-md border border-border bg-muted p-4 text-sm text-[#66736d]">Select any colored segment on the image to rename it or remove it from gameplay.</div>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="overflow-hidden rounded-md border border-border bg-[#111815] p-3">
                  <div
                    className="mx-auto rounded bg-white"
                    style={objectCropStyle(selectedObject, level)}
                    aria-label={`Preview of ${selectedObject.display_name}`}
                  />
                </div>
                <div className="rounded-md border border-border bg-white p-4">
                  <div className="text-xs uppercase text-[#66736d]">Selected object</div>
                  <div className="mt-1 text-lg font-semibold">{selectedObject.display_name}</div>
                  <div className="mt-2 text-xs text-[#66736d]">
                    {selectedObject.label} · confidence {(selectedObject.confidence * 100).toFixed(0)}% · area {(selectedObject.area_ratio * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="block text-sm font-medium">Display name</label>
                  <input
                    value={draftNames[selectedObject.id] ?? selectedObject.display_name}
                    disabled={!canManage}
                    onChange={(event) => setDraftNames((current) => ({ ...current, [selectedObject.id]: event.target.value }))}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") saveName(selectedObject).catch(console.error);
                    }}
                    className="h-11 w-full rounded-md border border-border bg-white px-3 text-sm font-medium outline-none focus:border-primary disabled:bg-muted"
                  />
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <SecondaryButton onClick={() => saveName(selectedObject)} disabled={!canManage || savingId === selectedObject.id} className="w-full">
                    <Save className="h-4 w-4" />
                    Save name
                  </SecondaryButton>
                  <SecondaryButton onClick={() => toggleObject(selectedObject)} disabled={!canManage || savingId === selectedObject.id} className="w-full">
                    {selectedObject.is_active ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    {selectedObject.is_active ? "Disable" : "Enable"}
                  </SecondaryButton>
                </div>
              </div>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
