import { tick } from "svelte";
import type {
  FramedImage,
  HistoryTurn,
  ImageMeta,
  LightboxSource,
  Message,
  PageLayout,
  UploadedImage,
  Usage,
} from "./types.js";
import { authState } from "$lib/auth.svelte.js";
import { mapWithConcurrency } from "$lib/appUtils.js";
import {
  prepareThumbnailForChat,
  renderFramedPage,
  type PreparedChatImage,
} from "$lib/framer.js";

const THUMBNAIL_CONCURRENCY = 3;
const MAX_CHAT_HISTORY_TURNS = 20;
export const MAX_WORKSPACE_IMAGES = 16;

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://localhost:8000/api" : "/api");

type ChatApiResponse = {
  feedback: string;
  pages: PageLayout[];
};

export class AppState {
  chatOpen = $state(false);
  isMobile = $state(false);
  uploadedImages = $state<UploadedImage[]>([]);
  framedImages = $state<FramedImage[]>([]);
  currentPages = $state<PageLayout[]>([]);
  knownImages = $state<ImageMeta[]>([]);
  chatHistory = $state<HistoryTurn[]>([]);
  isProcessing = $state(false);
  isUploading = $state(false);
  isSending = $state(false);
  agentStatus = $state<string | null>(null);
  uploadNotice = $state<string | null>(null);
  lightbox = $state<{ source: LightboxSource; index: number } | null>(null);
  inputMessage = $state("");
  usage = $state<Usage | null>(null);
  usageError = $state(false);

  messages = $state<Message[]>([
    {
      id: "msg-1",
      role: "assistant",
      content:
        "Hi there. Upload some photos to the workspace, and I'll help you frame them for Instagram. You can also ask me to tweak styles or try different layouts.",
      timestamp: new Date(),
    },
  ]);

  aspectRatios = $state<Record<string, number>>({});
  framedAspectRatios = $state<Record<string, number>>({});

  toggleChat() {
    this.chatOpen = !this.chatOpen;
  }

  private setFramedImages(next: FramedImage[]) {
    for (const img of this.framedImages) {
      if (img.url.startsWith("blob:")) {
        URL.revokeObjectURL(img.url);
      }
    }
    if (this.lightbox?.source === "framed") {
      this.lightbox = null;
    }
    this.framedAspectRatios = {};
    this.framedImages = next;
  }

  handleFilesSelected(files: FileList | File[]) {
    const fileArray = Array.from(files).filter((f) =>
      f.type.startsWith("image/"),
    );
    const remainingSlots = Math.max(0, MAX_WORKSPACE_IMAGES - this.uploadedImages.length);
    const acceptedFiles = fileArray.slice(0, remainingSlots);

    if (fileArray.length > remainingSlots) {
      this.uploadNotice = `Workspace is limited to ${MAX_WORKSPACE_IMAGES} photos at a time.`;
    } else {
      this.uploadNotice = null;
    }

    if (acceptedFiles.length > 0) {
      const newImages: UploadedImage[] = acceptedFiles.map((file) => ({
        id: `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`,
        file,
        previewUrl: URL.createObjectURL(file),
      }));
      this.uploadedImages = [...this.uploadedImages, ...newImages];
    }
  }

  handleImageRemoved(id: string) {
    const img = this.uploadedImages.find((i) => i.id === id);
    if (img) URL.revokeObjectURL(img.previewUrl);
    this.uploadedImages = this.uploadedImages.filter((i) => i.id !== id);
    this.knownImages = this.knownImages.filter((meta) => meta.id !== id);
    this.uploadNotice = null;

    const newRatios = { ...this.aspectRatios };
    delete newRatios[id];
    this.aspectRatios = newRatios;
  }

  handleClearAll() {
    this.uploadedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    this.uploadedImages = [];
    this.setFramedImages([]);
    this.currentPages = [];
    this.knownImages = [];
    this.chatHistory = [];
    this.aspectRatios = {};
    this.uploadNotice = null;
  }

  async scrollChatToBottom(chatScrollRef: HTMLElement | null) {
    await tick();
    if (chatScrollRef) {
      chatScrollRef.scrollTop = chatScrollRef.scrollHeight;
    }
  }

