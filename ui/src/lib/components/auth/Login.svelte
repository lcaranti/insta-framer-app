<script lang="ts">
  import { authState } from "$lib/auth.svelte.js";
  import { Button } from "$lib/components/ui/button/index.js";
</script>

<div
  class="h-svh w-full flex items-center justify-center bg-[#F5F5F7] text-[#1D1D1F] noise-overlay relative"
>
  <div
    class="max-w-md w-full mx-4 glass-heavy p-8 rounded-[24px] shadow-[0_8px_40px_rgba(0,0,0,0.08)] flex flex-col items-center text-center relative z-10 border border-white/40"
  >
    <div
      class="relative h-16 w-16 mb-6 rounded-[16px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_4px_16px_rgba(0,0,0,0.2),0_1px_4px_rgba(0,0,0,0.1)]"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        class="h-8 w-8 text-white"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <rect x="3" y="3" width="18" height="18" rx="3" />
        <path d="M3 9h18" />
        <path d="M9 3v18" />
      </svg>
    </div>

    <h1 class="text-2xl font-semibold tracking-tight text-[#1D1D1F] mb-2">
      Welcome to Margy
    </h1>
    <p class="text-[14px] text-[#86868B] mb-8 max-w-[280px]">
      Born for white social media photo margins. Raised to be your creative
      assistant.
    </p>

    {#if authState.error}
      <div
        class="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm break-words w-full"
      >
        {authState.error}
      </div>
    {/if}

    <Button
      class="w-full h-12 bg-[#1D1D1F] hover:bg-[#000000] text-white rounded-[14px] font-medium text-[15px] shadow-[0_2px_8px_rgba(0,0,0,0.12)] transition-all duration-300 cursor-pointer active:scale-[0.98]"
      onclick={() => authState.loginWithGoogle()}
    >
      <svg
        class="w-5 h-5 mr-3"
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
      Sign in with Google
    </Button>
  </div>
</div>

<style>
  :global(:root) {
    --glass-heavy: rgba(255, 255, 255, 0.85);
  }

  .glass-heavy {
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
    z-index: 1;
  }
</style>
