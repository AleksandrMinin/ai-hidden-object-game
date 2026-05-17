"use client";

import { useEffect, useMemo, useState } from "react";
import { ImagePlus, UploadCloud, X } from "lucide-react";
import { useRouter } from "next/navigation";

import { Button, Panel, SecondaryButton } from "@/components/ui";
import { api, getUsername } from "@/lib/api";

export default function NewLevelPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [requestedSegments, setRequestedSegments] = useState(10);
  const [processAllSegments, setProcessAllSegments] = useState(false);
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);

  useEffect(() => {
    if (!getUsername()) router.push("/login");
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview, router]);

  async function submit() {
    if (!file) return;
    setBusy(true);
    const level = await api.createLevel(title || file.name.replace(/\.[^.]+$/, ""), file, {
      requested_segments: requestedSegments,
      process_all_segments: processAllSegments
    });
    router.push(`/levels/${level.id}/edit`);
  }

  function chooseFile(nextFile?: File) {
    if (!nextFile || !nextFile.type.startsWith("image/")) return;
    setFile(nextFile);
    if (!title) {
      setTitle(nextFile.name.replace(/\.[^.]+$/, ""));
    }
  }

  function clearFile() {
    setFile(null);
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Upload level</h1>
        <p className="mt-1 text-sm text-[#66736d]">
          Upload returns immediately. Detection continues in the background.
        </p>
      </div>
      <Panel className="p-5">
        <div className="space-y-4">
          <label className="block text-sm font-medium">Level title</label>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Kitchen table"
            className="h-11 w-full rounded-md border border-border bg-white px-3 outline-none focus:border-primary"
          />
          <div className="grid gap-3 rounded-md border border-border bg-white p-4 sm:grid-cols-[1fr_180px]">
            <div>
              <label className="block text-sm font-medium">Qwen segments</label>
              <div className="mt-2 inline-flex rounded-md border border-border bg-muted p-1">
                <button
                  type="button"
                  onClick={() => setProcessAllSegments(false)}
                  className={`h-9 rounded px-4 text-sm font-medium ${
                    !processAllSegments ? "bg-[#1d2522] text-white" : "text-[#66736d] hover:bg-white"
                  }`}
                >
                  Count
                </button>
                <button
                  type="button"
                  onClick={() => setProcessAllSegments(true)}
                  className={`h-9 rounded px-4 text-sm font-medium ${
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
                disabled={processAllSegments}
                onChange={(event) => setRequestedSegments(Math.max(1, Number(event.target.value) || 1))}
                className="mt-2 h-11 w-full rounded-md border border-border bg-white px-3 outline-none focus:border-primary disabled:bg-muted"
              />
            </div>
          </div>
          <label
            className={`flex min-h-56 cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed p-6 text-center transition ${
              isDragging ? "border-primary bg-emerald-50" : "border-[#aeb8b1] bg-muted"
            }`}
            onDragEnter={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDragOver={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setIsDragging(false);
              chooseFile(event.dataTransfer.files[0]);
            }}
          >
            {preview ? (
              <div className="w-full space-y-4">
                <img src={preview} alt="Preview" className="mx-auto max-h-80 rounded-md object-contain" />
                <div className="flex flex-wrap items-center justify-center gap-2 text-sm text-[#66736d]">
                  <ImagePlus className="h-4 w-4 text-primary" />
                  <span>{file?.name}</span>
                  {file && <span>{(file.size / 1024 / 1024).toFixed(2)} MB</span>}
                </div>
              </div>
            ) : (
              <>
                <UploadCloud className="h-10 w-10 text-primary" />
                <span className="mt-3 font-medium">Drop or choose an image</span>
                <span className="mt-1 text-sm text-[#66736d]">JPG, PNG, WEBP</span>
              </>
            )}
            <input
              type="file"
              accept="image/*"
              className="sr-only"
              onChange={(event) => chooseFile(event.target.files?.[0])}
            />
          </label>
          {file && (
            <div className="flex justify-end">
              <SecondaryButton onClick={clearFile} disabled={busy}>
                <X className="h-4 w-4" />
                Clear image
              </SecondaryButton>
            </div>
          )}
          <Button disabled={!file || busy} onClick={submit} className="w-full">
            {busy ? "Uploading..." : "Create level"}
          </Button>
        </div>
      </Panel>
    </div>
  );
}
