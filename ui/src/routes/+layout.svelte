<script lang="ts">
	import "../app.css";
	import favicon from "$lib/assets/favicon.svg";

	let { children } = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<title>Insta Framer App</title>
	<meta
		name="viewport"
		content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0"
	/>
</svelte:head>

<div
	class="h-[100dvh] w-full bg-background text-foreground flex flex-col items-center overflow-hidden"
>
	<div
		class="w-full max-w-4xl flex-1 min-h-0 border-x border-border/50 shadow-sm overflow-hidden flex flex-col relative bg-card/50"
	>
		{@render children()}
	</div>
</div>
