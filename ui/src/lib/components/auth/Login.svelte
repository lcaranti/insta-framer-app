<script lang="ts">
  import { authState } from "$lib/auth.svelte.js";
  import { Button } from "$lib/components/ui/button/index.js";
</script>

<div
  class="h-svh w-full flex items-stretch bg-[#F5F5F7] text-[#1D1D1F] noise-overlay relative overflow-hidden"
>
  <!-- Aurora / mesh gradient backdrop -->
  <div class="absolute inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
    <div class="aurora aurora-1"></div>
    <div class="aurora aurora-2"></div>
    <div class="aurora aurora-3"></div>
    <div class="absolute inset-0 bg-gradient-to-br from-transparent via-transparent to-[#FBF7F2]/60"></div>
  </div>

  <!-- Hairline editorial frame corners -->
  <div class="pointer-events-none absolute inset-4 sm:inset-6 rounded-[28px] border border-black/[0.04] z-0"></div>

  <!-- Left: editorial hero (hidden on mobile) -->
  <div class="hidden lg:flex flex-1 flex-col justify-between p-10 xl:p-14 relative z-10">
    <div class="flex items-center gap-3">
      <div class="relative h-9 w-9 rounded-[11px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_2px_10px_rgba(0,0,0,0.12),0_1px_2px_rgba(0,0,0,0.06)]">
        <svg viewBox="0 0 24 24" fill="none" class="h-[18px] w-[18px] text-white" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="3" />
          <path d="M3 9h18" />
          <path d="M9 3v18" />
        </svg>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-[11px] uppercase tracking-[0.22em] text-[#86868B] font-medium">Margy Studio</span>
        <span class="h-px w-8 bg-[#86868B]/40"></span>
        <span class="text-[11px] uppercase tracking-[0.22em] text-[#86868B] font-medium">Est. 2024</span>
      </div>
    </div>

    <div class="max-w-xl">
      <div class="flex items-center gap-3 mb-6">
        <span class="font-serif text-[13px] italic text-[#86868B]">01</span>
        <span class="h-px w-10 bg-[#1D1D1F]/30"></span>
        <span class="text-[11px] uppercase tracking-[0.24em] text-[#86868B] font-medium">Welcome</span>
      </div>

      <h2 class="font-serif text-[88px] xl:text-[108px] leading-[0.92] tracking-[-0.03em] text-[#1D1D1F] text-balance">
        Every photo
        <br />
        deserves a
        <span class="relative inline-block">
          <span class="italic text-[#FF6B4A]">margin.</span>
          <svg class="absolute -bottom-2 left-0 w-full h-3 text-[#FF6B4A]/50" viewBox="0 0 200 12" fill="none" preserveAspectRatio="none" aria-hidden="true">
            <path d="M2 8 Q 50 2, 100 6 T 198 5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" fill="none" />
          </svg>
        </span>
      </h2>

      <p class="mt-8 text-[15px] leading-relaxed text-[#424245] max-w-md tracking-[-0.01em]">
        Born for photo margins. Raised to be your creative assistant —
        <span class="font-serif italic text-[#1D1D1F]">part designer, part artist,</span>
        always in your corner.
      </p>
    </div>

    <div class="flex items-end justify-between text-[11px] uppercase tracking-[0.24em] text-[#86868B] font-medium">
      <div class="flex items-center gap-3">
        <span class="relative flex h-1.5 w-1.5">
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#FF6B4A] opacity-50"></span>
          <span class="relative inline-flex rounded-full h-1.5 w-1.5 bg-[#FF6B4A]"></span>
        </span>
        <span>Canvas ready</span>
      </div>
      <span class="font-serif normal-case tracking-normal italic text-[13px] text-[#86868B]">
        No. 001 / Sign in
      </span>
    </div>
  </div>

  <!-- Right: glass sign-in card -->
  <div class="flex-1 flex items-center justify-center p-6 sm:p-10 relative z-10">
    <div
      class="w-full max-w-md glass-heavy p-8 sm:p-10 rounded-[28px] shadow-[0_1px_0_rgba(255,255,255,0.6)_inset,0_20px_60px_-20px_rgba(0,0,0,0.18),0_8px_30px_-10px_rgba(0,0,0,0.08)] flex flex-col relative border border-white/50"
    >
      <!-- Mobile brand mark -->
      <div class="lg:hidden flex items-center gap-3 mb-8">
        <div class="relative h-11 w-11 rounded-[13px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_4px_16px_rgba(0,0,0,0.2),0_1px_4px_rgba(0,0,0,0.1)]">
          <svg viewBox="0 0 24 24" fill="none" class="h-[22px] w-[22px] text-white" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="3" />
            <path d="M3 9h18" />
            <path d="M9 3v18" />
          </svg>
        </div>
        <div>
          <span class="font-serif text-[22px] leading-none tracking-tight text-[#1D1D1F]">Margy</span>
          <p class="text-[10px] uppercase tracking-[0.22em] text-[#86868B] font-medium mt-1">Creative Assistant</p>
        </div>
      </div>

      <div class="flex items-center gap-3 mb-5">
        <span class="font-serif text-[12px] italic text-[#86868B]">01</span>
        <span class="h-px w-8 bg-[#1D1D1F]/20"></span>
        <span class="text-[10px] uppercase tracking-[0.22em] text-[#86868B] font-medium">Sign in</span>
      </div>

      <h1 class="font-serif text-[40px] sm:text-[46px] leading-[1] tracking-[-0.02em] text-[#1D1D1F] mb-3">
        Welcome back to
        <span class="italic text-[#FF6B4A]">Margy.</span>
      </h1>
      <p class="text-[14px] leading-relaxed text-[#86868B] mb-9 max-w-[340px]">
        Sign in to continue composing, framing, and captioning with your personal creative assistant.
      </p>

      {#if authState.error}
        <div
          class="mb-5 p-3.5 bg-[#FF3B30]/5 border border-[#FF3B30]/20 rounded-2xl text-[#FF3B30] text-[13px] leading-snug break-words w-full"
        >
          {authState.error}
        </div>
      {/if}

      <Button
        class="group w-full h-12 bg-[#1D1D1F] hover:bg-black text-white rounded-[14px] font-medium text-[15px] shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_4px_16px_rgba(0,0,0,0.15),0_1px_3px_rgba(0,0,0,0.08)] transition-all duration-300 cursor-pointer active:scale-[0.98] hover:shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_8px_28px_rgba(0,0,0,0.22),0_2px_4px_rgba(0,0,0,0.08)]"
        onclick={() => authState.loginWithGoogle()}
      >
        <svg
          class="w-[18px] h-[18px] mr-3"
          viewBox="0 0 24 24"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
            fill="#4285F4"
          />
          <path
            d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
            fill="#34A853"
          />
          <path
            d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
            fill="#FBBC05"
          />
          <path
            d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
            fill="#EA4335"
          />
        </svg>
        <span>Continue with Google</span>
        <svg class="ml-auto w-4 h-4 opacity-60 group-hover:translate-x-0.5 transition-transform" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M5 12h14" />
          <path d="m13 6 6 6-6 6" />
        </svg>
      </Button>

      <div class="mt-8 flex items-center gap-3">
        <span class="h-px flex-1 bg-[#1D1D1F]/[0.06]"></span>
        <span class="font-serif italic text-[12px] text-[#86868B]">handcrafted in pixels</span>
        <span class="h-px flex-1 bg-[#1D1D1F]/[0.06]"></span>
      </div>

      <p class="mt-5 text-[11px] leading-relaxed text-[#86868B]/80 text-center">
        By continuing you agree to Margy&apos;s terms of creative collaboration.
      </p>
    </div>
  </div>
</div>

<style>
  :global(:root) {
    --glass-heavy: rgba(255, 255, 255, 0.72);
  }

  .glass-heavy {
    background: var(--glass-heavy);
    backdrop-filter: blur(60px) saturate(1.8);
    -webkit-backdrop-filter: blur(60px) saturate(1.8);
  }

  .noise-overlay::before {
    content: "";
    position: absolute;
    inset: 0;
    opacity: 0.025;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
    pointer-events: none;
    z-index: 2;
  }

  /* Aurora mesh gradient — signature flourish */
  .aurora {
    position: absolute;
    border-radius: 50%;
    filter: blur(90px);
    opacity: 0.55;
    will-change: transform;
  }
  .aurora-1 {
    width: 620px;
    height: 620px;
    top: -180px;
    left: -120px;
    background: radial-gradient(circle, rgba(255, 107, 74, 0.55) 0%, rgba(255, 107, 74, 0) 70%);
    animation: drift1 22s ease-in-out infinite;
  }
  .aurora-2 {
    width: 560px;
    height: 560px;
    bottom: -160px;
    right: -80px;
    background: radial-gradient(circle, rgba(255, 170, 120, 0.45) 0%, rgba(255, 170, 120, 0) 70%);
    animation: drift2 26s ease-in-out infinite;
  }
  .aurora-3 {
    width: 480px;
    height: 480px;
    top: 30%;
    left: 40%;
    background: radial-gradient(circle, rgba(251, 247, 242, 0.9) 0%, rgba(251, 247, 242, 0) 70%);
    animation: drift3 30s ease-in-out infinite;
  }

  @keyframes drift1 {
    0%, 100% { transform: translate(0, 0) scale(1); }
    50% { transform: translate(60px, 40px) scale(1.08); }
  }
  @keyframes drift2 {
    0%, 100% { transform: translate(0, 0) scale(1); }
    50% { transform: translate(-50px, -60px) scale(1.1); }
  }
  @keyframes drift3 {
    0%, 100% { transform: translate(0, 0) scale(1); opacity: 0.55; }
    50% { transform: translate(-40px, 30px) scale(0.95); opacity: 0.75; }
  }

  @media (prefers-reduced-motion: reduce) {
    .aurora { animation: none; }
  }
</style>
