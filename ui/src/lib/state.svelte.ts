import { tick } from "svelte";
import type { UploadedImage, FramedImage, Message } from "./types.js";
import { authState } from "$lib/auth.svelte.js";
import { downscaleImageForUpload } from "$lib/appUtils.js";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://localhost:8000/api" : "/api");

const ARTIFACT_ID_REGEX = /artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g;
const MARKDOWN_IMG_REGEX = /!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g;

export class AppState {
  chatOpen = $state(false);
  isMobile = $state(false);
  uploadedImages = $state<UploadedImage[]>([]);
  framedImages = $state<FramedImage[]>([]);
  isProcessing = $state(false);
  isUploading = $state(false);
  isSending = $state(false);
  lightboxImage = $state<FramedImage | null>(null);
  inputMessage = $state("");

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

  handleFilesSelected(files: FileList | File[]) {
    const fileArray = Array.from(files).filter((f) =>
      f.type.startsWith("image/"),
    );
    const newImages: UploadedImage[] = fileArray.map((file) => ({
      id: `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }));
    this.uploadedImages = [...this.uploadedImages, ...newImages];
  }

  handleImageRemoved(id: string) {
    const img = this.uploadedImages.find((i) => i.id === id);
    if (img) URL.revokeObjectURL(img.previewUrl);
    this.uploadedImages = this.uploadedImages.filter((i) => i.id !== id);

    const newRatios = { ...this.aspectRatios };
    delete newRatios[id];
    this.aspectRatios = newRatios;
  }

  handleClearAll() {
    this.uploadedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    this.uploadedImages = [];
    this.framedImages = [];
    this.aspectRatios = {};
    this.framedAspectRatios = {};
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

  private parseFramedResponse(rawResponse: string): {
    framedImages: FramedImage[];
    cleanedResponse: string;
  } {
    const framedImages: FramedImage[] = [];
    const matches = [
      ...rawResponse.matchAll(ARTIFACT_ID_REGEX),
      ...rawResponse.matchAll(MARKDOWN_IMG_REGEX),
    ];

    for (const match of matches) {
      const filename = match[1].replace("file://", "").split("/").pop() || "";
      if (filename && !framedImages.some((img) => img.label === filename)) {
        framedImages.push({
          id: `framed-${Date.now()}-${filename}`,
          url: `${API_BASE_URL}/artifacts/${filename}`,
          label: filename,
        });
      }
    }

    const cleanedResponse = rawResponse
      .replace(ARTIFACT_ID_REGEX, "")
      .replace(MARKDOWN_IMG_REGEX, "")
      .trim();

    return { framedImages, cleanedResponse };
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

  async handleAnalyze(chatScrollRef: HTMLElement | null) {
    if (this.uploadedImages.length > 0 && !this.isProcessing) {
      this.isProcessing = true;
      this.framedImages = [];

      try {
        const uploadTags: string[] = [];
        const authHeaders = await this.getAuthHeaders();

        // Upload one downscaled image per request so multi-photo batches stay well
        // under Firebase Hosting / Cloud Run's 32 MiB per-request body limit.
        for (const img of this.uploadedImages) {
          const preparedFile = await downscaleImageForUpload(img.file);
          const formData = new FormData();
          formData.append("files", preparedFile);

          const uploadResp = await fetch(`${API_BASE_URL}/upload`, {
            method: "POST",
            headers: authHeaders,
            body: formData,
          });
          await this.ensureOk(uploadResp, "Failed to upload files");
          const uploadData = await uploadResp.json();
          for (const item of uploadData.results || []) {
            if (item?.artifact_id) {
              uploadTags.push(`[Uploaded Image] artifact_id: ${item.artifact_id}`);
            }
          }
        }

        const chatMessage =
          "Please include this exact text in your message to use the images:\n" +
          uploadTags.join("\n");

        this.messages.push({
          id: `sys-${Date.now()}`,
          role: "user",
          content: `Analyzing ${this.uploadedImages.length} image(s)...`,
          timestamp: new Date(),
        });
        this.scrollChatToBottom(chatScrollRef);

        const chatResp = await fetch(`${API_BASE_URL}/chat`, {
          method: "POST",
          headers: await this.getAuthHeaders(true),
          body: JSON.stringify({ message: chatMessage }),
        });
        await this.ensureOk(chatResp, "Failed to process images");

        const chatData = await chatResp.json();
        const { framedImages, cleanedResponse } = this.parseFramedResponse(chatData.response);

        this.framedImages = framedImages;
        this.messages.push({
          id: `msg-${Date.now()}`,
          role: "assistant",
          content:
            cleanedResponse ||
            `Done. Finished processing ${this.uploadedImages.length} image(s).`,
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
        this.scrollChatToBottom(chatScrollRef);
        if (!this.isMobile) {
          this.chatOpen = true;
        }
      }
    }
  }

  async handleSendMessage(chatScrollRef: HTMLElement | null) {
    if (!this.inputMessage.trim() || this.isSending) return;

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
      const chatResp = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: await this.getAuthHeaders(true),
        body: JSON.stringify({ message: userMessageStr }),
      });
      await this.ensureOk(chatResp, "Failed to send message");

      const chatData = await chatResp.json();
      const { framedImages, cleanedResponse } = this.parseFramedResponse(chatData.response);

      if (framedImages.length > 0) {
        this.framedImages = [...framedImages, ...this.framedImages];
      }

      this.messages.push({
        id: `msg-${Date.now()}`,
        role: "assistant",
        content: cleanedResponse,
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
      this.scrollChatToBottom(chatScrollRef);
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
