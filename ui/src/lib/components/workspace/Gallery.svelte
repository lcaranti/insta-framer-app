<script lang="ts">
  import { Maximize2, Download } from "lucide-svelte";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";
  import { computeJustifiedRows, downloadImage } from "$lib/appUtils.js";

  let { containerWidth }: { containerWidth: number } = $props();

  let GAP = 6;

  let allFramedLoaded = $derived(
    appState.framedImages.every((i) => appState.framedAspectRatios[i.id]),
  );
  let framedDataForGrid = $derived(
    appState.framedImages.map((img) => ({
      id: img.id,
      aspectRatio: appState.framedAspectRatios[img.id] || 1,
    })),
  );
  let framedRows = $derived(
    allFramedLoaded
      ? computeJustifiedRows(
          framedDataForGrid,
          containerWidth,
          appState.isMobile ? 140 : 200,
          GAP,
        )
      : [],
  );

  $effect(() => {
    const missing = appState.framedImages.filter((img) => !appState.framedAspectRatios[img.id]);
    if (missing.length === 0) return;

    missing.forEach((img) => {
      const el = new Image();
      el.crossOrigin = "anonymous";
      el.onload = () => {
        appState.framedAspectRatios[img.id] = el.naturalWidth / el.naturalHeight;
      };
      el.onerror = () => {
        appState.framedAspectRatios[img.id] = 1;
      };
      el.src = img.url;
    });
  });
</script>

{#if appState.isProcessing || appState.framedImages.length > 0}
  <div class="flex items-center gap-3 mb-4">
    <span class="font-serif text-[12px] italic text-[#86868B]">02</span>
    <span class="h-px w-6 bg-[#1D1D1F]/15"></span>
    <div class="h-1.5 w-1.5 rounded-full bg-[#FF6B4A] animate-breathe shadow-[0_0_8px_rgba(255,107,74,0.5)]"></div>
    <h2 class="text-[10px] font-medium text-[#86868B] uppercase tracking-[0.22em]">
      Framed &mdash; {appState.framedImages.length}
    </h2>
  </div>
{/if}

{#if appState.isProcessing}
  <div class="mb-5 flex items-center gap-3.5 rounded-2xl bg-white/60 backdrop-blur-xl px-5 py-4 shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_16px_rgba(0,0,0,0.03)]">
    <div class="relative h-4 w-4 shrink-0">
      <div class="absolute inset-0 h-4 w-4 rounded-full border-[1.5px] border-black/10 border-t-[#FF6B4A] animate-spin"></div>
    </div>
    <p class="text-[13px] font-medium text-[#1D1D1F] tracking-[-0.01em]">
      <span class="font-serif italic text-[#86868B] mr-1">in progress &mdash;</span>
      Analyzing and framing your images
    </p>
  </div>

  {#if appState.framedImages.length === 0}
    <div class="flex gap-1.5 overflow-hidden">
      {#each [1, 2, 3] as i}
        <div
          class="h-[200px] shrink-0 rounded-xl bg-black/[0.02] animate-pulse shadow-[0_0_0_1px_rgba(0,0,0,0.03)]"
          style="width: {120 + i * 40}px; animation-delay: {i * 200}ms;"
        ></div>
      {/each}
    </div>
  {/if}
{/if}

{#if appState.framedImages.length > 0}
  <div>
    {#each framedRows as row, rowIndex}
      <div class="flex" style="gap: {GAP}px; margin-bottom: {rowIndex < framedRows.length - 1 ? GAP : 0}px;">
        {#each row as item}
          {@const imgIndex = appState.framedImages.findIndex((i) => i.id === item.id)}
          {@const img = appState.framedImages[imgIndex]}
          {#if img}
            <div
              class="relative group overflow-hidden rounded-xl bg-black/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_12px_32px_rgba(0,0,0,0.08)] transition-shadow duration-500"
              style="width: {item.width}px; height: {item.height}px; flex-shrink: 0;"
            >
              <button
                class="block h-full w-full cursor-zoom-in"
                onclick={() => (appState.lightbox = { source: "framed", index: imgIndex })}
                aria-label="View {img.label}"
              >
                <img
                  src={img.url}
                  alt={img.label}
                  crossorigin="anonymous"
                  class="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                />
              </button>

              <!-- Touch devices never fire a real hover, so these controls only exist where hover does. -->
              <div class="pointer-events-none absolute inset-0 hidden [@media(hover:hover)]:flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-all duration-300">
                <div class="absolute inset-0 bg-black/15 backdrop-blur-[8px]"></div>
                <Button
                  variant="ghost"
                  size="icon"
                  class="pointer-events-auto relative z-10 h-10 w-10 rounded-full bg-white/80 hover:bg-white text-black shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300"
                  onclick={() => (appState.lightbox = { source: "framed", index: imgIndex })}
                  aria-label="View {img.label}"
                >
                  <Maximize2 class="h-4 w-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  class="pointer-events-auto relative z-10 h-10 w-10 rounded-full bg-white/80 hover:bg-white text-black shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300 delay-75"
                  onclick={() => downloadImage(img.url, img.label)}
                  aria-label="Download {img.label}"
                >
                  <Download class="h-4 w-4" />
                </Button>
              </div>

              <div class="pointer-events-none absolute bottom-0 inset-x-0 p-3 bg-gradient-to-t from-black/25 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                <p class="text-[11px] font-medium text-white/90 tracking-[-0.01em] truncate">
                  {img.label}
                </p>
              </div>
            </div>
          {/if}
        {/each}
      </div>
    {/each}
  </div>
{/if}

{#if appState.uploadedImages.length > 0 && appState.framedImages.length === 0 && !appState.isProcessing}
  <div class="flex flex-col items-center justify-center p-8 mt-4 gap-3">
    <div class="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-[12px] font-medium text-[#86868B] bg-white/50 backdrop-blur-xl animate-float shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_16px_rgba(0,0,0,0.04)] border border-white/60">
      <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5 text-[#FF6B4A]" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
      </svg>
      <span class="font-serif italic text-[13px] text-[#1D1D1F]">ready</span>
      <span class="h-3 w-px bg-[#1D1D1F]/15"></span>
      <span>Tap "Analyze &amp; Frame" to continue</span>
    </div>
  </div>
{/if}
