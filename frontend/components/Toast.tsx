"use client";

import { AlertCircle, Check, Info, X } from "lucide-react";
import { cx } from "@/lib/format";

export interface ToastMessage {
  id: number;
  message: string;
  tone?: "success" | "info" | "error";
}

interface ToastProps {
  toast: ToastMessage | null;
  onClose: () => void;
}

export default function Toast({ toast, onClose }: ToastProps) {
  if (!toast) return null;
  const Icon = toast.tone === "error" ? AlertCircle : toast.tone === "success" ? Check : Info;

  return (
    <div className={cx("toast", `toast--${toast.tone || "info"}`)} role="status" aria-live="polite">
      <span className="toast__icon">
        <Icon size={17} />
      </span>
      <span>{toast.message}</span>
      <button type="button" onClick={onClose} aria-label="Dismiss notification">
        <X size={15} />
      </button>
    </div>
  );
}
