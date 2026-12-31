<script lang="ts">
	import "../app.css";
	import { authState } from "$lib/auth.svelte.js";
	import Login from "$lib/components/auth/Login.svelte";
	import Lightbox from "$lib/components/layout/Lightbox.svelte";

	let { children } = $props();
</script>

<svelte:head>
	<title>Margy</title>
	<meta
		name="viewport"
		content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0"
	/>
</svelte:head>

{#if authState.loading}
	<div class="h-[100dvh] w-full flex items-center justify-center bg-[#F5F5F7] relative overflow-hidden">
		<div class="absolute inset-0 pointer-events-none" aria-hidden="true">
			<div class="absolute -top-40 -left-32 w-[500px] h-[500px] rounded-full bg-[#FF6B4A]/15 blur-[100px]"></div>
			<div class="absolute -bottom-40 -right-32 w-[500px] h-[500px] rounded-full bg-[#FBF7F2] blur-[100px]"></div>
		</div>
		<div class="relative flex flex-col items-center gap-4">
			<div class="w-8 h-8 rounded-full border-2 border-[#1D1D1F]/15 border-t-[#1D1D1F] animate-spin"></div>
			<span class="font-serif italic text-[13px] text-[#86868B]">preparing your canvas…</span>
		</div>
	</div>
{:else if !authState.isAuthenticated}
	<Login />
{:else}
	<div class="h-[100dvh] w-full bg-[#F5F5F7] text-foreground flex flex-col items-center overflow-hidden relative">
		<div class="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
			<div class="absolute -top-48 -left-40 w-[520px] h-[520px] rounded-full bg-[#FF6B4A]/[0.07] blur-[120px]"></div>
			<div class="absolute -bottom-40 -right-40 w-[480px] h-[480px] rounded-full bg-[#FBF7F2] blur-[100px]"></div>
		</div>
		<div class="relative w-full max-w-4xl flex-1 min-h-0 border-x border-black/[0.04] shadow-[0_0_60px_-20px_rgba(0,0,0,0.08)] overflow-hidden flex flex-col bg-white/40 backdrop-blur-xl">
			{@render children()}
		</div>
	</div>
	<!-- Mounted outside the backdrop-blur column: backdrop-filter makes an ancestor the containing
	     block for position:fixed, which would trap the viewer inside the centered column on desktop. -->
	<Lightbox />
{/if}
