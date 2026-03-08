"use client"

import { useRef, useEffect, useState, useCallback } from "react"
import { Send, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"

export interface ChatMessage {
  id: string
  role: "user" | "assistant"
  content: string
  timestamp: Date
}

interface ChatPanelProps {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  isSending: boolean
}

function formatTime(date: Date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
}

export function ChatPanel({ messages, onSendMessage, isSending }: ChatPanelProps) {
  const [input, setInput] = useState("")
  const scrollRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const scrollToBottom = useCallback(() => {
    if (scrollRef.current) {
      const viewport = scrollRef.current.querySelector("[data-slot='scroll-area-viewport']")
      if (viewport) {
        viewport.scrollTop = viewport.scrollHeight
      }
    }
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages, isSending, scrollToBottom])

  const handleSend = useCallback(() => {
    if (!input.trim() || isSending) return
    onSendMessage(input.trim())
    setInput("")
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto"
    }
  }, [input, isSending, onSendMessage])

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }, [handleSend])

  const handleInput = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value)
    const el = e.target
    el.style.height = "auto"
    el.style.height = `${Math.min(el.scrollHeight, 120)}px`
  }, [])

  return (
    <div className="flex flex-col h-full">
      {/* Chat Header */}
      <div className="flex items-center gap-2.5 px-5 py-3.5">
        <div className="h-7 w-7 rounded-full bg-foreground flex items-center justify-center">
          <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5 text-background" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 8V4H8" />
            <rect width="16" height="12" x="4" y="8" rx="2" />
            <path d="M2 14h2" />
            <path d="M20 14h2" />
            <path d="M15 13v2" />
            <path d="M9 13v2" />
          </svg>
        </div>
        <div>
          <p className="text-[13px] font-semibold text-foreground tracking-[-0.02em]">Assistant</p>
          <div className="flex items-center gap-1.5">
            <div className="h-1.5 w-1.5 rounded-full bg-green-500" />
            <p className="text-[10px] text-muted-foreground font-medium">Online</p>
          </div>
        </div>
      </div>
      <div className="h-px bg-foreground/[0.04]" />

      {/* Messages */}
      <ScrollArea ref={scrollRef} className="flex-1 overflow-hidden">
        <div className="p-4 flex flex-col gap-3.5">
          {messages.map((msg, i) => {
            const isLastOfSender = i === messages.length - 1 || messages[i + 1].role !== msg.role

            return (
              <div
                key={msg.id}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div className={`flex flex-col gap-1 ${msg.role === "user" ? "items-end" : "items-start"} max-w-[88%]`}>
                  <div
                    className={`
                      px-3.5 py-2.5 text-[13px] leading-relaxed
                      ${msg.role === "assistant"
                        ? "bg-foreground/[0.04] text-foreground rounded-2xl rounded-tl-md"
                        : "bg-foreground text-background rounded-2xl rounded-tr-md"
                      }
                    `}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                  </div>
                  {isLastOfSender && (
                    <span className="text-[10px] text-muted-foreground/50 px-1 font-medium">
                      {formatTime(msg.timestamp)}
                    </span>
                  )}
                </div>
              </div>
            )
          })}

          {/* Typing indicator */}
          {isSending && (
            <div className="flex justify-start">
              <div className="bg-foreground/[0.04] rounded-2xl rounded-tl-md px-4 py-3 flex items-center gap-1.5">
                <div className="h-1.5 w-1.5 rounded-full bg-foreground/40 animate-bounce" style={{ animationDelay: "0ms" }} />
                <div className="h-1.5 w-1.5 rounded-full bg-foreground/30 animate-bounce" style={{ animationDelay: "150ms" }} />
                <div className="h-1.5 w-1.5 rounded-full bg-foreground/20 animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Input */}
      <div className="p-3">
        <div className="flex items-end gap-2 rounded-2xl bg-foreground/[0.03] p-1.5 transition-all focus-within:bg-foreground/[0.05] focus-within:ring-1 focus-within:ring-foreground/[0.08]">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder="Message..."
            disabled={isSending}
            rows={1}
            className="flex-1 bg-transparent px-3 py-2 text-[13px] outline-none resize-none min-h-[36px] max-h-[120px] font-medium text-foreground placeholder:text-muted-foreground/60"
          />
          <Button
            size="icon"
            onClick={handleSend}
            disabled={!input.trim() || isSending}
            className="h-8 w-8 rounded-xl bg-foreground hover:bg-foreground/90 text-background shadow-sm transition-all active:scale-95 disabled:opacity-20 shrink-0"
            aria-label="Send message"
          >
            {isSending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
          </Button>
        </div>
        <p className="text-[10px] text-muted-foreground/40 text-center mt-2.5 font-medium tracking-wider">
          Powered by Gemini & ADK
        </p>
      </div>
    </div>
  )
}
