import type { Orientation, PageLayout } from "./types.js";

export const CANVAS_WIDTH = 1080;
export const CANVAS_HEIGHT = 1350;
export const PADDING = 50;
export const FRAMED_JPEG_QUALITY = 0.95;
export const CHAT_THUMBNAIL_MAX_DIM = 1024;
export const CHAT_THUMBNAIL_QUALITY = 0.85;

export type Rect = { x: number; y: number; width: number; height: number };

export type PreparedChatImage = {
  id: string;
  filename: string;
  orientation: Orientation;
  mime_type: string;
  data_b64: string;
};

export function computeCoverCrop(
  srcWidth: number,
  srcHeight: number,
  targetWidth: number,
  targetHeight: number,
): Rect {
  const srcRatio = srcWidth / srcHeight;
  const targetRatio = targetWidth / targetHeight;
  let rect: Rect;

  if (srcRatio > targetRatio) {
    const cropWidth = srcHeight * targetRatio;
    rect = {
      x: (srcWidth - cropWidth) / 2,
      y: 0,
      width: cropWidth,
      height: srcHeight,
    };
  } else {
    const cropHeight = srcWidth / targetRatio;
    rect = {
      x: 0,
      y: (srcHeight - cropHeight) / 2,
      width: srcWidth,
      height: cropHeight,
    };
  }

  return rect;
}

export function computeFitRect(
  srcWidth: number,
  srcHeight: number,
  slot: Rect,
): Rect {
  // Never upscale images smaller than the slot so output matches Pillow's thumbnail().
  const scale = Math.min(1, slot.width / srcWidth, slot.height / srcHeight);
  const width = Math.max(1, Math.round(srcWidth * scale));
  const height = Math.max(1, Math.round(srcHeight * scale));
  return {
    x: slot.x + Math.floor((slot.width - width) / 2),
    y: slot.y + Math.floor((slot.height - height) / 2),
    width,
    height,
  };
}

export function computePageSlots(
  imageCount: number,
  orientation: Orientation,
): Rect[] {
  const slots: Rect[] = [];

  if (imageCount === 4) {
    const cellW = Math.floor((CANVAS_WIDTH - 3 * PADDING) / 2);
    const cellH = Math.floor((CANVAS_HEIGHT - 3 * PADDING) / 2);
    const positions: [number, number][] = [
      [PADDING, PADDING],
      [PADDING + cellW + PADDING, PADDING],
      [PADDING, PADDING + cellH + PADDING],
      [PADDING + cellW + PADDING, PADDING + cellH + PADDING],
    ];
    for (const [x, y] of positions) {
      slots.push({ x, y, width: cellW, height: cellH });
    }
  } else if (orientation === "horizontal") {
    const slotW = CANVAS_WIDTH - 2 * PADDING;
    const slotH = Math.floor((CANVAS_HEIGHT - (imageCount + 1) * PADDING) / imageCount);
    for (let i = 0; i < imageCount; i += 1) {
      slots.push({
        x: PADDING,
        y: PADDING + i * (slotH + PADDING),
        width: slotW,
        height: slotH,
      });
    }
  } else {
    const slotW = Math.floor((CANVAS_WIDTH - (imageCount + 1) * PADDING) / imageCount);
    const slotH = CANVAS_HEIGHT - 2 * PADDING;
    for (let i = 0; i < imageCount; i += 1) {
      slots.push({
        x: PADDING + i * (slotW + PADDING),
        y: PADDING,
        width: slotW,
        height: slotH,
      });
    }
  }

  return slots;
}

function drawImageSharp(
  targetCtx: CanvasRenderingContext2D,
  source: CanvasImageSource,
  sx: number,
  sy: number,
  sw: number,
  sh: number,
  dx: number,
  dy: number,
  dw: number,
  dh: number,
): void {
  // Single-pass Canvas 2D downscaling softens and aliases high-megapixel camera JPEGs
  // when shrinking by more than 2x; halving iteratively approximates Lanczos sharpness.
  let currentSource: CanvasImageSource = source;
  let curSx = sx;
  let curSy = sy;
  let curSw = sw;
  let curSh = sh;
  const scratchCanvases: HTMLCanvasElement[] = [];

  try {
    while (curSw > dw * 2 && curSh > dh * 2) {
      const nextW = Math.max(dw, Math.round(curSw / 2));
      const nextH = Math.max(dh, Math.round(curSh / 2));
      const stepCanvas = document.createElement("canvas");
      stepCanvas.width = nextW;
      stepCanvas.height = nextH;
      const stepCtx = stepCanvas.getContext("2d");

      if (stepCtx) {
        stepCtx.imageSmoothingEnabled = true;
        stepCtx.imageSmoothingQuality = "high";
        stepCtx.drawImage(currentSource, curSx, curSy, curSw, curSh, 0, 0, nextW, nextH);
        scratchCanvases.push(stepCanvas);
        currentSource = stepCanvas;
        curSx = 0;
        curSy = 0;
        curSw = nextW;
        curSh = nextH;
      } else {
        break;
      }
    }

    targetCtx.imageSmoothingEnabled = true;
    targetCtx.imageSmoothingQuality = "high";
    targetCtx.drawImage(currentSource, curSx, curSy, curSw, curSh, dx, dy, dw, dh);
  } finally {
    // Releasing canvas dimensions explicitly avoids mobile Safari backing-store retention.
    for (const c of scratchCanvases) {
      c.width = 0;
      c.height = 0;
    }
  }
}

