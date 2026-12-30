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
    const response = await fetch(url);
    const blob = await response.blob();
    const blobUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = blobUrl;
    a.download = filename || "framed-image.png";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(blobUrl);
  } catch (error) {
    console.error("Download failed:", error);
  }
}

export function formatTime(date: Date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

const MAX_UPLOAD_DIMENSION = 2560;
const UPLOAD_JPEG_QUALITY = 0.92;
const SKIP_RESIZE_MAX_BYTES = 4 * 1024 * 1024;

export async function downscaleImageForUpload(
  file: File,
  maxDimension = MAX_UPLOAD_DIMENSION,
  quality = UPLOAD_JPEG_QUALITY,
): Promise<File> {
  let result = file;
  let bitmap: ImageBitmap | null = null;

  try {
    bitmap = await createImageBitmap(file);
    const longestSide = Math.max(bitmap.width, bitmap.height);
    const needsResize = longestSide > maxDimension || file.size > SKIP_RESIZE_MAX_BYTES;

    if (needsResize) {
      const scale = longestSide > maxDimension ? maxDimension / longestSide : 1;
      const targetWidth = Math.max(1, Math.round(bitmap.width * scale));
      const targetHeight = Math.max(1, Math.round(bitmap.height * scale));

      const canvas = document.createElement("canvas");
      canvas.width = targetWidth;
      canvas.height = targetHeight;
      const ctx = canvas.getContext("2d");

      if (ctx) {
        ctx.drawImage(bitmap, 0, 0, targetWidth, targetHeight);
        const blob = await new Promise<Blob | null>((resolve) =>
          canvas.toBlob(resolve, "image/jpeg", quality),
        );
        if (blob) {
          const baseName = file.name.replace(/\.[^.]+$/, "") || "image";
          result = new File([blob], `${baseName}.jpg`, { type: "image/jpeg" });
        }
      }
    }
  } catch (error) {
    console.warn("Client-side image downscale skipped, uploading original:", error);
  } finally {
    if (bitmap) {
      bitmap.close();
    }
  }

  return result;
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