  private async getAuthHeaders(includeJson = false): Promise<HeadersInit> {
    const token = await authState.user?.getIdToken();
    const headers: Record<string, string> = {};
    if (includeJson) headers["Content-Type"] = "application/json";
    if (token) headers["Authorization"] = `Bearer ${token}`;
    return headers;
  }

  private async ensureOk(resp: Response, fallbackMessage: string): Promise<void> {
    if (!resp.ok) {
      if (resp.status === 401) {
        await authState.logout();
        throw new Error("UNAUTHORIZED");
      } else if (resp.status === 413) {
        throw new Error("PAYLOAD_TOO_LARGE");
      } else if (resp.status === 429) {
        throw new Error("QUOTA_EXCEEDED");
      } else {
        throw new Error(fallbackMessage);
      }
    }
  }

  private formatErrorMessage(error: unknown, defaultText: string, quotaText: string): string {
    const code = error instanceof Error ? error.message : "";
    let message = defaultText;
    if (code === "QUOTA_EXCEEDED") {
      message = quotaText;
    } else if (code === "PAYLOAD_TOO_LARGE") {
      message = "⚠️ **Image Too Large**\nOne of your photos exceeded the upload size limit. Please try a smaller file.";
    } else if (code === "UNAUTHORIZED") {
      message = "⚠️ **Session Expired**\nPlease sign in again.";
    }
    return message;
  }

