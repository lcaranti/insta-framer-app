<script lang="ts">
	import "../app.css";
	import favicon from "$lib/assets/favicon.svg";
	import { authState } from "$lib/auth.svelte.js";
	import Login from "$lib/components/auth/Login.svelte";

	let { children } = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<title>Margy</title>
	<meta
		name="viewport"
		content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0"
	/>
</svelte:head>

{#if authState.loading}
	<div class="h-[100dvh] w-full flex items-center justify-center bg-[#F5F5F7]">
		<div class="w-8 h-8 rounded-full border-2 border-[#1D1D1F]/20 border-t-[#1D1D1F] animate-spin"></div>
	</div>
{:else if !authState.isAuthenticated}
	<Login />
{:else}
	<div class="h-[100dvh] w-full bg-background text-foreground flex flex-col items-center overflow-hidden">
		<div class="w-full max-w-4xl flex-1 min-h-0 border-x border-border/50 shadow-sm overflow-hidden flex flex-col relative bg-card/50">
			{@render children()}
		</div>
	</div>
{/if}
