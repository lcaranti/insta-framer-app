<script lang="ts">
  import { MessageCircle } from "lucide-svelte";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState } from "$lib/state.svelte.js";
  import { authState } from "$lib/auth.svelte.js";
  import { Popover } from "bits-ui";

  function formatCost(usd: number): string {
    // Typical monthly spend is fractions of a cent, so two decimals would always show $0.00.
    return usd > 0 && usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(2)}`;
  }
</script>

<header class="sticky top-0 z-30 glass-heavy shadow-[0_1px_0_rgba(0,0,0,0.03),0_4px_16px_rgba(0,0,0,0.02)] shrink-0">
  <div class="flex items-center justify-between px-5 py-3 lg:px-8 lg:py-3.5">
    <div class="flex items-center gap-3">
      <div class="relative h-8 w-8 rounded-[10px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)]">
        <svg viewBox="0 0 24 24" fill="none" class="h-[18px] w-[18px] text-white" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="3" />
          <path d="M3 9h18" />
          <path d="M9 3v18" />
        </svg>
      </div>
      <div class="flex flex-col leading-none">
        <h1 class="font-serif text-[20px] tracking-[-0.01em] text-[#1D1D1F] leading-none">Margy<span class="text-[#FF6B4A]">.</span></h1>
        <p class="text-[9px] text-[#86868B] font-medium uppercase tracking-[0.22em] mt-1">Creative Assistant</p>
      </div>
    </div>

    <div class="flex items-center gap-2">
      <div class="hidden md:flex items-center gap-1.5">
        {#if appState.uploadedImages.length > 0}
          <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium text-[#86868B] bg-black/[0.035] border border-black/[0.04]">
            <span class="h-1 w-1 rounded-full bg-[#86868B]/50"></span>
            {appState.uploadedImages.length} uploaded
          </span>
        {/if}
        {#if appState.framedImages.length > 0}
          <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium text-white bg-[#FF6B4A] shadow-[0_1px_0_rgba(255,255,255,0.2)_inset,0_2px_6px_rgba(255,107,74,0.3)]">
            <span class="h-1 w-1 rounded-full bg-white/80"></span>
            {appState.framedImages.length} framed
          </span>
        {/if}
      </div>

      {#if appState.uploadedImages.length > 0 || appState.framedImages.length > 0}
        <div class="hidden md:block h-4 w-px bg-black/[0.08]"></div>
      {/if}

      <Button
        variant="ghost"
        size="sm"
        onclick={() => appState.toggleChat()}
        class="h-8 gap-1.5 rounded-full px-3 text-[13px] font-medium transition-all duration-200 {appState.chatOpen
          ? 'bg-[#1D1D1F] text-white hover:bg-black/90 hover:text-white'
          : 'text-[#86868B] hover:text-[#1D1D1F] hover:bg-black/[0.05]'}"
      >
        <MessageCircle class="h-3.5 w-3.5" />
        <span class="hidden sm:inline">Chat</span>
      </Button>

      <div class="h-4 w-px bg-black/[0.08] mx-1"></div>

      {#if authState.user}
        <Popover.Root onOpenChange={(open) => open && appState.loadUsage()}>
          <Popover.Trigger
            class="h-8 flex items-center gap-2 pl-1 pr-3 rounded-full hover:bg-black/[0.05] transition-colors"
            title="Account & usage"
          >
            {#if authState.user.photoURL}
              <img src={authState.user.photoURL} alt="Profile" class="w-6 h-6 rounded-full ring-1 ring-black/[0.06]" />
            {:else}
              <div class="w-6 h-6 rounded-full bg-[#1D1D1F] flex items-center justify-center text-white text-[10px] uppercase font-medium ring-1 ring-black/[0.06]">
                {authState.user.email?.charAt(0) || "U"}
              </div>
            {/if}
            <span class="hidden sm:inline text-[13px] font-medium text-[#1D1D1F]">Account</span>
          </Popover.Trigger>
          <Popover.Portal>
            <Popover.Content
              align="end"
              sideOffset={8}
              class="z-50 w-64 rounded-2xl bg-white p-4 shadow-[0_8px_32px_rgba(0,0,0,0.12),0_1px_2px_rgba(0,0,0,0.06)] ring-1 ring-black/[0.06]"
            >
              <p class="text-[12px] text-[#86868B] truncate">{authState.user.email}</p>

              <div class="mt-3 space-y-2">
                <p class="text-[10px] uppercase tracking-[0.18em] text-[#86868B] font-medium">Today</p>
                {#if appState.usage}
                  <div class="flex justify-between text-[13px] text-[#1D1D1F]">
                    <span>Photos</span>
                    <span class="tabular-nums">{appState.usage.today.images_used} / {appState.usage.today.images_limit}</span>
                  </div>
                  <div class="flex justify-between text-[13px] text-[#1D1D1F]">
                    <span>Chats</span>
                    <span class="tabular-nums">{appState.usage.today.chats_used} / {appState.usage.today.chats_limit}</span>
                  </div>

                  <p class="pt-2 text-[10px] uppercase tracking-[0.18em] text-[#86868B] font-medium">This month</p>
                  <div class="flex justify-between text-[13px] text-[#1D1D1F]">
                    <span>Estimated AI cost</span>
                    <span class="tabular-nums">≈ {formatCost(appState.usage.month.cost_usd)}</span>
                  </div>
                  <p class="text-[11px] text-[#86868B]">Estimate from token usage, not an exact bill.</p>
                {:else if appState.usageError}
                  <p class="text-[13px] text-[#86868B]">Couldn't load usage right now.</p>
                {:else}
                  <p class="text-[13px] text-[#86868B]">Loading…</p>
                {/if}
              </div>

              <button
                class="mt-4 w-full h-8 rounded-full text-[13px] font-medium text-[#1D1D1F] bg-black/[0.04] hover:bg-black/[0.08] transition-colors"
                onclick={() => authState.logout()}
              >
                Sign out
              </button>
            </Popover.Content>
          </Popover.Portal>
        </Popover.Root>
      {/if}
    </div>
  </div>
  <div class="h-px bg-gradient-to-r from-transparent via-black/[0.06] to-transparent"></div>
</header>
