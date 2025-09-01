"use client";

import * as React from "react";
import { Button } from "../../components/ui/button";
import { Separator } from "../../components/ui/separator";
import { cn } from "../../lib/utils";

type StagedMeta = {
  id: string;
  name: string;
  size: number;
  content_type: string;
  received_at: string;
  path: string;
};

export interface UploadPanelProps {
  apiBase: string;
  maxFiles?: number; // UI guard, defaults align to server (10)
  maxPdfSizeBytes?: number; // UI guard, defaults align to server (25MB)
}

const DEFAULT_MAX_FILES = 10;
const DEFAULT_MAX_PDF_SIZE = 25 * 1024 * 1024;

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

export function UploadPanel({
  apiBase,
  maxFiles = DEFAULT_MAX_FILES,
  maxPdfSizeBytes = DEFAULT_MAX_PDF_SIZE,
}: UploadPanelProps) {
  const [dragActive, setDragActive] = React.useState(false);
  const [files, setFiles] = React.useState<File[]>([]);
  const [errors, setErrors] = React.useState<string[]>([]);
  const [uploading, setUploading] = React.useState(false);
  const [progress, setProgress] = React.useState<number>(0);
  const [staged, setStaged] = React.useState<StagedMeta[]>([]);

  const onFiles = (list: FileList | File[]) => {
    const arr = Array.from(list);
    const nextErrors: string[] = [];

    // Validate count
    if (arr.length + files.length > maxFiles) {
      nextErrors.push(`Too many files selected. Max ${maxFiles}.`);
    }

    const filtered: File[] = [];
    for (const f of arr) {
      if (f.type !== "application/pdf") {
        nextErrors.push(`"${f.name}" is not a PDF (type: ${f.type || "unknown"})`);
        continue;
      }
      if (f.size > maxPdfSizeBytes) {
        nextErrors.push(`"${f.name}" exceeds ${formatBytes(maxPdfSizeBytes)} (got ${formatBytes(f.size)})`);
        continue;
      }
      filtered.push(f);
    }

    setErrors((prev) => [...prev, ...nextErrors]);
    if (filtered.length > 0) {
      setFiles((prev) => [...prev, ...filtered].slice(0, maxFiles));
    }
  };

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer?.files?.length) {
      onFiles(e.dataTransfer.files);
    }
  };

  const onDrag = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const fileInputRef = React.useRef<HTMLInputElement | null>(null);

  const startUpload = React.useCallback(async () => {
    if (files.length === 0) return;
    setUploading(true);
    setProgress(0);
    setErrors([]);

    // Use XHR to track upload progress
    const form = new FormData();
    for (const f of files) {
      form.append("files", f, f.name);
    }

    try {
      const url = `${apiBase}/uploads/stage`;
      const res = await new Promise<Response>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", url);
        xhr.responseType = "text";
        xhr.upload.onprogress = (evt) => {
          if (evt.lengthComputable) {
            const p = Math.round((evt.loaded / evt.total) * 100);
            setProgress(p);
          } else {
            // best-effort
            setProgress((p) => (p < 90 ? p + 1 : p));
          }
        };
        xhr.onload = () => {
          // convert xhr into Response for unified handling
          const blob = new Blob([xhr.responseText || ""], { type: xhr.getResponseHeader("Content-Type") || "application/json" });
          resolve(new Response(blob, { status: xhr.status, statusText: xhr.statusText }));
        };
        xhr.onerror = () => reject(new Error("Network error"));
        xhr.send(form);
      });

      if (!res.ok) {
        const txt = await res.text().catch(() => "");
        if (res.status === 404) {
          setErrors([`Uploads disabled or endpoint not found (HTTP 404). Ensure ENABLE_UPLOADS_PLACEHOLDER=1 on server.`]);
        } else {
          setErrors([`Upload failed: HTTP ${res.status} ${res.statusText} ${txt ? "- " + txt : ""}`]);
        }
        setUploading(false);
        return;
      }

      const data = (await res.json().catch(() => null)) as any;
      const stagedItems = Array.isArray(data?.staged) ? (data.staged as StagedMeta[]) : [];
      setStaged(stagedItems);
      setFiles([]); // clear queue
      setUploading(false);
      setProgress(100);
    } catch (e: any) {
      setErrors([String(e?.message || e || "Upload failed")]);
      setUploading(false);
    }
  }, [files, apiBase]);

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold">Upload PDFs</h2>
      <p className="text-sm text-muted-foreground">
        Drag & drop PDF files here to stage them locally. Limits: up to {maxFiles} files,
        each ≤ {formatBytes(maxPdfSizeBytes)}.
      </p>

      <div
        onDrop={onDrop}
        onDragEnter={onDrag}
        onDragOver={onDrag}
        onDragLeave={onDrag}
        className={cn(
          "relative flex h-32 items-center justify-center rounded-md border border-dashed transition-colors",
          dragActive ? "bg-accent/30" : "bg-transparent"
        )}
        aria-label="Drag and drop PDF files here"
      >
        <div className="text-sm text-muted-foreground">
          Drop files here or{" "}
          <button
            type="button"
            className="underline"
            onClick={() => fileInputRef.current?.click()}
          >
            browse
          </button>
        </div>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf"
          multiple
          className="hidden"
          onChange={(e) => e.target.files && onFiles(e.target.files)}
        />
      </div>

      {files.length > 0 && (
        <div className="space-y-2">
          <div className="text-sm font-medium">Selected files ({files.length})</div>
          <ul className="space-y-1 text-sm">
            {files.map((f, i) => (
              <li key={`${f.name}-${i}`} className="flex items-center justify-between">
                <span className="truncate">{f.name}</span>
                <span className="text-muted-foreground">{formatBytes(f.size)}</span>
              </li>
            ))}
          </ul>
          <div className="flex items-center gap-2">
            <Button onClick={startUpload} disabled={uploading}>Stage</Button>
            {uploading && (
              <div className="text-xs text-muted-foreground" aria-live="polite">
                Uploading... {progress}%
              </div>
            )}
          </div>
        </div>
      )}

      {errors.length > 0 && (
        <div className="space-y-1" role="alert" aria-live="polite">
          {errors.map((e, i) => (
            <p key={i} className="text-sm text-red-600">
              {e}
            </p>
          ))}
        </div>
      )}

      <Separator />

      <section aria-labelledby="staged-heading">
        <h3 id="staged-heading" className="font-medium">Staged</h3>
        <ul className="mt-2 space-y-2">
          {staged.map((s) => (
            <li key={s.id} className="border rounded p-2">
              <div className="text-sm font-medium">{s.name}</div>
              <div className="text-xs text-muted-foreground">
                {formatBytes(s.size)} • {s.content_type} • {new Date(s.received_at).toLocaleString()}
              </div>
              <div className="mt-1 text-xs break-all text-muted-foreground">path: {s.path}</div>
            </li>
          ))}
          {staged.length === 0 && (
            <li className="text-sm text-muted-foreground">No staged files yet.</li>
          )}
        </ul>
      </section>
    </div>
  );
}
