"use client"

import { MessageCircle } from "lucide-react"
import { Button } from "@/components/ui/button"

interface HeaderProps {
  chatOpen: boolean
  onToggleChat: () => void
  uploadedCount: number
  generatedCount: number
}

export function Header({ chatOpen, onToggleChat, uploadedCount, generatedCount }: HeaderProps) {
  return (
    <header className="sticky top-0 z-30 glass-heavy shadow-[0_1px_0_rgba(0,0,0,0.03),0_4px_16px_rgba(0,0,0,0.02)]">
      <div className="flex items-center justify-between px-5 py-3 lg:px-8 lg:py-3.5">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div className="relative h-8 w-8 rounded-[10px] bg-foreground flex items-center justify-center shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)]">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-[18px] w-[18px] text-background"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <rect x="3" y="3" width="18" height="18" rx="3" />
              <path d="M3 9h18" />
              <path d="M9 3v18" />
            </svg>
          </div>
          <div>
            <h1 className="text-[14px] font-semibold tracking-[-0.03em] text-foreground">
              Insta Framer
            </h1>
            <p className="text-[10px] text-muted-foreground font-medium tracking-[0.02em]">
              AI Creative Assistant
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Counters */}
          <div className="hidden md:flex items-center gap-1.5">
            {uploadedCount > 0 && (
              <span className="px-2.5 py-1 rounded-full text-[11px] font-medium text-muted-foreground bg-foreground/[0.04]">
                {uploadedCount} uploaded
              </span>
            )}
            {generatedCount > 0 && (
              <span className="px-2.5 py-1 rounded-full text-[11px] font-medium text-accent bg-accent/[0.08]">
                {generatedCount} framed
              </span>
            )}
          </div>

          {/* Separator */}
          {(uploadedCount > 0 || generatedCount > 0) && (
            <div className="hidden md:block h-4 w-px bg-foreground/[0.08]" />
          )}

          {/* Chat Toggle */}
          <Button
            variant="ghost"
            size="sm"
            onClick={onToggleChat}
            className={`
              h-8 gap-1.5 rounded-full px-3 text-[13px] font-medium transition-all duration-200
              ${chatOpen
                ? "bg-foreground text-background hover:bg-foreground/90 hover:text-background"
                : "text-muted-foreground hover:text-foreground hover:bg-foreground/[0.05]"
              }
            `}
          >
            <MessageCircle className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Chat</span>
          </Button>
        </div>
      </div>

      {/* Bottom separator */}
      <div className="h-px bg-foreground/[0.03]" />
    </header>
  )
}