async function canvasToJpegBlob(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", quality),
  );
  if (blob) {
    return blob;
  } else {
    throw new Error("Failed to encode JPEG from canvas");
  }
}

async function blobToBase64(blob: Blob): Promise<string> {
  const buffer = await blob.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  const parts: string[] = [];

  for (let i = 0; i < bytes.length; i += chunkSize) {
    const slice = bytes.subarray(i, i + chunkSize);
    parts.push(String.fromCharCode(...slice));
  }

  return btoa(parts.join(""));
}

export async function prepareThumbnailForChat(
  file: File,
  id: string,
  maxDim = CHAT_THUMBNAIL_MAX_DIM,
  quality = CHAT_THUMBNAIL_QUALITY,
): Promise<PreparedChatImage> {
  let bitmap: ImageBitmap | null = null;
  const canvas = document.createElement("canvas");

  try {
    bitmap = await createImageBitmap(file);
    const orientation: Orientation =
      bitmap.width >= bitmap.height ? "horizontal" : "vertical";
    const longest = Math.max(bitmap.width, bitmap.height);
    const scale = longest > maxDim ? maxDim / longest : 1;
    const targetW = Math.max(1, Math.round(bitmap.width * scale));
    const targetH = Math.max(1, Math.round(bitmap.height * scale));

    canvas.width = targetW;
    canvas.height = targetH;
    const ctx = canvas.getContext("2d");

    if (ctx) {
      drawImageSharp(ctx, bitmap, 0, 0, bitmap.width, bitmap.height, 0, 0, targetW, targetH);
      const blob = await canvasToJpegBlob(canvas, quality);
      const dataB64 = await blobToBase64(blob);
      return {
        id,
        filename: file.name,
        orientation,
        mime_type: "image/jpeg",
        data_b64: dataB64,
      };
    } else {
      throw new Error("Canvas 2D context unavailable");
    }
  } finally {
    if (bitmap) {
      bitmap.close();
    }
    canvas.width = 0;
    canvas.height = 0;
  }
}

export async function renderFramedPage(
  page: PageLayout,
  fileById: Map<string, File>,
): Promise<Blob> {
  const canvas = document.createElement("canvas");
  canvas.width = CANVAS_WIDTH;
  canvas.height = CANVAS_HEIGHT;
  const ctx = canvas.getContext("2d");

  try {
    if (!ctx) {
      throw new Error("Canvas 2D context unavailable");
    } else {
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);

      if (page.full_frame && page.images.length === 1) {
        const file = fileById.get(page.images[0]);
        if (!file) {
          throw new Error(`Missing source file for image ID '${page.images[0]}'`);
        } else {
          const bitmap = await createImageBitmap(file);
          try {
            const crop = computeCoverCrop(bitmap.width, bitmap.height, CANVAS_WIDTH, CANVAS_HEIGHT);
            drawImageSharp(
              ctx,
              bitmap,
              crop.x,
              crop.y,
              crop.width,
              crop.height,
              0,
              0,
              CANVAS_WIDTH,
              CANVAS_HEIGHT,
            );
          } finally {
            bitmap.close();
          }
        }
      } else {
        // Decode one bitmap at a time so multi-photo pages stay within mobile Safari RAM limits.
        let slots: Rect[] | null = null;

        for (let i = 0; i < page.images.length; i += 1) {
          const imgId = page.images[i];
          const file = fileById.get(imgId);
          if (!file) {
            throw new Error(`Missing source file for image ID '${imgId}'`);
          } else {
            const bitmap = await createImageBitmap(file);
            try {
              if (!slots) {
                const orientation: Orientation =
                  bitmap.width >= bitmap.height ? "horizontal" : "vertical";
                slots = computePageSlots(page.images.length, orientation);
              }
              const dest = computeFitRect(bitmap.width, bitmap.height, slots[i]);
              drawImageSharp(
                ctx,
                bitmap,
                0,
                0,
                bitmap.width,
                bitmap.height,
                dest.x,
                dest.y,
                dest.width,
                dest.height,
              );
            } finally {
              bitmap.close();
            }
          }
        }
      }

      return await canvasToJpegBlob(canvas, FRAMED_JPEG_QUALITY);
    }
  } finally {
    canvas.width = 0;
    canvas.height = 0;
  }
}
