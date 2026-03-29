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
