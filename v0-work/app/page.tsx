"use client"

import { useState, useCallback } from "react"
import { Header } from "@/components/insta-framer/header"
import { UploadZone } from "@/components/insta-framer/upload-zone"
import { ActionBar } from "@/components/insta-framer/action-bar"
import { ResultsGallery, type FramedImage } from "@/components/insta-framer/results-gallery"
import { ChatPanel, type ChatMessage } from "@/components/insta-framer/chat-panel"
import {
  Sheet,
  SheetContent,
  SheetTitle,
} from "@/components/ui/sheet"
import { useIsMobile } from "@/components/ui/use-mobile"

interface UploadedImage {
  id: string
  file: File
  previewUrl: string
}

const MOCK_FRAMED: FramedImage[] = [
  { id: "f1", url: "https://images.unsplash.com/photo-1611162617474-5b21e879e113?w=800&h=1000&fit=crop", label: "Warm Portrait Frame" },
  { id: "f2", url: "https://images.unsplash.com/photo-1542038784456-1ea8e935640e?w=1200&h=800&fit=crop", label: "Minimalist Landscape" },
  { id: "f3", url: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=600&h=750&fit=crop", label: "Clean Portrait" },
  { id: "f4", url: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=900&h=600&fit=crop", label: "Wide Vignette" },
  { id: "f5", url: "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=1400&h=800&fit=crop", label: "Panoramic Nature" },
]

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: "1",
    role: "assistant",
    content: "Hi there. Upload some photos to the workspace, and I'll help you frame them for Instagram. You can also ask me to tweak styles or try different layouts.",
    timestamp: new Date(),
  },
]

export default function InstaFramerPage() {
  const isMobile = useIsMobile()
  const [chatOpen, setChatOpen] = useState(false)
  const [uploadedImages, setUploadedImages] = useState<UploadedImage[]>([])
  const [framedImages, setFramedImages] = useState<FramedImage[]>([])
  const [isProcessing, setIsProcessing] = useState(false)
  const [isUploading] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES)
  const [isSending, setIsSending] = useState(false)

  const handleImagesAdded = useCallback((newImages: UploadedImage[]) => {
    setUploadedImages(prev => [...prev, ...newImages])
  }, [])

  const handleImageRemoved = useCallback((id: string) => {
    setUploadedImages(prev => {
      const removed = prev.find(img => img.id === id)
      if (removed) URL.revokeObjectURL(removed.previewUrl)
      return prev.filter(img => img.id !== id)
    })
  }, [])

  const handleClearAll = useCallback(() => {
    uploadedImages.forEach(img => URL.revokeObjectURL(img.previewUrl))
    setUploadedImages([])
  }, [uploadedImages])

  const handleAnalyze = useCallback(() => {
    setIsProcessing(true)
    setTimeout(() => {
      setFramedImages(prev => [...MOCK_FRAMED, ...prev])
      setIsProcessing(false)
      setMessages(prev => [
        ...prev,
        {
          id: `msg-${Date.now()}`,
          role: "assistant",
          content: `Done. I framed ${uploadedImages.length} image(s) with a mix of styles -- warm portrait, minimalist grid, clean border, and soft vignette. Hover any result to download or view. Let me know if you'd like adjustments.`,
          timestamp: new Date(),
        },
      ])
    }, 3000)
  }, [uploadedImages.length])

  const handleSendMessage = useCallback((content: string) => {
    const userMsg: ChatMessage = {
      id: `msg-${Date.now()}`,
      role: "user",
      content,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    setIsSending(true)

    setTimeout(() => {
      const responses = [
        "I can apply different framing styles -- clean white borders, rounded corners, gradient overlays, or split-grid layouts. Upload your images and tell me which you prefer.",
        "Sure. I can adjust the aspect ratio, add padding, apply color grading, or create carousel-ready sets. What would you like to change?",
        "I'd recommend a consistent framing style across posts for a cohesive feed. Want me to apply a uniform style to your uploads?",
        "I can create portrait frames (4:5), square frames (1:1), or story frames (9:16). Upload your images and I'll get started.",
      ]

      setMessages(prev => [
        ...prev,
        {
          id: `msg-${Date.now()}`,
          role: "assistant",
          content: responses[Math.floor(Math.random() * responses.length)],
          timestamp: new Date(),
        },
      ])
      setIsSending(false)
    }, 1500)
  }, [])

  const chatContent = (
    <ChatPanel
      messages={messages}
      onSendMessage={handleSendMessage}
      isSending={isSending}
    />
  )

  return (
    <div className="h-dvh flex flex-col bg-background noise-overlay">
      <Header
        chatOpen={chatOpen}
        onToggleChat={() => setChatOpen(prev => !prev)}
        uploadedCount={uploadedImages.length}
        generatedCount={framedImages.length}
      />

      <div className="flex flex-1 min-h-0 overflow-hidden">
        {/* Main Workspace */}
        <main className="flex-1 flex flex-col min-h-0 overflow-hidden">
          <div className="flex-1 overflow-y-auto scrollbar-hide">
            <UploadZone
              images={uploadedImages}
              onImagesAdded={handleImagesAdded}
              onImageRemoved={handleImageRemoved}
              isUploading={isUploading}
            />

            <ResultsGallery
              images={framedImages}
              isProcessing={isProcessing}
            />

            {/* Hint */}
            {uploadedImages.length > 0 && framedImages.length === 0 && !isProcessing && (
              <div className="flex items-center justify-center p-8">
                <div className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-[13px] font-medium text-muted-foreground bg-foreground/[0.03] animate-float">
                  <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5 text-accent" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
                  </svg>
                  {'Click "Analyze & Frame" to get started'}
                </div>
              </div>
            )}
          </div>

          <ActionBar
            uploadedCount={uploadedImages.length}
            isProcessing={isProcessing}
            onAnalyze={handleAnalyze}
            onClearAll={handleClearAll}
          />
        </main>

        {/* Desktop Chat Sidebar */}
        {!isMobile && chatOpen && (
          <aside className="w-[340px] xl:w-[380px] border-l border-foreground/[0.03] glass flex flex-col min-h-0 shadow-[-4px_0_16px_rgba(0,0,0,0.02)]">
            {chatContent}
          </aside>
        )}

        {/* Mobile Chat Sheet */}
        {isMobile && (
          <Sheet open={chatOpen} onOpenChange={setChatOpen}>
            <SheetContent side="bottom" className="h-[85dvh] rounded-t-[28px] p-0 border-t-0 bg-background/80 backdrop-blur-2xl">
              <SheetTitle className="sr-only">AI Chat</SheetTitle>
              <div className="w-10 h-1 rounded-full bg-foreground/10 mx-auto mt-3 mb-1" />
              {chatContent}
            </SheetContent>
          </Sheet>
        )}
      </div>
    </div>
  )
}
