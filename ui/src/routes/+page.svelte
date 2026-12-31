<script lang="ts">
  import { onMount } from "svelte";
  import { fade, fly } from "svelte/transition";
  import { backOut } from "svelte/easing";
  import { appState } from "$lib/state.svelte.js";

  import Header from "$lib/components/layout/Header.svelte";
  import UploadZone from "$lib/components/workspace/UploadZone.svelte";
  import Gallery from "$lib/components/workspace/Gallery.svelte";
  import ActionBar from "$lib/components/workspace/ActionBar.svelte";
  import ChatPanel from "$lib/components/chat/ChatPanel.svelte";
  import Lightbox from "$lib/components/layout/Lightbox.svelte";

  let workspaceContainerRef: HTMLElement | null = $state(null);
  let chatScrollRef: HTMLElement | null = $state(null);
  let containerWidth = $state(0);

  onMount(() => {
    appState.warmupBackend();
    const checkMobile = () => (appState.isMobile = window.innerWidth < 1024);
    checkMobile();
    window.addEventListener("resize", checkMobile);

    let observer: ResizeObserver | null = null;
    if (workspaceContainerRef) {
      observer = new ResizeObserver(([entry]) => {
        containerWidth = entry.contentRect.width;
      });
      observer.observe(workspaceContainerRef);
    }

    return () => {
      window.removeEventListener("resize", checkMobile);
      if (observer) observer.disconnect();
    };
  });
</script>

<div class="h-svh flex flex-col bg-[#F5F5F7] text-[#1D1D1F] noise-overlay relative">
  <Header />

  <div class="flex flex-1 min-h-0 overflow-hidden relative">
    <main class="flex-1 flex flex-col min-h-0 overflow-hidden relative" bind:this={workspaceContainerRef}>
      <div class="flex-1 overflow-y-auto scrollbar-hide">
        <div class="p-4 lg:p-5">
          <UploadZone {containerWidth} />
        </div>
        <div class="p-4 lg:p-5 mt-4">
          <Gallery {containerWidth} />
        </div>
      </div>
      
      <ActionBar {chatScrollRef} />
    </main>

    {#if !appState.isMobile && appState.chatOpen}
      <aside transition:fly={{ x: 20, duration: 250 }} class="w-[340px] xl:w-[380px] border-l border-black/[0.04] glass bg-white/50 flex flex-col min-h-0 shadow-[-4px_0_16px_rgba(0,0,0,0.02)] relative z-20 shrink-0">
        <ChatPanel bind:chatScrollRef />
      </aside>
    {/if}

    {#if appState.isMobile && appState.chatOpen}
      <div transition:fade={{ duration: 200 }} class="fixed inset-0 bg-black/40 z-40 backdrop-blur-sm" onclick={() => (appState.chatOpen = false)} role="button" tabindex="0" onkeydown={(e) => e.key === "Escape" && (appState.chatOpen = false)}></div>
      <div transition:fly={{ y: "100%", duration: 300, easing: backOut }} class="fixed bottom-0 left-0 right-0 h-[85svh] bg-white/90 backdrop-blur-2xl rounded-t-[28px] z-50 flex flex-col shadow-[0_-10px_40px_rgba(0,0,0,0.15)] border border-white/20">
        <div class="w-10 h-1.5 rounded-full bg-black/10 mx-auto mt-3 mb-2 shrink-0"></div>
        <div class="flex-1 min-h-0 relative">
          <ChatPanel bind:chatScrollRef />
        </div>
      </div>
    {/if}
  </div>
</div>

<Lightbox />

<style>
  :global(:root) {
    --glass: rgba(255, 255, 255, 0.6);
    --glass-border: rgba(255, 255, 255, 0.3);
    --glass-heavy: rgba(255, 255, 255, 0.85);
  }

  :global(.glass) {
    background: var(--glass);
    backdrop-filter: blur(40px) saturate(1.8);
    -webkit-backdrop-filter: blur(40px) saturate(1.8);
  }
  :global(.glass-heavy) {
    background: var(--glass-heavy);
    backdrop-filter: blur(60px) saturate(2);
    -webkit-backdrop-filter: blur(60px) saturate(2);
  }
  .noise-overlay::before {
    content: "";
    position: absolute;
    inset: 0;
    opacity: 0.02;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
    pointer-events: none;
    border-radius: inherit;
    z-index: 100;
  }

  @keyframes float {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-4px); }
  }
  @keyframes breathe {
    0%, 100% { opacity: 0.6; }
    50% { opacity: 1; }
  }
  :global(.animate-float) {
    animation: float 4s ease-in-out infinite;
  }
  :global(.animate-breathe) {
    animation: breathe 3s ease-in-out infinite;
  }
  :global(.scrollbar-hide::-webkit-scrollbar) {
    display: none;
  }
  :global(.scrollbar-hide) {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
</style>
