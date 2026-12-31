<script lang="ts">
  import { Plus, Loader2, X } from "lucide-svelte";
  import { Button } from "$lib/components/ui/button/index.js";
  import { appState, MAX_WORKSPACE_IMAGES } from "$lib/state.svelte.js";
  import { computeJustifiedRows } from "$lib/appUtils.js";

  let { containerWidth }: { containerWidth: number } = $props();

  let fileInputRef: HTMLInputElement | null = $state(null);
  let isDragging = $state(false);

  let GAP = 6;
  let targetRowHeight = $derived(appState.isMobile ? 120 : 180);

  let allUploadedLoaded = $derived(
    appState.uploadedImages.every((i) => appState.aspectRatios[i.id]),
  );
  let uploadedDataForGrid = $derived(
    appState.uploadedImages.map((img) => ({
      id: img.id,
      aspectRatio: appState.aspectRatios[img.id] || 1,
    })),
  );
  let uploadedRows = $derived(
    allUploadedLoaded
      ? computeJustifiedRows(
          uploadedDataForGrid,
          containerWidth,
          targetRowHeight,
          GAP,
        )
      : [],
  );

  function handleDragOver(e: DragEvent) {
    e.preventDefault();
    isDragging = true;
  }
  function handleDragLeave(e: DragEvent) {
    e.preventDefault();
    isDragging = false;
  }
  function handleDrop(e: DragEvent) {
    e.preventDefault();
    isDragging = false;
    if (e.dataTransfer?.files.length) {
      appState.handleFilesSelected(e.dataTransfer.files);
    }
  }

  function handleFileInput(e: Event) {
    const target = e.target as HTMLInputElement;
    if (target.files && target.files.length > 0) {
      appState.handleFilesSelected(target.files);
      target.value = "";
    }
  }

  $effect(() => {
    const missing = appState.uploadedImages.filter((img) => !appState.aspectRatios[img.id]);
    if (missing.length === 0) return;

    missing.forEach((img) => {
      const el = new Image();
      el.crossOrigin = "anonymous";
      el.onload = () => {
        appState.aspectRatios[img.id] = el.naturalWidth / el.naturalHeight;
      };
      el.onerror = () => {
        appState.aspectRatios[img.id] = 1;
      };
      el.src = img.previewUrl;
    });
  });
</script>

