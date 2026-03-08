"use client"

import { useState, useRef, useEffect, useCallback } from "react"
import { Download, Maximize2, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogClose,
} from "@/components/ui/dialog"

export interface FramedImage {
  id: string
  url: string
  label: string
}

interface ResultsGalleryProps {
  images: FramedImage[]
  isProcessing: boolean
}

function downloadImage(url: string, filename: string) {
  const a = document.createElement("a")
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
}

function useImageAspectRatios(images: FramedImage[]) {
  const [ratios, setRatios] = useState<Record<string, number>>({})

  useEffect(() => {
    const missing = images.filter((img) => !ratios[img.id])
    if (missing.length === 0) return

    missing.forEach((img) => {
      const el = new Image()
      el.crossOrigin = "anonymous"
      el.onload = () => {
        setRatios((prev) => ({ ...prev, [img.id]: el.naturalWidth / el.naturalHeight }))
      }
      el.onerror = () => {
        setRatios((prev) => ({ ...prev, [img.id]: 1 }))
      }
      el.src = img.url
    })
  }, [images, ratios])

  return ratios
}

function computeJustifiedRows(
  images: { id: string; aspectRatio: number }[],
  containerWidth: number,
  targetRowHeight: number,
  gap: number
): { id: string; width: number; height: number }[][] {
  if (containerWidth <= 0 || images.length === 0) return []

  const rows: { id: string; width: number; height: number }[][] = []
  let currentRow: { id: string; aspectRatio: number }[] = []
  let currentRowAR = 0

  for (const img of images) {
    currentRow.push(img)
    currentRowAR += img.aspectRatio

    const totalGap = (currentRow.length - 1) * gap
    const rowHeight = (containerWidth - totalGap) / currentRowAR

    if (rowHeight <= targetRowHeight) {
      rows.push(
        currentRow.map((item) => ({
          id: item.id,
          width: item.aspectRatio * rowHeight,
          height: rowHeight,
        }))
      )
      currentRow = []
      currentRowAR = 0
    }
  }

  if (currentRow.length > 0) {
    rows.push(
      currentRow.map((item) => ({
        id: item.id,
        width: item.aspectRatio * targetRowHeight,
        height: targetRowHeight,
      }))
    )
  }

  return rows
}