  private async sendChat(
    payload: {
      message: string;
      history: HistoryTurn[];
      images: PreparedChatImage[];
      known_images: ImageMeta[];
      current_pages: PageLayout[];
    },
    fallbackError: string,
  ): Promise<ChatApiResponse> {
    const resp = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      headers: await this.getAuthHeaders(true),
      body: JSON.stringify(payload),
    });
    await this.ensureOk(resp, fallbackError);
    return await resp.json();
  }

  private async renderPagesLocally(pages: PageLayout[]): Promise<FramedImage[]> {
    const fileById = new Map<string, File>();
    for (const img of this.uploadedImages) {
      fileById.set(img.id, img.file);
    }

    const rendered: FramedImage[] = [];
    const batchTs = Date.now();

    // Render sequentially so only one full-resolution page canvas exists at a time.
    for (let i = 0; i < pages.length; i += 1) {
      this.agentStatus = `Framing pages (${i + 1}/${pages.length})...`;
      const page = pages[i];
      const blob = await renderFramedPage(page, fileById);
      const pageNum = String(i + 1).padStart(2, "0");
      const suffix = i === 0 && page.full_frame ? "-cover" : "";
      const label = `page-${pageNum}${suffix}.jpg`;
      const file = new File([blob], label, { type: "image/jpeg" });
      rendered.push({
        id: `framed-${batchTs}-${pageNum}`,
        url: URL.createObjectURL(file),
        label,
        file,
      });
    }

    return rendered;
  }

  private appendHistory(userText: string, modelText: string) {
    const next: HistoryTurn[] = [
      ...this.chatHistory,
      { role: "user", text: userText },
      { role: "model", text: modelText },
    ];
    this.chatHistory = next.slice(-MAX_CHAT_HISTORY_TURNS);
  }

  warmupBackend() {
    // Wake Cloud Run from scale-to-zero while the user is still picking photos.
    void fetch(`${API_BASE_URL}/health`).catch(() => {});
  }

  async loadUsage() {
    this.usageError = false;
    try {
      const resp = await fetch(`${API_BASE_URL}/usage`, {
        headers: await this.getAuthHeaders(),
      });
      await this.ensureOk(resp, "Failed to load usage");
      this.usage = await resp.json();
    } catch (error) {
      console.error(error);
      this.usageError = true;
    }
  }

  async handleAnalyze(chatScrollRef: HTMLElement | null) {
    if (this.uploadedImages.length > 0 && !this.isProcessing) {
      this.isProcessing = true;
      this.setFramedImages([]);
      this.currentPages = [];
      this.chatHistory = [];
      const total = this.uploadedImages.length;
      let preparedCount = 0;
      this.agentStatus = `Preparing photos (0/${total})...`;
      if (!this.isMobile) {
        this.chatOpen = true;
      }

      try {
        const preparedImages = await mapWithConcurrency(
          this.uploadedImages,
          THUMBNAIL_CONCURRENCY,
          async (img) => {
            const thumb = await prepareThumbnailForChat(img.file, img.id);
            preparedCount += 1;
            this.agentStatus = `Preparing photos (${preparedCount}/${total})...`;
            return thumb;
          },
        );

        const knownMeta: ImageMeta[] = preparedImages.map((img) => ({
          id: img.id,
          filename: img.filename,
          orientation: img.orientation,
        }));
        this.knownImages = knownMeta;

        const promptText =
          "Analyze and curate these uploaded photos into an Instagram carousel.";
        this.messages.push({
          id: `sys-${Date.now()}`,
          role: "user",
          content: `Analyzing ${total} image(s)...`,
          timestamp: new Date(),
        });
        this.scrollChatToBottom(chatScrollRef);

        this.agentStatus = "Curating carousel...";
        const data = await this.sendChat(
          {
            message: promptText,
            history: [],
            images: preparedImages,
            known_images: knownMeta,
            current_pages: [],
          },
          "Failed to process images",
        );

        if (data.pages.length > 0) {
          const framed = await this.renderPagesLocally(data.pages);
          this.setFramedImages(framed);
          this.currentPages = data.pages;
        }

        const feedback =
          data.feedback || `Done. Finished processing ${total} image(s).`;
        this.appendHistory(promptText, feedback);
        this.messages.push({
          id: `msg-${Date.now()}`,
          role: "assistant",
          content: feedback,
          timestamp: new Date(),
        });
      } catch (error) {
        console.error(error);
        this.messages.push({
          id: `err-${Date.now()}`,
          role: "assistant",
          content: this.formatErrorMessage(
            error,
            "Sorry, I encountered an error communicating with the backend.",
            "⚠️ **High Demand**\nI've temporarily reached my AI limit. Please try again soon.",
          ),
          timestamp: new Date(),
        });
      } finally {
        this.isProcessing = false;
        this.agentStatus = null;
        this.chatOpen = true;
        this.scrollChatToBottom(chatScrollRef);
      }
    }
  }

  async handleSendMessage(chatScrollRef: HTMLElement | null) {
    if (this.inputMessage.trim() && !this.isSending) {
      const userMessageStr = this.inputMessage.trim();
      this.messages.push({
        id: `msg-${Date.now()}`,
        role: "user",
        content: userMessageStr,
        timestamp: new Date(),
      });
      this.inputMessage = "";
      this.isSending = true;
      this.scrollChatToBottom(chatScrollRef);

      try {
        const data = await this.sendChat(
          {
            message: userMessageStr,
            history: this.chatHistory.slice(-MAX_CHAT_HISTORY_TURNS),
            images: [],
            known_images: this.knownImages,
            current_pages: this.currentPages,
          },
          "Failed to send message",
        );

        if (data.pages.length > 0) {
          const framed = await this.renderPagesLocally(data.pages);
          this.setFramedImages(framed);
          this.currentPages = data.pages;
        }

        this.appendHistory(userMessageStr, data.feedback);
        this.messages.push({
          id: `msg-${Date.now()}`,
          role: "assistant",
          content: data.feedback,
          timestamp: new Date(),
        });
      } catch (error) {
        console.error(error);
        this.messages.push({
          id: `err-${Date.now()}`,
          role: "assistant",
          content: this.formatErrorMessage(
            error,
            "Sorry, an error occurred.",
            "⚠️ **High Demand**\nPlease try again soon.",
          ),
          timestamp: new Date(),
        });
      } finally {
        this.isSending = false;
        this.agentStatus = null;
        this.scrollChatToBottom(chatScrollRef);
      }
    }
  }

  handleGenerateCaption(chatScrollRef: HTMLElement | null) {
    this.inputMessage =
      "Please generate a short, professional Instagram caption and relevant hashtags for these framed images.";
    this.chatOpen = true;
    this.handleSendMessage(chatScrollRef);
  }
}

export const appState = new AppState();
