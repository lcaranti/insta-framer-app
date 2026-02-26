<script lang="ts">
  import { Button } from "$lib/components/ui/button/index.js";
  import { Input } from "$lib/components/ui/input/index.js";
  import { ScrollArea } from "$lib/components/ui/scroll-area/index.js";
  import {
    Avatar,
    AvatarFallback,
    AvatarImage,
  } from "$lib/components/ui/avatar/index.js";
  import {
    ImagePlus,
    Send,
    Loader2,
    Maximize2,
    Sparkles,
    User,
    Bot,
  } from "lucide-svelte";
  import { onMount, tick } from "svelte";
  import { fade, fly, scale } from "svelte/transition";
  import { backOut } from "svelte/easing";

  type Message = {
    role: "user" | "assistant";
    content: string;
    imageUrls?: string[];
    timestamp: Date;
  };

  let messages = $state<Message[]>([
    {
      role: "assistant",
      content:
        "Hello! I am your Insta Framer assistant. I can help you select images, frame them beautifully, and organize your posts. Upload some photos to get started!",
      timestamp: new Date(),
    },
  ]);

  let inputMessage = $state("");
  let isSending = $state(false);
  let isUploading = $state(false);
  let viewportRef = $state<HTMLElement | null>(null);

  const API_BASE_URL = "http://localhost:8000/api";

  async function scrollToBottom() {
    await tick();
    if (viewportRef) {
      viewportRef.scrollTop = viewportRef.scrollHeight;
    }
  }

  async function sendMessage() {
    if (!inputMessage.trim()) return;

    const userMessage = inputMessage;
    messages.push({
      role: "user",
      content: userMessage,
      timestamp: new Date(),
    });
    inputMessage = "";
    isSending = true;
    scrollToBottom();

    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userMessage }),
      });

      if (!response.ok) throw new Error("Failed to send message");

      const data = await response.json();
      messages.push({
        role: "assistant",
        content: data.response,
        timestamp: new Date(),
      });
    } catch (error) {
      console.error(error);
      messages.push({
        role: "assistant",
        content:
          "Sorry, I encountered an error communicating with the backend.",
        timestamp: new Date(),
      });
    } finally {
      isSending = false;
      scrollToBottom();
    }
  }

  async function handleFileUpload(event: Event) {
    const input = event.target as HTMLInputElement;
    if (!input.files || input.files.length === 0) return;

    const files = Array.from(input.files);
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }

    isUploading = true;

    // Optimistic UI updates
    const tempUrls = files.map((file) => URL.createObjectURL(file));
    messages.push({
      role: "user",
      content: `Uploading ${files.length} image(s)...`,
      imageUrls: tempUrls,
      timestamp: new Date(),
    });
    scrollToBottom();

    try {
      const response = await fetch(`${API_BASE_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) throw new Error("Failed to upload files");

      const data = await response.json();

      // Update the optimistic message
      messages = messages.filter((m) => !m.content.startsWith("Uploading "));
      messages.push({
        role: "user",
        content: `Uploaded ${files.length} image(s).`,
        imageUrls: tempUrls,
        timestamp: new Date(),
      });

      // Automatically construct the required message text to send to the bot
      inputMessage = data.message;
    } catch (error) {
      console.error(error);
      messages = messages.filter((m) => !m.content.startsWith("Uploading "));
      messages.push({
        role: "assistant",
        content: "Error: Failed to upload the images.",
        timestamp: new Date(),
      });
    } finally {
      isUploading = false;
      scrollToBottom();
    }
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
  }

  function formatTime(date: Date) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
</script>

<div class="flex flex-col flex-1 min-h-0 relative bg-[#FBFBFC]">
  <!-- Header -->
  <header
    class="flex items-center justify-between px-6 py-4 border-b bg-white/70 backdrop-blur-md sticky top-0 z-20"
  >
    <div class="flex items-center gap-4">
      <div class="relative">
        <div
          class="h-11 w-11 rounded-2xl bg-gradient-to-tr from-[#833AB4] via-[#F56040] to-[#FCAF45] p-[2px] shadow-lg shadow-orange-500/20 rotate-3"
        >
          <div
            class="h-full w-full rounded-2xl bg-white flex items-center justify-center -rotate-3 transition-transform hover:rotate-0"
          >
            <Maximize2 class="h-5 w-5 text-[#262626]" />
          </div>
        </div>
        <div
          class="absolute -top-1 -right-1 bg-green-500 h-3 w-3 rounded-full border-2 border-white"
        ></div>
      </div>
      <div>
        <h1
          class="font-extrabold text-xl tracking-tight text-[#262626] flex items-center gap-2"
        >
          Insta Framer <Sparkles
            class="h-4 w-4 text-orange-400 fill-orange-400"
          />
        </h1>
        <div class="flex items-center gap-1.5">
          <span
            class="text-[10px] font-bold uppercase tracking-widest text-[#8E8E8E]"
            >AI Creative Assistant</span
          >
        </div>
      </div>
    </div>

    <div class="hidden sm:flex items-center gap-2">
      <div
        class="px-3 py-1 bg-orange-50 text-orange-600 rounded-full text-[10px] font-bold border border-orange-100 uppercase tracking-tight"
      >
        Active
      </div>
    </div>
  </header>

  <!-- Chat Area -->
  <div class="flex-1 min-h-0 relative w-full">
    <div
      class="absolute inset-0 overflow-y-auto scrollbar-hide px-4 py-8"
      bind:this={viewportRef}
    >
      <div class="max-w-3xl mx-auto flex flex-col gap-6 w-full pb-10">
        {#each messages as message, i}
          {@const isLastOfSameSender =
            i === messages.length - 1 || messages[i + 1].role !== message.role}

          {#if message.role === "assistant"}
            <!-- Assistant Row -->
            <div
              class="flex w-full justify-start gap-3"
              in:fly={{ y: 20, duration: 400, delay: 50, easing: backOut }}
            >
              <!-- Assistant Avatar -->
              <div class="flex flex-col justify-end pb-1 shrink-0">
                {#if isLastOfSameSender}
                  <div in:scale={{ duration: 300 }}>
                    <Avatar class="h-9 w-9 border-2 border-white shadow-sm">
                      <AvatarFallback class="bg-muted text-muted-foreground">
                        <Bot class="h-5 w-5" />
                      </AvatarFallback>
                    </Avatar>
                  </div>
                {:else}
                  <div class="w-9 h-9"></div>
                {/if}
              </div>

              <!-- Assistant Content -->
              <div class="flex flex-col gap-1 items-start max-w-[80%]">
                <div
                  class="bg-white text-[#1C1C1E] border border-border rounded-2xl rounded-bl-none px-5 py-3 shadow-sm text-[15px] sm:text-[16px] leading-relaxed"
                >
                  {#if message.content.includes("artifact_id:")}
                    {@const artifactMatches = [
                      ...message.content.matchAll(
                        /artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g,
                      ),
                    ]}
                    {#if artifactMatches.length > 0}
                      <div class="mb-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {#each artifactMatches as match}
                          <div
                            class="rounded-xl overflow-hidden shadow-sm border border-border/50 bg-muted/5"
                          >
                            <img
                              src="{API_BASE_URL}/artifacts/{match[1]
                                .replace('file://', '')
                                .split('/')
                                .pop()}"
                              alt="Framed Post"
                              class="w-full h-auto object-contain"
                            />
                          </div>
                        {/each}
                      </div>
                    {/if}
                  {/if}
                  <p class="whitespace-pre-wrap">{message.content}</p>
                </div>
                {#if isLastOfSameSender}
                  <span
                    class="text-[10px] font-medium text-muted-foreground px-1 opacity-60"
                  >
                    {formatTime(message.timestamp)}
                  </span>
                {/if}
              </div>
            </div>
          {:else}
            <!-- User Row -->
            <div
              class="flex w-full justify-end gap-3"
              in:fly={{ y: 20, duration: 400, delay: 50, easing: backOut }}
            >
              <!-- User Content -->
              <div class="flex flex-col gap-1 items-end max-w-[80%]">
                <div
                  class="bg-primary text-primary-foreground rounded-2xl rounded-br-none px-5 py-3 shadow-sm text-[15px] sm:text-[16px] leading-relaxed"
                >
                  {#if message.imageUrls && message.imageUrls.length > 0}
                    <div class="mb-2 grid grid-cols-2 gap-2">
                      {#each message.imageUrls as url}
                        <div
                          class="rounded-xl overflow-hidden shadow-sm shadow-primary/20 aspect-square"
                        >
                          <img
                            src={url}
                            alt="Attachment"
                            class="w-full h-full object-cover"
                          />
                        </div>
                      {/each}
                    </div>
                  {/if}
                  <p class="whitespace-pre-wrap">{message.content}</p>
                </div>
                {#if isLastOfSameSender}
                  <span
                    class="text-[10px] font-medium text-muted-foreground px-1 opacity-60"
                  >
                    {formatTime(message.timestamp)}
                  </span>
                {/if}
              </div>

              <!-- User Avatar -->
              <div class="flex flex-col justify-end pb-1 shrink-0">
                {#if isLastOfSameSender}
                  <div in:scale={{ duration: 300 }}>
                    <Avatar class="h-9 w-9 border-2 border-white shadow-sm">
                      <AvatarFallback class="bg-primary/10 text-primary">
                        <User class="h-5 w-5" />
                      </AvatarFallback>
                    </Avatar>
                  </div>
                {:else}
                  <div class="w-9 h-9"></div>
                {/if}
              </div>
            </div>
          {/if}
        {/each}

        {#if isSending}
          <div class="flex w-full justify-start gap-3" in:fade>
            <div class="w-9 h-9 shrink-0 flex items-end pb-1">
              <div class="h-9 w-9 rounded-full bg-muted animate-pulse"></div>
            </div>
            <div
              class="bg-white border border-border rounded-2xl rounded-bl-none px-6 py-4 shadow-sm flex items-center gap-1.5"
            >
              <div
                class="h-1.5 w-1.5 rounded-full bg-primary animate-bounce"
                style="animation-delay: 0ms"
              ></div>
              <div
                class="h-1.5 w-1.5 rounded-full bg-primary/70 animate-bounce"
                style="animation-delay: 150ms"
              ></div>
              <div
                class="h-1.5 w-1.5 rounded-full bg-primary/40 animate-bounce"
                style="animation-delay: 300ms"
              ></div>
            </div>
          </div>
        {/if}
      </div>
    </div>
  </div>

  <!-- Input Area -->
  <div
    class="p-4 sm:p-6 bg-white/70 backdrop-blur-md border-t border-border pb-safe sm:pb-8 z-20"
  >
    <div class="max-w-3xl mx-auto flex gap-3 sm:gap-4 items-end">
      <!-- Upload Button -->
      <div class="relative group" in:scale={{ delay: 100 }}>
        <input
          type="file"
          id="file-upload"
          multiple
          accept="image/*"
          class="absolute inset-0 w-full h-full opacity-0 cursor-pointer disabled:cursor-not-allowed z-30"
          onchange={handleFileUpload}
          disabled={isUploading || isSending}
        />
        <Button
          variant="outline"
          size="icon"
          class="h-12 w-12 sm:h-14 sm:w-14 rounded-xl sm:rounded-2xl shrink-0 border-2 border-dashed border-border group-hover:border-primary group-hover:bg-primary/5 transition-all text-muted-foreground group-hover:text-primary"
          disabled={isUploading || isSending}
        >
          {#if isUploading}
            <Loader2 class="h-6 w-6 animate-spin" />
          {:else}
            <ImagePlus class="h-6 w-6" />
          {/if}
        </Button>
      </div>

      <!-- Text Input Container -->
      <div class="relative flex-1 group" in:scale={{ delay: 200 }}>
        <textarea
          bind:value={inputMessage}
          onkeydown={handleKeyDown}
          placeholder="Describe your artistic vision..."
          class="w-full bg-[#F3F3F5] border-transparent rounded-xl sm:rounded-2xl px-5 py-3.5 pr-14 text-[15px] focus:bg-white focus:ring-2 focus:ring-primary/20 focus:border-primary/30 transition-all outline-none resize-none min-h-[48px] sm:min-h-[56px] max-h-[150px] font-medium text-foreground placeholder:text-muted-foreground border"
          disabled={isSending}
          rows="1"
        ></textarea>

        <!-- Desktop Send -->
        <div class="absolute right-2.5 bottom-2.5 hidden sm:flex">
          <Button
            size="icon"
            class="h-10 w-10 rounded-xl bg-[#0095F6] hover:bg-[#1877F2] shadow-md shadow-[#0095F6]/20 transition-all transform active:scale-95"
            onclick={sendMessage}
            disabled={!inputMessage.trim() || isSending}
          >
            <Send class="h-5 w-5 ml-0.5" />
          </Button>
        </div>
      </div>

      <!-- Mobile Send -->
      <Button
        size="icon"
        class="h-12 w-12 sm:h-14 sm:w-14 rounded-xl sm:rounded-2xl shrink-0 sm:hidden bg-primary hover:bg-primary/90 shadow-lg shadow-primary/20 active:scale-95 transition-all"
        onclick={sendMessage}
        disabled={!inputMessage.trim() || isSending}
      >
        <Send class="h-6 w-6 ml-0.5" />
      </Button>
    </div>

    <div class="text-center mt-3 hidden sm:block">
      <p class="text-[10px] text-[#8E8E8E] font-medium tracking-wide uppercase">
        Powered by Gemini & ADK
      </p>
    </div>
  </div>
</div>

<style>
  /* Safe env variables for PWA iOS margin issues */
  .pb-safe {
    padding-bottom: env(safe-area-inset-bottom);
  }

  /* Custom scrollbar for better aesthetics */
  :global(.scrollbar-hide::-webkit-scrollbar) {
    display: none;
  }
</style>