export function ResultsGallery({ images, isProcessing }: ResultsGalleryProps) {
  const [lightboxImage, setLightboxImage] = useState<FramedImage | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const [containerWidth, setContainerWidth] = useState(0)
  const aspectRatios = useImageAspectRatios(images)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => {
      setContainerWidth(entry.contentRect.width)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const GAP = 6
  const TARGET_ROW_HEIGHT = typeof window !== "undefined" && window.innerWidth < 640 ? 140 : 200
  const allLoaded = images.every((img) => aspectRatios[img.id] !== undefined)
  const imageData = images.map((img) => ({
    id: img.id,
    aspectRatio: aspectRatios[img.id] || 1,
  }))
  const rows = allLoaded ? computeJustifiedRows(imageData, containerWidth, TARGET_ROW_HEIGHT, GAP) : []

  if (images.length === 0 && !isProcessing) return null

  return (
    <div className="p-4 lg:p-5">
      <div className="flex items-center gap-2.5 mb-3.5">
        <div className="h-1.5 w-1.5 rounded-full bg-accent animate-breathe" />
        <h2 className="text-[13px] font-medium text-muted-foreground tracking-[-0.01em]">
          Results ({images.length})
        </h2>
      </div>

      {isProcessing && (
        <div className="mb-5 flex items-center gap-3 rounded-2xl bg-card/60 backdrop-blur-xl px-5 py-4 shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_16px_rgba(0,0,0,0.03)]">
          <div className="relative h-4 w-4">
            <div className="absolute inset-0 h-4 w-4 rounded-full border-[1.5px] border-foreground/10 border-t-foreground animate-spin" />
          </div>
          <p className="text-[13px] font-medium text-foreground tracking-[-0.01em]">
            Analyzing and framing your images...
          </p>
        </div>
      )}

      <div ref={containerRef}>
        {isProcessing && images.length === 0 && (
          <div className="flex gap-1.5">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-[200px] rounded-xl bg-foreground/[0.02] animate-pulse shadow-[0_0_0_1px_rgba(0,0,0,0.03)]"
                style={{ width: `${120 + i * 40}px`, animationDelay: `${i * 200}ms` }}
              />
            ))}
          </div>
        )}

        {rows.map((row, rowIndex) => (
          <div
            key={rowIndex}
            className="flex"
            style={{ gap: `${GAP}px`, marginBottom: rowIndex < rows.length - 1 ? `${GAP}px` : 0 }}
          >
            {row.map((item) => {
              const img = images.find((i) => i.id === item.id)!
              return (
                <div
                  key={item.id}
                  className="relative group overflow-hidden rounded-xl bg-foreground/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_12px_32px_rgba(0,0,0,0.08)] transition-shadow duration-500"
                  style={{
                    width: `${item.width}px`,
                    height: `${item.height}px`,
                    flexShrink: 0,
                  }}
                >
                  <img
                    src={img.url}
                    alt={img.label}
                    crossOrigin="anonymous"
                    className="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                  />

                  {/* Hover glass overlay */}
                  <div className="absolute inset-0 flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-all duration-300">
                    <div className="absolute inset-0 bg-foreground/15 backdrop-blur-[8px]" />
                    <Button
                      variant="ghost"
                      size="icon"
                      className="relative z-10 h-10 w-10 rounded-full bg-background/80 hover:bg-background text-foreground shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300"
                      onClick={() => setLightboxImage(img)}
                      aria-label="View full size"
                    >
                      <Maximize2 className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="relative z-10 h-10 w-10 rounded-full bg-background/80 hover:bg-background text-foreground shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300 delay-75"
                      onClick={() => downloadImage(img.url, `${img.label}.png`)}
                      aria-label="Download image"
                    >
                      <Download className="h-4 w-4" />
                    </Button>
                  </div>

                  {/* Label */}
                  <div className="absolute bottom-0 inset-x-0 p-3 bg-gradient-to-t from-foreground/25 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                    <p className="text-[11px] font-medium text-background/90 tracking-[-0.01em] truncate">{img.label}</p>
                  </div>
                </div>
              )
            })}
          </div>
        ))}
      </div>

      {/* Lightbox */}
      <Dialog open={!!lightboxImage} onOpenChange={() => setLightboxImage(null)}>
        <DialogContent showCloseButton={false} className="max-w-4xl p-0 bg-foreground/90 backdrop-blur-3xl border-none rounded-3xl overflow-hidden shadow-[0_32px_80px_rgba(0,0,0,0.3)]">
          <DialogTitle className="sr-only">
            {lightboxImage?.label ?? "Image preview"}
          </DialogTitle>
          {lightboxImage && (
            <div className="relative flex flex-col items-center justify-center p-6">
              <DialogClose asChild>
                <button className="absolute top-4 right-4 z-10 h-8 w-8 rounded-full bg-background/10 hover:bg-background/20 flex items-center justify-center text-background transition-colors" aria-label="Close lightbox">
                  <X className="h-4 w-4" />
                </button>
              </DialogClose>
              <img
                src={lightboxImage.url}
                alt={lightboxImage.label}
                crossOrigin="anonymous"
                className="max-h-[80vh] max-w-full object-contain rounded-xl"
              />
              <div className="mt-5 flex items-center gap-3">
                <Button
                  className="rounded-full bg-background/10 hover:bg-background/20 text-background border-0 backdrop-blur-sm gap-2 px-5 h-9 text-[13px] font-medium tracking-[-0.01em]"
                  onClick={() => downloadImage(lightboxImage.url, `${lightboxImage.label}.png`)}
                >
                  <Download className="h-3.5 w-3.5" />
                  Download
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
