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
        class="relative flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#1D1D1F] text-white text-[13px] font-medium tracking-[-0.02em] shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)] transition-all duration-300 hover:shadow-[0_4px_20px_rgba(0,0,0,0.2)] hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 disabled:hover:shadow-none"
      >
        {#if appState.isProcessing}
          <Loader2 class="h-3.5 w-3.5 animate-spin" />
        {:else}
          <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5 text-[#FF6B4A]" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
          </svg>
        {/if}
        <span>{appState.isProcessing ? "Processing..." : "Analyze & Frame"}</span>
        {#if !appState.isProcessing}
          <span class="ml-0.5 text-white/50 bg-white/10 px-1.5 rounded-md text-[11px]">
            {appState.uploadedImages.length}
          </span>
        {/if}
      </button>
    </div>
  </div>
{/if}
