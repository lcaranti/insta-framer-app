"use client"

import { useCallback, useState, useRef, useEffect } from "react"
import { Plus, Loader2, X } from "lucide-react"
import { Button } from "@/components/ui/button"

interface UploadedImage {
  id: string
  file: File
  previewUrl: string
  aspectRatio?: number
}

interface UploadZoneProps {
  images: UploadedImage[]
  onImagesAdded: (images: UploadedImage[]) => void
  onImageRemoved: (id: string) => void
  isUploading: boolean
}

// Justified row layout: distribute images into rows where each row fills the container width,
// all images in a row share the same height, and each image keeps its natural aspect ratio.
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

    // Check if the row has enough total width to fill the container
    const totalGap = (currentRow.length - 1) * gap
    const rowHeight = (containerWidth - totalGap) / currentRowAR

    if (rowHeight <= targetRowHeight) {
      // This row is complete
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

  // Last incomplete row: use target height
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

function useImageAspectRatios(images: UploadedImage[]) {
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
      el.src = img.previewUrl
    })
  }, [images, ratios])

  return ratios
}

export function UploadZone({ images, onImagesAdded, onImageRemoved, isUploading }: UploadZoneProps) {
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const [containerWidth, setContainerWidth] = useState(0)
  const aspectRatios = useImageAspectRatios(images)

  // Observe container width
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => {
      setContainerWidth(entry.contentRect.width)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const processFiles = useCallback((files: FileList | File[]) => {
    const fileArray = Array.from(files).filter(f => f.type.startsWith("image/"))
    const newImages: UploadedImage[] = fileArray.map(file => ({
      id: `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }))
    onImagesAdded(newImages)
  }, [onImagesAdded])

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files.length > 0) {
      processFiles(e.dataTransfer.files)
    }
  }, [processFiles])

  const handleFileInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      processFiles(e.target.files)
      e.target.value = ""
    }
  }, [processFiles])

  if (images.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center flex-1 p-6 lg:p-12">
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === "Enter" && fileInputRef.current?.click()}
          className={`
            relative w-full max-w-lg aspect-[4/3] rounded-3xl cursor-pointer
            flex flex-col items-center justify-center gap-5 transition-all duration-500
            shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_24px_rgba(0,0,0,0.03)]
            hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_40px_rgba(0,0,0,0.06)]
            ${isDragging
              ? "bg-accent/[0.03] scale-[1.01]"
              : "bg-card/60 backdrop-blur-xl"
            }
          `}
          style={{
            border: isDragging
              ? '1.5px dashed rgba(255, 107, 74, 0.3)'
              : '1.5px dashed rgba(0, 0, 0, 0.06)'
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*"
            onChange={handleFileInput}
            className="sr-only"
            aria-label="Upload images"
          />

          <div className={`
            h-14 w-14 rounded-2xl flex items-center justify-center transition-all duration-500
            ${isDragging
              ? "bg-accent/10 text-accent scale-110"
              : "bg-foreground/[0.03] text-muted-foreground"
            }
          `}>
            {isUploading ? (
              <Loader2 className="h-6 w-6 animate-spin" />
            ) : (
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-6 w-6"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
            )}
          </div>

          <div className="text-center relative z-10">
            <p className="text-[15px] font-medium text-foreground tracking-[-0.02em]">
              {isDragging ? "Release to upload" : "Drop images or click to browse"}
            </p>
            <p className="text-[13px] text-muted-foreground mt-1.5 tracking-[-0.01em]">
              PNG, JPG, WEBP up to 10MB
            </p>
          </div>
        </div>
      </div>
    )
  }

  // Compute justified rows from real aspect ratios
  const GAP = 6
  const TARGET_ROW_HEIGHT = window?.innerWidth < 640 ? 120 : window?.innerWidth < 1024 ? 160 : 180
  const allLoaded = images.every((img) => aspectRatios[img.id] !== undefined)
  const imageData = images.map((img) => ({
    id: img.id,
    aspectRatio: aspectRatios[img.id] || 1,
    previewUrl: img.previewUrl,
  }))
  const rows = allLoaded ? computeJustifiedRows(imageData, containerWidth, TARGET_ROW_HEIGHT, GAP) : []

  return (
    <div className="p-4 lg:p-5">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-[13px] font-medium text-muted-foreground tracking-[-0.01em]">
          Uploads ({images.length})
        </h2>
        <Button
          variant="ghost"
          size="sm"
          className="h-7 gap-1 rounded-full px-2.5 text-[12px] text-muted-foreground hover:text-foreground"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept="image/*"
          onChange={handleFileInput}
          className="sr-only"
          aria-label="Upload images"
        />
      </div>

      <div
        ref={containerRef}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`
          rounded-2xl transition-all duration-300
          ${isDragging ? "ring-1 ring-accent/10 bg-accent/[0.02]" : ""}
        `}
      >
        {/* Justified rows */}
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
                  className="relative group overflow-hidden rounded-xl bg-foreground/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_24px_rgba(0,0,0,0.06)] transition-shadow duration-500"
                  style={{
                    width: `${item.width}px`,
                    height: `${item.height}px`,
                    flexShrink: 0,
                  }}
                >
                  <img
                    src={img.previewUrl}
                    alt="Uploaded image"
                    className="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                  />
                  <div className="absolute inset-0 bg-foreground/0 group-hover:bg-foreground/8 transition-all duration-300" />
                  <button
                    onClick={() => onImageRemoved(img.id)}
                    className="absolute top-2 right-2 h-6 w-6 rounded-full bg-background/70 backdrop-blur-xl flex items-center justify-center opacity-0 group-hover:opacity-100 transition-all duration-200 hover:bg-destructive hover:text-primary-foreground shadow-sm"
                    aria-label="Remove image"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              )
            })}
          </div>
        ))}

        {/* Loading skeleton while aspect ratios are computed */}
        {!allLoaded && (
          <div className="flex gap-1.5">
            {images.map((img) => (
              <div
                key={img.id}
                className="h-[160px] w-[160px] rounded-xl bg-foreground/[0.03] animate-pulse"
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
