import type { FramedImage } from "./types.js";

export function computeJustifiedRows(
  images: { id: string; aspectRatio: number }[],
  cWidth: number,
  targetRowHeight: number,
  gap: number,
) {
  if (cWidth <= 0 || images.length === 0) return [];
  const rows: { id: string; width: number; height: number }[][] = [];
  let currentRow: { id: string; aspectRatio: number }[] = [];
  let currentRowAR = 0;

  for (const img of images) {
    currentRow.push(img);
    currentRowAR += img.aspectRatio;
    const totalGap = (currentRow.length - 1) * gap;
    const rowHeight = (cWidth - totalGap) / currentRowAR;

    if (rowHeight <= targetRowHeight) {
      rows.push(
        currentRow.map((item) => ({
          id: item.id,
          width: item.aspectRatio * rowHeight,
          height: rowHeight,
        })),
      );
      currentRow = [];
      currentRowAR = 0;
    }
  }

  if (currentRow.length > 0) {
    rows.push(
      currentRow.map((item) => ({
        id: item.id,
        width: item.aspectRatio * targetRowHeight,
        height: targetRowHeight,
      })),
    );
  }
  return rows;
}

export async function downloadImage(url: string, filename: string) {
  try {
    if (url.startsWith("blob:")) {
      const a = document.createElement("a");
      a.href = url;
      a.download = filename || "framed-image.jpg";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } else {
      const response = await fetch(url);
      const blob = await response.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename || "framed-image.jpg";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(blobUrl);
    }
  } catch (error) {
    console.error("Download failed:", error);
  }
}

// Browsers silently drop rapid back-to-back programmatic downloads, so space them out.
const DOWNLOAD_STAGGER_MS = 150;

export function prefersShareSheet() {
  return window.matchMedia("(pointer: coarse)").matches && typeof navigator.canShare === "function";
}

async function downloadSequentially(images: FramedImage[]) {
  for (let i = 0; i < images.length; i += 1) {
    if (i > 0) {
      await new Promise((resolve) => setTimeout(resolve, DOWNLOAD_STAGGER_MS));
    }
    await downloadImage(images[i].url, images[i].label);
  }
}

// navigator.share must be called synchronously from the tap: iOS Safari rejects it once an
// earlier await has consumed the user gesture, which is why FramedImage carries a ready File.
export async function saveImages(images: FramedImage[]) {
  const files = images.map((img) => img.file);
  if (prefersShareSheet() && navigator.canShare({ files })) {
    try {
      await navigator.share({ files });
    } catch (error) {
      // AbortError means the user dismissed the share sheet, which is a choice, not a failure.
      const dismissed = error instanceof DOMException && error.name === "AbortError";
      if (!dismissed) {
        console.error("Share failed, falling back to download:", error);
        await downloadSequentially(images);
      }
    }
  } else {
    await downloadSequentially(images);
  }
}

export function formatTime(date: Date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export async function mapWithConcurrency<T, R>(
  items: T[],
  concurrency: number,
  worker: (item: T, index: number) => Promise<R>,
): Promise<R[]> {
  const results = new Array<R>(items.length);
  const workerCount = Math.min(Math.max(1, concurrency), items.length);
  let nextIndex = 0;

  async function runWorker() {
    while (nextIndex < items.length) {
      const currentIndex = nextIndex;
      nextIndex += 1;
      results[currentIndex] = await worker(items[currentIndex], currentIndex);
    }
  }

  await Promise.all(Array.from({ length: workerCount }, () => runWorker()));
  return results;
}
