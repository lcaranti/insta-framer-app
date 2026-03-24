<script lang="ts">
  import { Button } from "$lib/components/ui/button/index.js";
  import { ScrollArea } from "$lib/components/ui/scroll-area/index.js";
  import {
    Avatar,
    AvatarFallback,
    AvatarImage,
  } from "$lib/components/ui/avatar/index.js";
  import {
    MessageCircle,
    Plus,
    Loader2,
    X,
    Maximize2,
    Download,
    Send,
    Trash2,
  } from "lucide-svelte";
  import { onMount, tick, onDestroy } from "svelte";
  import { fade, fly, scale } from "svelte/transition";
  import { backOut } from "svelte/easing";
  import { marked } from "marked";
  import DOMPurify from "isomorphic-dompurify";

  type Message = {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
  };

  type UploadedImage = {
    id: string;
    file: File;
    previewUrl: string;
    aspectRatio?: number;
  };

  type FramedImage = {
    id: string;
    url: string;
    label: string;
  };

  // State
  let chatOpen = $state(false);
  let isMobile = $state(false);
  let uploadedImages = $state<UploadedImage[]>([]);
  let framedImages = $state<FramedImage[]>([]);
  let isProcessing = $state(false);
  let isUploading = $state(false);
  let isSending = $state(false);
  let lightboxImage = $state<FramedImage | null>(null);
  let inputMessage = $state("");

  let messages = $state<Message[]>([
    {
      id: "msg-1",
      role: "assistant",
      content:
        "Hi there. Upload some photos to the workspace, and I'll help you frame them for Instagram. You can also ask me to tweak styles or try different layouts.",
      timestamp: new Date(),
    },
  ]);

  // DOM Refs
  let fileInputRef: HTMLInputElement | null = $state(null);
  let chatScrollRef: HTMLElement | null = $state(null);
  let workspaceContainerRef: HTMLDivElement;

  const API_BASE_URL = "http://localhost:8000/api";

  // Check mobile on mount
  onMount(() => {
    const checkMobile = () => (isMobile = window.innerWidth < 1024);
    checkMobile();
    window.addEventListener("resize", checkMobile);
    return () => window.removeEventListener("resize", checkMobile);
  });

  // Aspect Ratio observer logic
  let aspectRatios = $state<Record<string, number>>({});
  $effect(() => {
    const missing = uploadedImages.filter((img) => !aspectRatios[img.id]);
    if (missing.length === 0) return;

    missing.forEach((img) => {
      const el = new Image();
      el.crossOrigin = "anonymous";
      el.onload = () => {
        aspectRatios[img.id] = el.naturalWidth / el.naturalHeight;
      };
      el.onerror = () => {
        aspectRatios[img.id] = 1;
      };
      el.src = img.previewUrl;
    });
  });

  // Aspect Ratio observer logic for Framed Images
  let framedAspectRatios = $state<Record<string, number>>({});
  $effect(() => {
    const missing = framedImages.filter((img) => !framedAspectRatios[img.id]);
    if (missing.length === 0) return;

    missing.forEach((img) => {
      const el = new Image();
      el.crossOrigin = "anonymous";
      el.onload = () => {
        framedAspectRatios[img.id] = el.naturalWidth / el.naturalHeight;
      };
      el.onerror = () => {
        framedAspectRatios[img.id] = 1;
      };
      el.src = img.url;
    });
  });

  // Track container width for justified grid
  let containerWidth = $state(0);
  onMount(() => {
    if (!workspaceContainerRef) return;
    const observer = new ResizeObserver(([entry]) => {
      containerWidth = entry.contentRect.width;
    });
    observer.observe(workspaceContainerRef);
    return () => observer.disconnect();
  });

  // Justified Row Computation Algorithm
  function computeJustifiedRows(
    images: { id: string; aspectRatio: number }[],
    cWidth: number,
    targetRowHeight: number,
    gap: number,
  ) {
    if (cWidth <= 0 || images.length === 0) return [];
    const rows: { id: string; width: number; height: number }[][] = [];
    let currentRow: { id: string; aspectRatio: number }[] = [];
    let currentRowAR = 0;

    for (const img of images) {
      currentRow.push(img);
      currentRowAR += img.aspectRatio;
      const totalGap = (currentRow.length - 1) * gap;
      const rowHeight = (cWidth - totalGap) / currentRowAR;

      if (rowHeight <= targetRowHeight) {
        rows.push(
          currentRow.map((item) => ({
            id: item.id,
            width: item.aspectRatio * rowHeight,
            height: rowHeight,
          })),
        );
        currentRow = [];
        currentRowAR = 0;
      }
    }

    if (currentRow.length > 0) {
      rows.push(
        currentRow.map((item) => ({
          id: item.id,
          width: item.aspectRatio * targetRowHeight,
          height: targetRowHeight,
        })),
      );
    }
    return rows;
  }

  // --- Handlers ---
  function handleToggleChat() {
    chatOpen = !chatOpen;
  }

  function handleFilesSelected(files: FileList | File[]) {
    const fileArray = Array.from(files).filter((f) =>
      f.type.startsWith("image/"),
    );
    const newImages: UploadedImage[] = fileArray.map((file) => ({
      id: `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }));
    uploadedImages = [...uploadedImages, ...newImages];
  }

  function handleFileInput(e: Event) {
    const target = e.target as HTMLInputElement;
    if (target.files && target.files.length > 0) {
      handleFilesSelected(target.files);
      target.value = "";
    }
  }

  function handleImageRemoved(id: string) {
    const img = uploadedImages.find((i) => i.id === id);
    if (img) URL.revokeObjectURL(img.previewUrl);
    uploadedImages = uploadedImages.filter((i) => i.id !== id);
  }

  function handleClearAll() {
    uploadedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    uploadedImages = [];
    framedImages = [];
  }

  // Drag and drop state
  let isDragging = $state(false);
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
      handleFilesSelected(e.dataTransfer.files);
    }
  }

  // Utility
  async function downloadImage(url: string, filename: string) {
    try {
      const response = await fetch(url);
      const blob = await response.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename || "framed-image.png";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error("Download failed:", error);
    }
  }

  async function scrollChatToBottom() {
    await tick();
    if (chatScrollRef) {
      chatScrollRef.scrollTop = chatScrollRef.scrollHeight;
    }
  }

  // --- API Calls ---
  async function handleAnalyze() {
    if (uploadedImages.length === 0 || isProcessing) return;

    isProcessing = true;
    framedImages = [];

    let promptSuffix = "Please analyze and frame these images for Instagram.";

    try {
      // 1. Upload files
      const formData = new FormData();
      for (const img of uploadedImages) {
        formData.append("files", img.file);
      }

      const uploadResp = await fetch(`${API_BASE_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      if (!uploadResp.ok) throw new Error("Failed to upload files");
      const uploadData = await uploadResp.json();
      promptSuffix = uploadData.message;

      // 2. Add System message indicating processing
      const sysMsgId = `sys-${Date.now()}`;
      messages.push({
        id: sysMsgId,
        role: "user",
        content: `Analyzing ${uploadedImages.length} image(s)...`,
        timestamp: new Date(),
      });
      scrollChatToBottom();

      // Clear the uploaded images from the UI since they are being processed now
      // Actually, keeping them in the UI is a better UX so the user knows what was processed.
      // But we will generate new framed ones below.

      // 3. Send Generate request to Chat
      const chatResp = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: promptSuffix }),
      });

      if (!chatResp.ok) {
        if (chatResp.status === 429) throw new Error("QUOTA_EXCEEDED");
        throw new Error("Failed to process images");
      }

      const chatData = await chatResp.json();
      const rawResponse = chatData.response;

      // 4. Parse response for artifacts
      const newFramedImages: FramedImage[] = [];
      let cleanedResponse = rawResponse;

      // Extract artifacts based on "artifact_id: <id>"
      const artifactMatches = [
        ...rawResponse.matchAll(
          /artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g,
        ),
      ];

      // Extract artifacts based on markdown syntax "![alt](<id>)"
      const markdownMatches = [
        ...rawResponse.matchAll(
          /!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g,
        ),
      ];

      const allMatches = [...artifactMatches, ...markdownMatches];

      for (const match of allMatches) {
        const filename = match[1].replace("file://", "").split("/").pop() || "";
        if (filename && !newFramedImages.some(img => img.label === filename)) {
          newFramedImages.push({
            id: `framed-${Date.now()}-${filename}`,
            url: `${API_BASE_URL}/artifacts/${filename}`,
            label: filename,
          });
        }
      }

      // Remove artifact_id and markdown image references from the text we show the user
      cleanedResponse = rawResponse
        .replace(/artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g, "")
        .replace(/!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g, "")
        .trim();

      framedImages = newFramedImages;

      messages.push({
        id: `msg-${Date.now()}`,
        role: "assistant",
        content:
          cleanedResponse ||
          `Done. Finished processing ${uploadedImages.length} image(s).`,
        timestamp: new Date(),
      });
    } catch (error: any) {
      console.error(error);
      messages.push({
        id: `err-${Date.now()}`,
        role: "assistant",
        content:
          error.message === "QUOTA_EXCEEDED"
            ? "⚠️ **High Demand**\nI've temporarily reached my AI limit. Please try again soon."
            : "Sorry, I encountered an error communicating with the backend.",
        timestamp: new Date(),
      });
    } finally {
      isProcessing = false;
      scrollChatToBottom();

      if (!isMobile) {
        chatOpen = true; // Open chat to show the text response
      }
    }
  }

  async function handleSendMessage() {
    if (!inputMessage.trim() || isSending) return;

    const userMessageStr = inputMessage.trim();
    messages.push({
      id: `msg-${Date.now()}`,
      role: "user",
      content: userMessageStr,
      timestamp: new Date(),
    });
    inputMessage = "";
    isSending = true;
    scrollChatToBottom();

    try {
      const chatResp = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userMessageStr }),
      });

      if (!chatResp.ok) {
        if (chatResp.status === 429) throw new Error("QUOTA_EXCEEDED");
        throw new Error("Failed to send message");
      }

      const chatData = await chatResp.json();
      let rawResponse = chatData.response;
      const newFramedImages: FramedImage[] = [];
      let cleanedResponse = rawResponse;

      // Check for new artifacts in the chat reply
      const artifactMatches = [
        ...rawResponse.matchAll(
          /artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g,
        ),
      ];

      const markdownMatches = [
        ...rawResponse.matchAll(
          /!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g,
        ),
      ];

      const allMatches = [...artifactMatches, ...markdownMatches];

      for (const match of allMatches) {
        const filename = match[1].replace("file://", "").split("/").pop() || "";
        if (filename && !newFramedImages.some(img => img.label === filename)) {
          newFramedImages.push({
            id: `framed-${Date.now()}-${filename}`,
            url: `${API_BASE_URL}/artifacts/${filename}`,
            label: filename,
          });
        }
      }

      cleanedResponse = rawResponse
        .replace(/artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g, "")
        .replace(/!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g, "")
        .trim();

      if (newFramedImages.length > 0) {
        // Add to existing, or replace depending on what user wants. For now let's prepend.
        framedImages = [...newFramedImages, ...framedImages];
      }

      messages.push({
        id: `msg-${Date.now()}`,
        role: "assistant",
        content: cleanedResponse,
        timestamp: new Date(),
      });
    } catch (error: any) {
      console.error(error);
      messages.push({
        id: `err-${Date.now()}`,
        role: "assistant",
        content:
          error.message === "QUOTA_EXCEEDED"
            ? "⚠️ **High Demand**\nPlease try again soon."
            : "Sorry, an error occurred.",
        timestamp: new Date(),
      });
    } finally {
      isSending = false;
      scrollChatToBottom();
    }
  }

  function handleGenerateCaption() {
    inputMessage = "Please generate a short, professional Instagram caption and relevant hashtags for these framed images.";
    chatOpen = true;
    handleSendMessage();
  }

  function handleChatKeyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  }

  function formatTime(date: Date) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  // --- Derived State for Layouts ---
  let GAP = 6;
  let targetRowHeight = $derived(isMobile ? 120 : 180);

  let allUploadedLoaded = $derived(
    uploadedImages.every((i) => aspectRatios[i.id]),
  );
  let uploadedDataForGrid = $derived(
    uploadedImages.map((img) => ({
      id: img.id,
      aspectRatio: aspectRatios[img.id] || 1,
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

  let allFramedLoaded = $derived(
    framedImages.every((i) => framedAspectRatios[i.id]),
  );
  let framedDataForGrid = $derived(
    framedImages.map((img) => ({
      id: img.id,
      aspectRatio: framedAspectRatios[img.id] || 1,
    })),
  );
  let framedRows = $derived(
    allFramedLoaded
      ? computeJustifiedRows(
          framedDataForGrid,
          containerWidth,
          isMobile ? 140 : 200,
          GAP,
        )
      : [],
  );
</script>

<div
  class="h-svh flex flex-col bg-[#F5F5F7] text-[#1D1D1F] noise-overlay relative"
>
  <!-- Header -->
  <header
    class="sticky top-0 z-30 glass-heavy shadow-[0_1px_0_rgba(0,0,0,0.03),0_4px_16px_rgba(0,0,0,0.02)] shrink-0"
  >
    <div class="flex items-center justify-between px-5 py-3 lg:px-8 lg:py-3.5">
      <!-- Logo -->
      <div class="flex items-center gap-3">
        <div
          class="relative h-8 w-8 rounded-[10px] bg-[#1D1D1F] flex items-center justify-center shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)]"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            class="h-[18px] w-[18px] text-white"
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
        <div>
          <h1
            class="text-[14px] font-semibold tracking-[-0.03em] text-[#1D1D1F]"
          >
            Insta Framer
          </h1>
          <p class="text-[10px] text-[#86868B] font-medium tracking-[0.02em]">
            AI Creative Assistant
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <div class="hidden md:flex items-center gap-1.5">
          {#if uploadedImages.length > 0}
            <span
              class="px-2.5 py-1 rounded-full text-[11px] font-medium text-[#86868B] bg-black/[0.04]"
            >
              {uploadedImages.length} uploaded
            </span>
          {/if}
          {#if framedImages.length > 0}
            <span
              class="px-2.5 py-1 rounded-full text-[11px] font-medium text-white bg-[#FF6B4A]"
            >
              {framedImages.length} framed
            </span>
          {/if}
        </div>

        {#if uploadedImages.length > 0 || framedImages.length > 0}
          <div class="hidden md:block h-4 w-px bg-black/[0.08]"></div>
        {/if}

        <!-- Chat Toggle -->
        <Button
          variant="ghost"
          size="sm"
          onclick={handleToggleChat}
          class="h-8 gap-1.5 rounded-full px-3 text-[13px] font-medium transition-all duration-200 {chatOpen
            ? 'bg-[#1D1D1F] text-white hover:bg-black/90 hover:text-white'
            : 'text-[#86868B] hover:text-[#1D1D1F] hover:bg-black/[0.05]'}"
        >
          <MessageCircle class="h-3.5 w-3.5" />
          <span class="hidden sm:inline">Chat</span>
        </Button>
      </div>
    </div>
    <div class="h-px bg-black/[0.03]"></div>
  </header>

  <!-- Main Body -->
  <div class="flex flex-1 min-h-0 overflow-hidden relative">
    <!-- Workspace Area -->
    <main
      class="flex-1 flex flex-col min-h-0 overflow-hidden relative"
      bind:this={workspaceContainerRef}
    >
      <div class="flex-1 overflow-y-auto scrollbar-hide">
        <!-- Upload Zone -->
        <div class="p-4 lg:p-5">
          {#if uploadedImages.length === 0}
            <div
              class="flex flex-col items-center justify-center flex-1 p-6 lg:p-12 mb-8"
            >
              <div
                ondragover={handleDragOver}
                ondragleave={handleDragLeave}
                ondrop={handleDrop}
                onclick={() => fileInputRef?.click()}
                onkeydown={(e) => e.key === "Enter" && fileInputRef?.click()}
                role="button"
                tabindex="0"
                class="relative w-full max-w-lg aspect-[4/3] rounded-3xl cursor-pointer flex flex-col items-center justify-center gap-5 transition-all duration-500 shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_24px_rgba(0,0,0,0.03)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_40px_rgba(0,0,0,0.06)] {isDragging
                  ? 'bg-[#FF6B4A]/[0.03] scale-[1.01]'
                  : 'bg-white/60 backdrop-blur-xl'}"
                style="border: {isDragging
                  ? '1.5px dashed rgba(255, 107, 74, 0.3)'
                  : '1.5px dashed rgba(0, 0, 0, 0.06)'}"
              >
                <input
                  bind:this={fileInputRef}
                  type="file"
                  multiple
                  accept="image/*"
                  onchange={handleFileInput}
                  class="sr-only"
                  aria-label="Upload images"
                />

                <div
                  class="h-14 w-14 rounded-2xl flex items-center justify-center transition-all duration-500 {isDragging
                    ? 'bg-[#FF6B4A]/10 text-[#FF6B4A] scale-110'
                    : 'bg-black/[0.03] text-[#86868B]'}"
                >
                  {#if isUploading}
                    <Loader2 class="h-6 w-6 animate-spin" />
                  {:else}
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      class="h-6 w-6"
                      stroke="currentColor"
                      stroke-width="1.5"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                  {/if}
                </div>

                <div class="text-center relative z-10">
                  <p
                    class="text-[15px] font-medium text-[#1D1D1F] tracking-[-0.02em]"
                  >
                    {isDragging
                      ? "Release to upload"
                      : "Drop images or click to browse"}
                  </p>
                  <p
                    class="text-[13px] text-[#86868B] mt-1.5 tracking-[-0.01em]"
                  >
                    PNG, JPG, WEBP up to 10MB
                  </p>
                </div>
              </div>
            </div>
          {:else}
            <!-- Image Grid -->
            <div class="flex items-center justify-between mb-3">
              <h2
                class="text-[13px] font-medium text-[#86868B] tracking-[-0.01em]"
              >
                Uploads ({uploadedImages.length})
              </h2>
              <Button
                variant="ghost"
                size="sm"
                class="h-7 gap-1 rounded-full px-2.5 text-[12px] text-[#86868B] hover:text-[#1D1D1F]"
                onclick={() => fileInputRef.click()}
                disabled={isUploading}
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

            <div
              ondragover={handleDragOver}
              ondragleave={handleDragLeave}
              ondrop={handleDrop}
              class="rounded-2xl transition-all duration-300 {isDragging
                ? 'ring-1 ring-[#FF6B4A]/10 bg-[#FF6B4A]/[0.02]'
                : ''}"
            >
              {#each uploadedRows as row, rowIndex}
                <div
                  class="flex"
                  style="gap: {GAP}px; margin-bottom: {rowIndex <
                  uploadedRows.length - 1
                    ? GAP
                    : 0}px;"
                >
                  {#each row as item}
                    {@const img = uploadedImages.find((i) => i.id === item.id)}
                    {#if img}
                      <div
                        class="relative group overflow-hidden rounded-xl bg-black/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_8px_24px_rgba(0,0,0,0.06)] transition-shadow duration-500"
                        style="width: {item.width}px; height: {item.height}px; flex-shrink: 0;"
                      >
                        <img
                          src={img.previewUrl}
                          alt="Uploaded preview"
                          class="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                        />
                        <div
                          class="absolute inset-0 bg-transparent group-hover:bg-black/5 transition-all duration-300"
                        ></div>
                        <button
                          onclick={() => handleImageRemoved(img.id)}
                          class="absolute top-2 right-2 h-6 w-6 rounded-full bg-white/70 backdrop-blur-xl flex items-center justify-center opacity-0 group-hover:opacity-100 transition-all duration-200 hover:bg-[#FF3B30] hover:text-white shadow-sm"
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
                  {#each uploadedImages as img}
                    <div
                      class="h-[160px] w-[160px] rounded-xl bg-black/[0.03] animate-pulse"
                    ></div>
                  {/each}
                </div>
              {/if}
            </div>
          {/if}
        </div>

        <!-- Results Gallery -->
        <div class="p-4 lg:p-5 mt-4">
          {#if isProcessing || framedImages.length > 0}
            <div class="flex items-center gap-2.5 mb-3.5">
              <div
                class="h-1.5 w-1.5 rounded-full bg-[#FF6B4A] animate-breathe"
              ></div>
              <h2
                class="text-[13px] font-medium text-[#86868B] tracking-[-0.01em]"
              >
                Results ({framedImages.length})
              </h2>
            </div>
          {/if}

          {#if isProcessing}
            <div
              class="mb-5 flex items-center gap-3 rounded-2xl bg-white/60 backdrop-blur-xl px-5 py-4 shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_4px_16px_rgba(0,0,0,0.03)]"
            >
              <div class="relative h-4 w-4">
                <div
                  class="absolute inset-0 h-4 w-4 rounded-full border-[1.5px] border-black/10 border-t-black animate-spin"
                ></div>
              </div>
              <p
                class="text-[13px] font-medium text-[#1D1D1F] tracking-[-0.01em]"
              >
                Analyzing and framing your images...
              </p>
            </div>

            {#if framedImages.length === 0}
              <div class="flex gap-1.5 overflow-hidden">
                {#each [1, 2, 3] as i}
                  <div
                    class="h-[200px] shrink-0 rounded-xl bg-black/[0.02] animate-pulse shadow-[0_0_0_1px_rgba(0,0,0,0.03)]"
                    style="width: {120 + i * 40}px; animation-delay: {i *
                      200}ms;"
                  ></div>
                {/each}
              </div>
            {/if}
          {/if}

          {#if framedImages.length > 0}
            <div>
              {#each framedRows as row, rowIndex}
                <div
                  class="flex"
                  style="gap: {GAP}px; margin-bottom: {rowIndex <
                  framedRows.length - 1
                    ? GAP
                    : 0}px;"
                >
                  {#each row as item}
                    {@const img = framedImages.find((i) => i.id === item.id)}
                    {#if img}
                      <div
                        class="relative group overflow-hidden rounded-xl bg-black/[0.02] shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.06),0_12px_32px_rgba(0,0,0,0.08)] transition-shadow duration-500"
                        style="width: {item.width}px; height: {item.height}px; flex-shrink: 0;"
                      >
                        <img
                          src={img.url}
                          alt={img.label}
                          crossorigin="anonymous"
                          class="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                        />

                        <div
                          class="absolute inset-0 flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-all duration-300"
                        >
                          <div
                            class="absolute inset-0 bg-black/15 backdrop-blur-[8px]"
                          ></div>
                          <Button
                            variant="ghost"
                            size="icon"
                            class="relative z-10 h-10 w-10 rounded-full bg-white/80 hover:bg-white text-black shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300"
                            onclick={() => (lightboxImage = img)}
                          >
                            <Maximize2 class="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            class="relative z-10 h-10 w-10 rounded-full bg-white/80 hover:bg-white text-black shadow-[0_4px_12px_rgba(0,0,0,0.1)] translate-y-1 group-hover:translate-y-0 transition-all duration-300 delay-75"
                            onclick={() => downloadImage(img.url, img.label)}
                          >
                            <Download class="h-4 w-4" />
                          </Button>
                        </div>

                        <div
                          class="absolute bottom-0 inset-x-0 p-3 bg-gradient-to-t from-black/25 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300"
                        >
                          <p
                            class="text-[11px] font-medium text-white/90 tracking-[-0.01em] truncate"
                          >
                            {img.label}
                          </p>
                        </div>
                      </div>
                    {/if}
                  {/each}
                </div>
              {/each}
            </div>
          {/if}

          {#if uploadedImages.length > 0 && framedImages.length === 0 && !isProcessing}
            <div class="flex items-center justify-center p-8 mt-4">
              <div
                class="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-[13px] font-medium text-[#86868B] bg-black/[0.03] animate-float shadow-sm border border-black/[0.05]"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  class="h-3.5 w-3.5 text-[#FF6B4A]"
                  stroke="currentColor"
                  stroke-width="1.5"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path
                    d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"
                  />
                </svg>
                Click "Analyze & Frame" to generate frames
              </div>
            </div>
          {/if}
        </div>
      </div>

      <!-- Action Bar -->
      {#if uploadedImages.length > 0}
        <div
          class="shrink-0 relative flex items-center justify-between px-5 py-4 glass-heavy shadow-[0_-1px_0_rgba(0,0,0,0.03),0_-4px_16px_rgba(0,0,0,0.02)] z-10"
        >
          <div class="h-px absolute top-0 left-0 right-0 bg-black/[0.03]"></div>

          <Button
            variant="ghost"
            size="sm"
            onclick={handleClearAll}
            disabled={isProcessing}
            class="h-8 gap-1.5 rounded-full px-3 text-[12px] text-[#86868B] hover:text-[#FF3B30] hover:bg-[#FF3B30]/10"
          >
            <Trash2 class="h-3 w-3" /> Clear
          </Button>

          <div class="flex items-center gap-3">
            {#if framedImages.length > 0}
              <button
                onclick={handleGenerateCaption}
                disabled={isProcessing}
                class="relative flex items-center gap-2 px-4 py-2 text-[13px] font-medium tracking-[-0.02em] text-[#1D1D1F] transition-all duration-300 hover:text-[#FF6B4A] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <MessageCircle class="h-3.5 w-3.5" />
                <span>Generate Caption</span>
              </button>
            {/if}
            <button
              onclick={handleAnalyze}
              disabled={isProcessing}
              class="relative flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#1D1D1F] text-white text-[13px] font-medium tracking-[-0.02em] shadow-[0_2px_8px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)] transition-all duration-300 hover:shadow-[0_4px_20px_rgba(0,0,0,0.2)] hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 disabled:hover:shadow-none"
            >
              {#if isProcessing}
                <Loader2 class="h-3.5 w-3.5 animate-spin" />
              {:else}
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  class="h-3.5 w-3.5 text-[#FF6B4A]"
                  stroke="currentColor"
                  stroke-width="1.5"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path
                    d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"
                  />
                </svg>
              {/if}
              <span>{isProcessing ? "Processing..." : "Analyze & Frame"}</span>
              {#if !isProcessing}
                <span
                  class="ml-0.5 text-white/50 bg-white/10 px-1.5 rounded-md text-[11px]"
                  >{uploadedImages.length}</span
                >
              {/if}
            </button>
          </div>
        </div>
      {/if}
    </main>

    <!-- Desktop Sidebar Chat -->
    {#if !isMobile && chatOpen}
      <aside
        transition:fly={{ x: 20, duration: 250 }}
        class="w-[340px] xl:w-[380px] border-l border-black/[0.04] glass bg-white/50 flex flex-col min-h-0 shadow-[-4px_0_16px_rgba(0,0,0,0.02)] relative z-20 shrink-0"
      >
        {@render chatPanelContent()}
      </aside>
    {/if}

    <!-- Mobile Bottom Sheet Chat -->
    {#if isMobile && chatOpen}
      <div
        transition:fade={{ duration: 200 }}
        class="fixed inset-0 bg-black/40 z-40 backdrop-blur-sm"
        onclick={() => (chatOpen = false)}
        role="button"
        tabindex="0"
        onkeydown={(e) => e.key === "Escape" && (chatOpen = false)}
      ></div>
      <div
        transition:fly={{ y: "100%", duration: 300, easing: backOut }}
        class="fixed bottom-0 left-0 right-0 h-[85svh] bg-white/90 backdrop-blur-2xl rounded-t-[28px] z-50 flex flex-col shadow-[0_-10px_40px_rgba(0,0,0,0.15)] border border-white/20"
      >
        <div
          class="w-10 h-1.5 rounded-full bg-black/10 mx-auto mt-3 mb-2 shrink-0"
        ></div>
        <div class="flex-1 min-h-0 relative">
          {@render chatPanelContent()}
        </div>
      </div>
    {/if}
  </div>
</div>

<!-- Lightbox Overlay -->
{#if lightboxImage}
  <div
    class="fixed inset-0 z-[100] bg-black/95 backdrop-blur-xl flex items-center justify-center p-4 sm:p-10"
    transition:fade={{ duration: 200 }}
    onclick={() => (lightboxImage = null)}
    role="button"
    tabindex="0"
    onkeydown={(e) => e.key === "Escape" && (lightboxImage = null)}
  >
    <button
      class="absolute top-6 right-6 h-10 w-10 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-white/70 hover:text-white transition-colors"
      onclick={() => (lightboxImage = null)}
    >
      <X class="h-5 w-5" />
    </button>
    <div
      class="relative max-w-5xl max-h-[85vh] w-full h-full flex flex-col items-center justify-center"
      onclick={(e) => e.stopPropagation()}
      role="presentation"
      onkeydown={(e) => e.stopPropagation()}
    >
      <img
        src={lightboxImage.url}
        alt={lightboxImage.label}
        class="max-w-full max-h-full object-contain rounded-lg shadow-2xl"
        in:scale={{ duration: 300, start: 0.95, easing: backOut }}
        crossorigin="anonymous"
      />
      <div
        class="absolute bottom-[-60px] sm:bottom-6 left-1/2 -translate-x-1/2"
      >
        <Button
          variant="secondary"
          class="rounded-full px-6 py-6 bg-white/15 hover:bg-white/25 text-white border border-white/10 backdrop-blur-md transition-all gap-2"
          onclick={() =>
            downloadImage(lightboxImage!.url, lightboxImage!.label)}
        >
          <Download class="h-4 w-4" /> Download Post
        </Button>
      </div>
    </div>
  </div>
{/if}

{#snippet chatPanelContent()}
  <div class="flex flex-col h-full bg-transparent">
    <div
      class="flex items-center justify-between px-5 py-3.5 bg-white/30 backdrop-blur-md shrink-0"
    >
      <div class="flex items-center gap-2.5">
        <div
          class="h-7 w-7 rounded-sm bg-[#1D1D1F] flex items-center justify-center shadow-sm"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            class="h-3.5 w-3.5 text-white"
            stroke="currentColor"
            stroke-width="1.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M12 8V4H8" />
            <rect width="16" height="12" x="4" y="8" rx="2" />
            <path d="M2 14h2" />
            <path d="M20 14h2" />
            <path d="M15 13v2" />
            <path d="M9 13v2" />
          </svg>
        </div>
        <div>
          <p
            class="text-[13px] font-semibold text-[#1D1D1F] tracking-[-0.02em]"
          >
            Assistant
          </p>
          <div class="flex items-center gap-1.5">
            <div
              class="h-1.5 w-1.5 rounded-full bg-green-500 shadow-[0_0_8px_rgba(34,197,94,0.5)]"
            ></div>
            <p
              class="text-[10px] text-[#86868B] font-medium uppercase tracking-widest"
            >
              Online
            </p>
          </div>
        </div>
      </div>
      {#if isMobile}
        <button
          onclick={() => (chatOpen = false)}
          class="h-8 w-8 flex items-center justify-center rounded-full bg-black/5 text-black/50 hover:bg-black/10 hover:text-black"
        >
          <X class="h-4 w-4" />
        </button>
      {/if}
    </div>
    <div class="h-px bg-black/[0.04] shrink-0"></div>

    <div
      class="flex-1 overflow-y-auto w-full relative"
      bind:this={chatScrollRef}
    >
      <div class="p-4 flex flex-col gap-3">
        {#each messages as msg, i}
          {@const isLastOfSender =
            i === messages.length - 1 || messages[i + 1].role !== msg.role}

          <!-- System messages inline -->
          {#if msg.content.startsWith("Analyzing ")}
            <div class="flex justify-center my-2">
              <span
                class="text-[11px] text-[#86868B] bg-black/5 px-2 py-1 rounded-full"
                >{msg.content}</span
              >
            </div>
          {:else}
            <div
              class="flex w-full {msg.role === 'user'
                ? 'justify-end'
                : 'justify-start'}"
              in:fly={{ y: 10, duration: 300, easing: backOut }}
            >
              <div
                class="flex flex-col gap-1 {msg.role === 'user'
                  ? 'items-end'
                  : 'items-start'} max-w-[88%]"
              >
                <div
                  class="px-4 py-2.5 text-[14px] leading-relaxed shadow-sm {msg.role ===
                  'assistant'
                    ? 'bg-white border border-black/[0.03] text-[#1D1D1F] rounded-2xl rounded-tl-md markdown-content'
                    : 'bg-[#007AFF] text-white rounded-2xl rounded-tr-md whitespace-pre-wrap'}"
                >
                  {#if msg.role === 'assistant'}
                    <!-- eslint-disable-next-line svelte/no-at-html-tags -->
                    {@html DOMPurify.sanitize(marked.parse(msg.content) as string)}
                  {:else}
                    {msg.content}
                  {/if}
                </div>
                {#if isLastOfSender}
                  <span class="text-[10px] text-[#86868B] px-1 font-medium"
                    >{formatTime(msg.timestamp)}</span
                  >
                {/if}
              </div>
            </div>
          {/if}
        {/each}

        {#if isSending}
          <div class="flex justify-start">
            <div
              class="bg-white border border-black/[0.03] shadow-sm rounded-2xl rounded-tl-md px-4 py-3 flex items-center gap-1.5 h-10"
            >
              <div
                class="h-1.5 w-1.5 rounded-full bg-[#1D1D1F]/40 animate-bounce"
                style="animation-delay: 0ms"
              ></div>
              <div
                class="h-1.5 w-1.5 rounded-full bg-[#1D1D1F]/30 animate-bounce"
                style="animation-delay: 150ms"
              ></div>
              <div
                class="h-1.5 w-1.5 rounded-full bg-[#1D1D1F]/20 animate-bounce"
                style="animation-delay: 300ms"
              ></div>
            </div>
          </div>
        {/if}
      </div>
    </div>

    <div class="p-3 shrink-0 bg-white/50 backdrop-blur-md">
      <div
        class="flex items-end gap-2 rounded-2xl bg-white border border-black/[0.05] p-1.5 transition-all focus-within:shadow-[0_2px_12px_rgba(0,0,0,0.06)] focus-within:border-black/10 relative z-10"
      >
        <textarea
          bind:value={inputMessage}
          onkeydown={handleChatKeyDown}
          placeholder="Ask me to tweak styles..."
          disabled={isSending}
          rows="1"
          class="flex-1 bg-transparent px-3 py-2 text-[14px] outline-none resize-none min-h-[38px] max-h-[120px] font-medium text-[#1D1D1F] placeholder:text-[#86868B]/60 scrollbar-hide"
        ></textarea>
        <Button
          size="icon"
          onclick={handleSendMessage}
          disabled={!inputMessage.trim() || isSending}
          class="h-9 w-9 rounded-[10px] bg-[#1D1D1F] hover:bg-black/90 text-white shadow-sm transition-all active:scale-95 disabled:opacity-30 shrink-0 mb-0.5 mr-0.5"
        >
          {#if isSending}
            <Loader2 class="h-4 w-4 animate-spin" />
          {:else}
            <Send class="h-4 w-4" />
          {/if}
        </Button>
      </div>
      <p
        class="text-[9px] text-[#86868B]/60 text-center mt-2 font-medium tracking-widest uppercase pb-safe"
      >
        Powered by Gemini X V0
      </p>
    </div>
  </div>
{/snippet}

<style>
  :global(:root) {
    --glass: rgba(255, 255, 255, 0.6);
    --glass-border: rgba(255, 255, 255, 0.3);
    --glass-heavy: rgba(255, 255, 255, 0.85);
  }

  /* Utilities */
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

  /* Effects */
  .glass {
    background: var(--glass);
    backdrop-filter: blur(40px) saturate(1.8);
    -webkit-backdrop-filter: blur(40px) saturate(1.8);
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
    border-radius: inherit;
    z-index: 100;
  }

  /* Animations */
  @keyframes float {
    0%,
    100% {
      transform: translateY(0px);
    }
    50% {
      transform: translateY(-4px);
    }
  }
  @keyframes breathe {
    0%,
    100% {
      opacity: 0.6;
    }
    50% {
      opacity: 1;
    }
  }
  .animate-float {
    animation: float 4s ease-in-out infinite;
  }
  .animate-breathe {
    animation: breathe 3s ease-in-out infinite;
  }

  /* Markdown Content Styles */
  :global(.markdown-content p) {
    margin-bottom: 0.5em;
  }
  :global(.markdown-content p:last-child) {
    margin-bottom: 0;
  }
  :global(.markdown-content strong) {
    font-weight: 600;
  }
  :global(.markdown-content em) {
    font-style: italic;
  }
  :global(.markdown-content ul) {
    list-style-type: disc;
    padding-left: 1.25em;
    margin-bottom: 0.5em;
  }
  :global(.markdown-content ol) {
    list-style-type: decimal;
    padding-left: 1.25em;
    margin-bottom: 0.5em;
  }
  :global(.markdown-content ul:last-child),
  :global(.markdown-content ol:last-child) {
    margin-bottom: 0;
  }
  :global(.markdown-content li) {
    margin-bottom: 0.25em;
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
    margin-bottom: 0.5em;
  }
  :global(.markdown-content pre code) {
    background-color: transparent;
    padding: 0;
    font-size: 1em;
  }
</style>
