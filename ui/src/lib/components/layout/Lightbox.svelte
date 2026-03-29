<script lang="ts">
  import { X, Download } from "lucide-svelte";
  import { fade, scale } from "svelte/transition";
  import { backOut } from "svelte/easing";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";
  import { downloadImage } from "$lib/appUtils.js";
</script>

{#if appState.lightboxImage}
  <div
    class="fixed inset-0 z-[100] bg-black/95 backdrop-blur-xl flex items-center justify-center p-4 sm:p-10"
    transition:fade={{ duration: 200 }}
    onclick={() => (appState.lightboxImage = null)}
    role="button"
    tabindex="0"
    onkeydown={(e) => e.key === "Escape" && (appState.lightboxImage = null)}
  >
    <button
      class="absolute top-6 right-6 h-10 w-10 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-white/70 hover:text-white transition-colors"
      onclick={() => (appState.lightboxImage = null)}
    >
      <X class="h-5 w-5" />
    </button>
    <div
      class="relative max-w-5xl max-h-[85vh] w-full h-full flex flex-col items-center justify-center"
      onclick={(e) => e.stopPropagation()}
      role="presentation"
      onkeydown={(e) => e.stopPropagation()}
    >
      <img
        src={appState.lightboxImage.url}
        alt={appState.lightboxImage.label}
        class="max-w-full max-h-full object-contain rounded-lg shadow-2xl"
        in:scale={{ duration: 300, start: 0.95, easing: backOut }}
        crossorigin="anonymous"
      />
      <div class="absolute bottom-[-60px] sm:bottom-6 left-1/2 -translate-x-1/2">
        <Button
          variant="secondary"
          class="rounded-full px-6 py-6 bg-white/15 hover:bg-white/25 text-white border border-white/10 backdrop-blur-md transition-all gap-2"
          onclick={() => downloadImage(appState.lightboxImage!.url, appState.lightboxImage!.label)}
        >
          <Download class="h-4 w-4" /> Download Post
        </Button>
      </div>
    </div>
  </div>
{/if}
