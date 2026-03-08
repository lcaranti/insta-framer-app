"use client"

import { Loader2, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"

interface ActionBarProps {
  uploadedCount: number
  isProcessing: boolean
  onAnalyze: () => void
  onClearAll: () => void
}

export function ActionBar({ uploadedCount, isProcessing, onAnalyze, onClearAll }: ActionBarProps) {
  if (uploadedCount === 0) return null

  return (
    <div className="relative flex items-center justify-between px-5 py-3 glass-heavy shadow-[0_-1px_0_rgba(0,0,0,0.03),0_-4px_16px_rgba(0,0,0,0.02)]">
      <div className="h-px absolute top-0 left-0 right-0 bg-foreground/[0.03]" />

      <Button
        variant="ghost"
        size="sm"
        onClick={onClearAll}
        disabled={isProcessing}
        className="h-8 gap-1.5 rounded-full px-3 text-[12px] text-muted-foreground hover:text-destructive"
      >
        <Trash2 className="h-3 w-3" />
        Clear
      </Button>

      <button
        onClick={onAnalyze}
        disabled={isProcessing || uploadedCount === 0}
        className="
          relative flex items-center gap-2 px-5 py-2 rounded-full
          bg-foreground text-background
          text-[13px] font-medium tracking-[-0.02em]
          shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)]
          transition-all duration-300 hover:shadow-[0_4px_20px_rgba(0,0,0,0.15)]
          hover:scale-[1.02] active:scale-[0.98]
          disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:scale-100 disabled:hover:shadow-[0_2px_12px_rgba(0,0,0,0.12)]
        "
      >
        {isProcessing ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
          </svg>
        )}
        <span>
          {isProcessing ? "Processing..." : `Analyze & Frame`}
        </span>
        {!isProcessing && (
          <span className="ml-0.5 text-background/50">{uploadedCount}</span>
        )}
      </button>
    </div>
  )
}
