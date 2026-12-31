<script lang="ts">
  import { X, Loader2, Send } from "lucide-svelte";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";
  import { marked } from "marked";
  import DOMPurify from "isomorphic-dompurify";
  import { formatTime } from "$lib/appUtils.js";
  import { fly } from "svelte/transition";
  import { backOut } from "svelte/easing";

  let { chatScrollRef = $bindable() }: { chatScrollRef: HTMLElement | null } = $props();

  function handleChatKeyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      appState.handleSendMessage(chatScrollRef);
    }
  }
</script>

<div class="flex flex-col h-full bg-transparent">
  <div class="flex items-center justify-between px-5 py-3.5 bg-white/30 backdrop-blur-md shrink-0">
    <div class="flex items-center gap-2.5">
      <div class="relative h-7 w-7 rounded-[9px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_2px_8px_rgba(0,0,0,0.12)]">
        <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5 text-white" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 8V4H8" />
          <rect width="16" height="12" x="4" y="8" rx="2" />
          <path d="M2 14h2" />
          <path d="M20 14h2" />
          <path d="M15 13v2" />
          <path d="M9 13v2" />
        </svg>
        <span class="absolute -bottom-0.5 -right-0.5 h-2 w-2 rounded-full bg-[#FF6B4A] ring-2 ring-white/80"></span>
      </div>
      <div class="flex flex-col leading-none">
        <p class="font-serif text-[17px] text-[#1D1D1F] tracking-[-0.01em] leading-none">
          Margy<span class="italic text-[#FF6B4A]">.</span>
        </p>
        <div class="flex items-center gap-1.5 mt-1">
          <div class="h-1 w-1 rounded-full bg-green-500 shadow-[0_0_6px_rgba(34,197,94,0.6)]"></div>
          <p class="text-[9px] text-[#86868B] font-medium uppercase tracking-[0.22em]">
            Always listening
          </p>
        </div>
      </div>
    </div>
    {#if appState.isMobile}
      <button
        onclick={() => (appState.chatOpen = false)}
        class="h-8 w-8 flex items-center justify-center rounded-full bg-black/5 text-black/50 hover:bg-black/10 hover:text-black"
      >
        <X class="h-4 w-4" />
      </button>
    {/if}
  </div>
  <div class="h-px bg-black/[0.04] shrink-0"></div>

  <div class="flex-1 overflow-y-auto w-full relative" bind:this={chatScrollRef}>
    <div class="p-4 flex flex-col gap-3">
      {#each appState.messages as msg, i}
        {@const isLastOfSender =
          i === appState.messages.length - 1 || appState.messages[i + 1].role !== msg.role}

        {#if msg.content.startsWith("Analyzing ")}
          <div class="flex justify-center my-2">
            <span class="text-[11px] text-[#86868B] bg-black/5 px-2 py-1 rounded-full">{msg.content}</span>
          </div>
        {:else}
          <div
            class="flex w-full {msg.role === 'user' ? 'justify-end' : 'justify-start'}"
            in:fly={{ y: 10, duration: 300, easing: backOut }}
          >
            <div class="flex flex-col gap-1 {msg.role === 'user' ? 'items-end' : 'items-start'} max-w-[88%]">
              <div
                class="px-4 py-3 text-[14px] leading-relaxed shadow-sm {msg.role === 'assistant'
                  ? 'bg-white border border-black/[0.04] text-[#1D1D1F] rounded-2xl rounded-tl-md markdown-content'
                  : 'bg-[#1D1D1F] text-white rounded-2xl rounded-tr-md whitespace-pre-wrap shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_2px_8px_rgba(0,0,0,0.12)]'}"
              >
                {#if msg.role === 'assistant'}
                  <!-- eslint-disable-next-line svelte/no-at-html-tags -->
                  {@html DOMPurify.sanitize(marked.parse(msg.content) as string)}
                {:else}
                  {msg.content}
                {/if}
              </div>
              {#if isLastOfSender}
                <span class="text-[10px] text-[#86868B] px-1 font-medium">{formatTime(msg.timestamp)}</span>
              {/if}
            </div>
          </div>
        {/if}
      {/each}

      {#if appState.isSending || appState.isProcessing}
        <div class="flex justify-start">
          <div class="bg-white border border-black/[0.03] shadow-sm rounded-2xl rounded-tl-md px-4 py-2.5 flex items-center gap-2.5 min-h-10">
            <div class="flex items-center gap-1.5 shrink-0">
              <div class="h-1.5 w-1.5 rounded-full bg-[#FF6B4A]/70 animate-bounce" style="animation-delay: 0ms"></div>
              <div class="h-1.5 w-1.5 rounded-full bg-[#FF6B4A]/50 animate-bounce" style="animation-delay: 150ms"></div>
              <div class="h-1.5 w-1.5 rounded-full bg-[#FF6B4A]/30 animate-bounce" style="animation-delay: 300ms"></div>
            </div>
            {#if appState.agentStatus}
              <span class="text-[12px] text-[#86868B] font-medium">{appState.agentStatus}</span>
            {/if}
          </div>
        </div>
      {/if}
    </div>
  </div>

  <div class="p-3 shrink-0 bg-white/50 backdrop-blur-md">
    <div class="flex items-end gap-2 rounded-2xl bg-white border border-black/[0.05] p-1.5 transition-all focus-within:shadow-[0_2px_12px_rgba(0,0,0,0.06)] focus-within:border-black/10 relative z-10">
      <textarea
        bind:value={appState.inputMessage}
        onkeydown={handleChatKeyDown}
        placeholder="Ask me to tweak styles..."
        disabled={appState.isSending}
        rows="1"
        class="flex-1 bg-transparent px-3 py-2 text-[14px] outline-none resize-none min-h-[38px] max-h-[120px] font-medium text-[#1D1D1F] placeholder:text-[#86868B]/60 scrollbar-hide"
      ></textarea>
      <Button
        size="icon"
        onclick={() => appState.handleSendMessage(chatScrollRef)}
        disabled={!appState.inputMessage.trim() || appState.isSending}
        class="h-9 w-9 rounded-[10px] bg-[#1D1D1F] hover:bg-black/90 text-white shadow-sm transition-all active:scale-95 disabled:opacity-30 shrink-0 mb-0.5 mr-0.5"
      >
        {#if appState.isSending}
          <Loader2 class="h-4 w-4 animate-spin" />
        {:else}
          <Send class="h-4 w-4" />
        {/if}
      </Button>
    </div>
    <div class="flex items-center justify-center gap-2 mt-2 pb-safe">
      <span class="h-px w-6 bg-[#86868B]/20"></span>
      <p class="text-[9px] text-[#86868B]/70 font-medium tracking-[0.24em] uppercase">
        Powered by Gemini <span class="font-serif normal-case tracking-normal italic text-[10px]">&times;</span> V0
      </p>
      <span class="h-px w-6 bg-[#86868B]/20"></span>
    </div>
  </div>
</div>

<style>
  .pb-safe {
    padding-bottom: env(safe-area-inset-bottom);
  }
  :global(.scrollbar-hide::-webkit-scrollbar) {
    display: none;
  }
  :global(.scrollbar-hide) {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }

  /* Markdown Content Styles */
  :global(.markdown-content > :first-child) {
    margin-top: 0;
  }
  :global(.markdown-content > :last-child) {
    margin-bottom: 0;
  }
  :global(.markdown-content h1),
  :global(.markdown-content h2),
  :global(.markdown-content h3),
  :global(.markdown-content h4) {
    font-weight: 600;
    color: #1D1D1F;
    letter-spacing: -0.01em;
    line-height: 1.35;
    margin-top: 1.1em;
    margin-bottom: 0.45em;
  }
  :global(.markdown-content h1) {
    font-size: 1.15em;
  }
  :global(.markdown-content h2) {
    font-size: 1.05em;
  }
  :global(.markdown-content h3) {
    font-size: 0.95em;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #6E6E73;
    padding-top: 0.65em;
    border-top: 1px solid rgba(0, 0, 0, 0.05);
  }
  :global(.markdown-content > h3:first-child) {
    padding-top: 0;
    border-top: none;
  }
  :global(.markdown-content h4) {
    font-size: 0.95em;
  }
  :global(.markdown-content p) {
    margin-bottom: 0.7em;
  }
  :global(.markdown-content strong) {
    font-weight: 600;
    color: #1D1D1F;
  }
  :global(.markdown-content em) {
    font-style: italic;
  }
  :global(.markdown-content ul) {
    list-style-type: disc;
    padding-left: 1.25em;
    margin-bottom: 0.8em;
  }
  :global(.markdown-content ol) {
    list-style-type: decimal;
    padding-left: 1.35em;
    margin-bottom: 0.8em;
  }
  :global(.markdown-content li) {
    margin-bottom: 0.45em;
  }
  :global(.markdown-content li:last-child) {
    margin-bottom: 0;
  }
  :global(.markdown-content li > p) {
    margin-bottom: 0.35em;
  }
  :global(.markdown-content hr) {
    border: 0;
    border-top: 1px solid rgba(0, 0, 0, 0.08);
    margin: 0.9em 0;
  }
  :global(.markdown-content blockquote) {
    border-left: 2px solid rgba(255, 107, 74, 0.5);
    padding-left: 0.75em;
    color: #515154;
    margin: 0.75em 0;
  }
  :global(.markdown-content code) {
    background-color: rgba(0, 0, 0, 0.05);
    padding: 0.1em 0.3em;
    border-radius: 0.25em;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
    font-size: 0.9em;
  }
  :global(.markdown-content pre) {
    background-color: rgba(0, 0, 0, 0.05);
    padding: 0.75em;
    border-radius: 0.5em;
    overflow-x: auto;
    margin-bottom: 0.7em;
  }
  :global(.markdown-content pre code) {
    background-color: transparent;
    padding: 0;
    font-size: 1em;
  }
</style>