{#if appState.uploadedImages.length === 0}
  <div class="flex flex-col items-center justify-center flex-1 p-6 lg:p-12 mb-8">
    <div class="flex items-center gap-3 mb-6">
      <span class="font-serif text-[13px] italic text-[#86868B]">01</span>
      <span class="h-px w-8 bg-[#1D1D1F]/20"></span>
      <span class="text-[10px] uppercase tracking-[0.24em] text-[#86868B] font-medium">Begin</span>
    </div>
    <h2 class="font-serif text-[38px] sm:text-[46px] leading-[1] tracking-[-0.02em] text-[#1D1D1F] text-center max-w-lg mb-3 text-balance">
      Bring your <span class="italic text-[#FF6B4A]">photos</span> in.
    </h2>
    <p class="text-[14px] text-[#86868B] text-center max-w-sm mb-8 leading-relaxed tracking-[-0.01em]">
      Drop a few images below and Margy will help you frame, caption, and compose them with care.
    </p>

    <div
      ondragover={handleDragOver}
      ondragleave={handleDragLeave}
      ondrop={handleDrop}
      onclick={() => fileInputRef?.click()}
      onkeydown={(e) => e.key === "Enter" && fileInputRef?.click()}
      role="button"
      tabindex="0"
      class="relative w-full max-w-lg aspect-[4/3] rounded-3xl cursor-pointer flex flex-col items-center justify-center gap-5 transition-all duration-500 overflow-hidden shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_24px_rgba(0,0,0,0.03)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_40px_rgba(0,0,0,0.06)] {isDragging
        ? 'bg-[#FF6B4A]/[0.04] scale-[1.01]'
        : 'bg-white/60 backdrop-blur-xl'}"
      style="border: {isDragging ? '1.5px dashed rgba(255, 107, 74, 0.4)' : '1.5px dashed rgba(0, 0, 0, 0.08)'}"
    >
      <!-- subtle inner aurora whisper -->
      <div class="pointer-events-none absolute -top-24 -right-24 w-64 h-64 rounded-full bg-[#FF6B4A]/[0.06] blur-3xl transition-opacity duration-500 {isDragging ? 'opacity-100' : 'opacity-60'}"></div>

      <input
        bind:this={fileInputRef}
        type="file"
        multiple
        accept="image/*"
        onchange={handleFileInput}
        class="sr-only"
        aria-label="Upload images"
      />

      <div class="relative h-14 w-14 rounded-2xl flex items-center justify-center transition-all duration-500 {isDragging ? 'bg-[#FF6B4A]/10 text-[#FF6B4A] scale-110' : 'bg-black/[0.03] text-[#86868B]'}">
        {#if appState.isUploading}
          <Loader2 class="h-6 w-6 animate-spin" />
        {:else}
          <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
        {/if}
      </div>

      <div class="text-center relative z-10">
        <p class="text-[15px] font-medium text-[#1D1D1F] tracking-[-0.02em]">
          {isDragging ? "Release to upload" : "Drop images or click to browse"}
        </p>
        <p class="text-[12px] text-[#86868B] mt-2 tracking-[0.12em] uppercase font-medium">
          PNG &middot; JPG &middot; WEBP &middot; up to 10MB
        </p>
      </div>
    </div>
  </div>
{:else}
  <div class="flex items-center justify-between mb-4">
    <div class="flex items-center gap-3">
      <span class="font-serif text-[12px] italic text-[#86868B]">01</span>
      <span class="h-px w-6 bg-[#1D1D1F]/15"></span>
      <h2 class="text-[10px] font-medium text-[#86868B] uppercase tracking-[0.22em]">
        Uploads &mdash; {appState.uploadedImages.length} / {MAX_WORKSPACE_IMAGES}
      </h2>
    </div>
    <Button
      variant="ghost"
      size="sm"
      class="h-7 gap-1 rounded-full px-2.5 text-[12px] text-[#86868B] hover:text-[#1D1D1F]"
      onclick={() => fileInputRef?.click()}
      disabled={appState.isUploading || appState.uploadedImages.length >= MAX_WORKSPACE_IMAGES}
    >
      <Plus class="h-3.5 w-3.5" /> Add
    </Button>
    <input
      bind:this={fileInputRef}
      type="file"
      multiple
      accept="image/*"
      onchange={handleFileInput}
      class="sr-only"
    />
  </div>

  {#if appState.uploadNotice}
    <p class="mb-3 text-[12px] text-[#FF6B4A] font-medium">{appState.uploadNotice}</p>
  {/if}

  <div
    role="region"
    aria-label="Image list drop zone"
    ondragover={handleDragOver}
    ondragleave={handleDragLeave}
    ondrop={handleDrop}
    class="rounded-2xl transition-all duration-300 {isDragging ? 'ring-1 ring-[#FF6B4A]/10 bg-[#FF6B4A]/[0.02]' : ''}"
  >
    {#each uploadedRows as row, rowIndex}
      <div class="flex" style="gap: {GAP}px; margin-bottom: {rowIndex < uploadedRows.length - 1 ? GAP : 0}px;">
        {#each row as item}
          {@const imgIndex = appState.uploadedImages.findIndex((i) => i.id === item.id)}
          {@const img = appState.uploadedImages[imgIndex]}
          {#if img}
            <div
              class="relative group overflow-hidden rounded-xl bg-black/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_24px_rgba(0,0,0,0.06)] transition-shadow duration-500"
              style="width: {item.width}px; height: {item.height}px; flex-shrink: 0;"
            >
              <button
                class="block h-full w-full cursor-zoom-in"
                onclick={() => (appState.lightbox = { source: "uploaded", index: imgIndex })}
                aria-label="View {img.file.name}"
              >
                <img
                  src={img.previewUrl}
                  alt="Uploaded preview"
                  class="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                />
              </button>
              <div class="pointer-events-none absolute inset-0 bg-transparent group-hover:bg-black/5 transition-all duration-300"></div>
              <!-- On touch devices removal happens inside the viewer, where the photo can be inspected first. -->
              <button
                onclick={() => appState.handleImageRemoved(img.id)}
                class="absolute top-2 right-2 h-6 w-6 rounded-full bg-white/70 backdrop-blur-xl hidden [@media(hover:hover)]:flex items-center justify-center opacity-0 group-hover:opacity-100 transition-all duration-200 hover:bg-[#FF3B30] hover:text-white shadow-sm"
                aria-label="Remove"
              >
                <X class="h-3 w-3" />
              </button>
            </div>
          {/if}
        {/each}
      </div>
    {/each}

    {#if !allUploadedLoaded}
      <div class="flex gap-1.5">
        {#each appState.uploadedImages as img}
          <div class="h-[160px] w-[160px] rounded-xl bg-black/[0.03] animate-pulse"></div>
        {/each}
      </div>
    {/if}
  </div>
{/if}
