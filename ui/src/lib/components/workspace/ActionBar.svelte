<script lang="ts">
  import { Trash2, MessageCircle, Loader2 } from "lucide-svelte";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";

  let { chatScrollRef }: { chatScrollRef: HTMLElement | null } = $props();
</script>

{#if appState.uploadedImages.length > 0}
  <div class="shrink-0 relative flex items-center justify-between px-5 py-4 glass-heavy shadow-[0_-1px_0_rgba(0,0,0,0.03),0_-4px_16px_rgba(0,0,0,0.02)] z-10">
    <div class="h-px absolute top-0 left-0 right-0 bg-black/[0.03]"></div>

    <Button
      variant="ghost"
      size="sm"
      onclick={() => appState.handleClearAll()}
      disabled={appState.isProcessing}
      class="h-8 gap-1.5 rounded-full px-3 text-[12px] text-[#86868B] hover:text-[#FF3B30] hover:bg-[#FF3B30]/10"
    >
      <Trash2 class="h-3 w-3" /> Clear
    </Button>

    <div class="flex items-center gap-3">
      {#if appState.framedImages.length > 0}
        <button
          onclick={() => appState.handleGenerateCaption(chatScrollRef)}
          disabled={appState.isProcessing}
          class="relative flex items-center gap-2 px-4 py-2 text-[13px] font-medium tracking-[-0.02em] text-[#1D1D1F] transition-all duration-300 hover:text-[#FF6B4A] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <MessageCircle class="h-3.5 w-3.5" />
          <span>Generate Caption</span>
        </button>
      {/if}
      <button
        onclick={() => appState.handleAnalyze(chatScrollRef)}
        disabled={appState.isProcessing}
        class="group relative flex items-center gap-2 pl-5 pr-4 py-2.5 rounded-full bg-[#1D1D1F] text-white text-[13px] font-medium tracking-[-0.02em] shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_2px_8px_rgba(0,0,0,0.12),0_1px_2px_rgba(0,0,0,0.06)] transition-all duration-300 hover:shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_6px_24px_rgba(0,0,0,0.22),0_2px_4px_rgba(0,0,0,0.08)] hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 disabled:hover:shadow-none overflow-hidden"
      >
        <span class="pointer-events-none absolute inset-0 bg-gradient-to-r from-transparent via-[#FF6B4A]/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500"></span>
        {#if appState.isProcessing}
          <Loader2 class="relative h-3.5 w-3.5 animate-spin" />
        {:else}
          <svg viewBox="0 0 24 24" fill="none" class="relative h-3.5 w-3.5 text-[#FF6B4A] drop-shadow-[0_0_6px_rgba(255,107,74,0.4)]" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
          </svg>
        {/if}
        <span class="relative">{appState.isProcessing ? "Processing" : "Analyze & Frame"}</span>
        {#if !appState.isProcessing}
          <span class="relative ml-1 text-white/60 bg-white/[0.08] px-1.5 py-0.5 rounded-md text-[11px] font-serif italic">
            {appState.uploadedImages.length}
          </span>
        {/if}
      </button>
    </div>
  </div>
{/if}
