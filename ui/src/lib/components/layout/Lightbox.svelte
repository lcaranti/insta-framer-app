<script lang="ts">
  import { X, Download, Share, ChevronLeft, ChevronRight, Trash2 } from "lucide-svelte";
  import { fade } from "svelte/transition";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";
  import { prefersShareSheet, saveImages } from "$lib/appUtils.js";
  import type { FramedImage } from "$lib/types.js";

  type Slide = { id: string; url: string; label: string };

  const SaveIcon = prefersShareSheet() ? Share : Download;

  let track = $state<HTMLDivElement | null>(null);
  let isSaving = $state(false);

  let slides = $derived<Slide[]>(
    appState.lightbox?.source === "uploaded"
      ? appState.uploadedImages.map((img) => ({
          id: img.id,
          url: img.previewUrl,
          label: img.file.name,
        }))
      : appState.framedImages,
  );
  let index = $derived(
    appState.lightbox ? Math.max(0, Math.min(appState.lightbox.index, slides.length - 1)) : 0,
  );

  $effect(() => {
    if (appState.lightbox && slides.length === 0) {
      appState.lightbox = null;
    }
  });

  // Jump straight to the tapped photo before first paint so the carousel never visibly scrolls there.
  function startAtIndex(node: HTMLDivElement) {
    node.scrollLeft = index * node.clientWidth;
  }

  function close() {
    appState.lightbox = null;
  }

  function goTo(target: number) {
    if (track) {
      const clamped = Math.max(0, Math.min(target, slides.length - 1));
      track.scrollTo({ left: clamped * track.clientWidth, behavior: "smooth" });
    }
  }

  function syncIndexFromScroll() {
    if (track && appState.lightbox && track.clientWidth > 0) {
      const visible = Math.round(track.scrollLeft / track.clientWidth);
      if (visible !== appState.lightbox.index) {
        appState.lightbox.index = visible;
      }
    }
  }

  function handleKeydown(e: KeyboardEvent) {
    if (appState.lightbox) {
      if (e.key === "Escape") {
        close();
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        goTo(index - 1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        goTo(index + 1);
      }
    }
  }

  function closeOnBackdrop(e: MouseEvent) {
    if (e.target === e.currentTarget) {
      close();
    }
  }

  async function save(images: FramedImage[]) {
    isSaving = true;
    try {
      await saveImages(images);
    } finally {
      isSaving = false;
    }
  }

  function removeCurrent() {
    const slide = slides[index];
    if (slide) {
      appState.handleImageRemoved(slide.id);
    }
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if appState.lightbox}
  <div
    class="fixed inset-0 z-[100] flex flex-col bg-black/95 backdrop-blur-xl"
    transition:fade={{ duration: 200 }}
    role="dialog"
    aria-modal="true"
    aria-label="Photo viewer"
  >
    <div class="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <div class="absolute top-1/4 left-1/4 w-[500px] h-[500px] rounded-full bg-[#FF6B4A]/[0.08] blur-[120px]"></div>
      <div class="absolute bottom-1/4 right-1/4 w-[400px] h-[400px] rounded-full bg-[#FBF7F2]/[0.04] blur-[100px]"></div>
    </div>

    <div class="relative z-10 flex shrink-0 items-center justify-between gap-4 px-4 sm:px-6 pt-[max(1rem,env(safe-area-inset-top))] pb-3 text-white/60">
      <div class="flex min-w-0 items-center gap-3">
        <span class="font-serif text-[13px] italic tabular-nums" aria-live="polite">
          {index + 1} / {slides.length}
        </span>
        <span class="h-px w-6 shrink-0 bg-white/30"></span>
        <span class="truncate text-[10px] uppercase tracking-[0.24em] font-medium">
          {slides[index]?.label}
        </span>
      </div>
      <button
        class="h-10 w-10 shrink-0 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-white/70 hover:text-white transition-colors backdrop-blur-md border border-white/10"
        onclick={close}
        aria-label="Close"
      >
        <X class="h-5 w-5" />
      </button>
    </div>

    <div class="relative min-h-0 flex-1">
      <div
        bind:this={track}
        use:startAtIndex
        onscroll={syncIndexFromScroll}
        class="flex h-full snap-x snap-mandatory overflow-x-auto overflow-y-hidden overscroll-contain [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {#each slides as slide (slide.id)}
          <div
            class="flex h-full w-full shrink-0 snap-center snap-always items-center justify-center px-4 sm:px-20"
            onclick={closeOnBackdrop}
            role="presentation"
          >
            <img
              src={slide.url}
              alt={slide.label}
              draggable="false"
              class="max-h-full max-w-full select-none object-contain rounded-xl shadow-[0_30px_80px_-10px_rgba(0,0,0,0.6)] ring-1 ring-white/5"
            />
          </div>
        {/each}
      </div>

      {#if slides.length > 1}
        <button
          class="absolute left-4 top-1/2 -translate-y-1/2 hidden [@media(hover:hover)]:flex h-11 w-11 items-center justify-center rounded-full bg-white/10 hover:bg-white/20 text-white/70 hover:text-white border border-white/10 backdrop-blur-md transition-all disabled:opacity-0"
          onclick={() => goTo(index - 1)}
          disabled={index === 0}
          aria-label="Previous photo"
        >
          <ChevronLeft class="h-5 w-5" />
        </button>
        <button
          class="absolute right-4 top-1/2 -translate-y-1/2 hidden [@media(hover:hover)]:flex h-11 w-11 items-center justify-center rounded-full bg-white/10 hover:bg-white/20 text-white/70 hover:text-white border border-white/10 backdrop-blur-md transition-all disabled:opacity-0"
          onclick={() => goTo(index + 1)}
          disabled={index === slides.length - 1}
          aria-label="Next photo"
        >
          <ChevronRight class="h-5 w-5" />
        </button>
      {/if}
    </div>

    <div class="relative z-10 flex shrink-0 flex-col items-center gap-4 px-4 pt-4 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
      {#if slides.length > 1}
        <div class="flex max-w-full flex-wrap justify-center gap-1.5">
          {#each slides as slide, i (slide.id)}
            <button
              class="h-1.5 rounded-full transition-all duration-300 {i === index ? 'w-4 bg-white' : 'w-1.5 bg-white/30 hover:bg-white/50'}"
              onclick={() => goTo(i)}
              aria-label="Go to photo {i + 1}"
              aria-current={i === index}
            ></button>
          {/each}
        </div>
      {/if}

      <div class="flex items-center gap-2">
        {#if appState.lightbox.source === "framed"}
          <Button
            variant="secondary"
            class="rounded-full px-5 h-11 bg-white/15 hover:bg-white/25 text-white border border-white/10 backdrop-blur-md gap-2 shadow-[0_8px_24px_rgba(0,0,0,0.3)]"
            disabled={isSaving}
            onclick={() => save([appState.framedImages[index]])}
          >
            <SaveIcon class="h-4 w-4" /> <span>Save</span>
          </Button>
          {#if appState.framedImages.length > 1}
            <Button
              variant="secondary"
              class="rounded-full px-5 h-11 bg-white/5 hover:bg-white/15 text-white/80 hover:text-white border border-white/10 backdrop-blur-md gap-2"
              disabled={isSaving}
              onclick={() => save(appState.framedImages)}
            >
              <span>Save all ({appState.framedImages.length})</span>
            </Button>
          {/if}
        {:else}
          <Button
            variant="secondary"
            class="rounded-full px-5 h-11 bg-white/10 hover:bg-[#FF3B30] text-white border border-white/10 backdrop-blur-md gap-2 transition-colors"
            onclick={removeCurrent}
          >
            <Trash2 class="h-4 w-4" /> <span>Remove</span>
          </Button>
        {/if}
      </div>
    </div>
  </div>
{/if}
