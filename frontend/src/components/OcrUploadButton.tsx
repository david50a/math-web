import React, { useRef, useState } from "react";
import { ImagePlus, Loader2 } from "lucide-react";

export interface OcrUploadButtonProps {
  onExtracted: (text: string, meta?: { engine_used?: string; preview?: string }) => void;
  onError?: (message: string) => void;
  mode?: "equation" | "question";
  label?: string;
  title?: string;
  disabled?: boolean;
  isLight?: boolean;
  compact?: boolean;
  className?: string;
}

export default function OcrUploadButton({
  onExtracted,
  onError,
  mode = "equation",
  label = "Upload Image",
  title = "Upload an image to scan math with OCR",
  disabled = false,
  isLight = false,
  compact = false,
  className = "",
}: OcrUploadButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);

  const handleFile = (file: File | null | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = async () => {
      if (typeof reader.result !== "string") return;
      const preview = reader.result;
      setLoading(true);
      try {
        const res = await fetch("/api/ocr", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            imageBase64: preview,
            ...(mode === "question" ? { mode: "question" } : {}),
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || err.error || "Could not extract math from image.");
        }
        const data = await res.json();
        const extracted =
          mode === "question"
            ? data.question || data.equation || ""
            : data.equation || data.question || "";
        const cleaned = String(extracted).trim();
        if (!cleaned) {
          throw new Error("No math expression or text detected in the uploaded image.");
        }
        onExtracted(cleaned, { engine_used: data.engine_used, preview });
      } catch (err: any) {
        onError?.(err?.message || "Image OCR failed.");
      } finally {
        setLoading(false);
      }
    };
    reader.readAsDataURL(file);
  };

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={disabled || loading}
        title={title}
        className={`inline-flex items-center justify-center gap-1.5 rounded-xl border font-semibold transition-all cursor-pointer disabled:opacity-50 shrink-0 ${
          compact ? "px-2.5 py-1.5 text-[11px]" : "px-3.5 py-2.5 text-xs"
        } ${
          isLight
            ? "bg-white hover:bg-slate-50 border-slate-200 text-slate-700 shadow-xs"
            : "bg-white/5 hover:bg-white/15 border-white/15 text-slate-200"
        } ${className}`}
      >
        {loading ? (
          <Loader2 className={`${compact ? "w-3.5 h-3.5" : "w-4 h-4"} animate-spin text-cyan-400`} />
        ) : (
          <ImagePlus className={`${compact ? "w-3.5 h-3.5" : "w-4 h-4"} text-cyan-400`} />
        )}
        <span>{loading ? "Scanning..." : label}</span>
      </button>
    </>
  );
}
