import { tick } from "svelte";
import type { UploadedImage, FramedImage, Message } from "./types.js";
import { authState } from "$lib/auth.svelte.js";

const API_BASE_URL = "http://localhost:8000/api";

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

  async handleAnalyze(chatScrollRef: HTMLElement | null) {
    if (this.uploadedImages.length === 0 || this.isProcessing) return;

    this.isProcessing = true;
    this.framedImages = [];

    let promptSuffix = "Please analyze and frame these images for Instagram.";

    try {
      const formData = new FormData();
      for (const img of this.uploadedImages) {
        formData.append("files", img.file);
      }

      const token = await authState.user?.getIdToken();
      const headers: HeadersInit = token ? { "Authorization": `Bearer ${token}` } : {};

      const uploadResp = await fetch(`${API_BASE_URL}/upload`, {
        method: "POST",
        headers,
        body: formData,
      });

      if (!uploadResp.ok) {
        if (uploadResp.status === 401) {
          await authState.logout();
          throw new Error("UNAUTHORIZED");
        }
        throw new Error("Failed to upload files");
      }
      const uploadData = await uploadResp.json();
      promptSuffix = uploadData.message;

      const sysMsgId = `sys-${Date.now()}`;
      this.messages.push({
        id: sysMsgId,
        role: "user",
        content: `Analyzing ${this.uploadedImages.length} image(s)...`,
        timestamp: new Date(),
      });
      this.scrollChatToBottom(chatScrollRef);

      const chatHeaders: HeadersInit = { "Content-Type": "application/json" };
      if (token) chatHeaders["Authorization"] = `Bearer ${token}`;

      const chatResp = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: chatHeaders,
        body: JSON.stringify({ message: promptSuffix }),
      });

      if (!chatResp.ok) {
        if (chatResp.status === 401) {
          await authState.logout();
          throw new Error("UNAUTHORIZED");
        }
        if (chatResp.status === 429) throw new Error("QUOTA_EXCEEDED");
        throw new Error("Failed to process images");
      }

      const chatData = await chatResp.json();
      const rawResponse = chatData.response;

      const newFramedImages: FramedImage[] = [];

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

      const cleanedResponse = rawResponse
        .replace(/artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g, "")
        .replace(/!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g, "")
        .trim();

      this.framedImages = newFramedImages;

      this.messages.push({
        id: `msg-${Date.now()}`,
        role: "assistant",
        content:
          cleanedResponse ||
          `Done. Finished processing ${this.uploadedImages.length} image(s).`,
        timestamp: new Date(),
      });
    } catch (error: any) {
      console.error(error);
      let errorMsg = "Sorry, I encountered an error communicating with the backend.";
      if (error.message === "QUOTA_EXCEEDED") {
        errorMsg = "⚠️ **High Demand**\nI've temporarily reached my AI limit. Please try again soon.";
      } else if (error.message === "UNAUTHORIZED") {
        errorMsg = "⚠️ **Session Expired**\nPlease sign in again.";
      }

      this.messages.push({
        id: `err-${Date.now()}`,
        role: "assistant",
        content: errorMsg,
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
      const token = await authState.user?.getIdToken();
      const headers: HeadersInit = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const chatResp = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers,
        body: JSON.stringify({ message: userMessageStr }),
      });

      if (!chatResp.ok) {
        if (chatResp.status === 401) {
          await authState.logout();
          throw new Error("UNAUTHORIZED");
        }
        if (chatResp.status === 429) throw new Error("QUOTA_EXCEEDED");
        throw new Error("Failed to send message");
      }

      const chatData = await chatResp.json();
      let rawResponse = chatData.response;
      const newFramedImages: FramedImage[] = [];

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

      const cleanedResponse = rawResponse
        .replace(/artifact_id:\s*([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)/g, "")
        .replace(/!\[.*?\]\(([a-zA-Z0-9_\-]+\.[a-zA-Z0-9]+)\)/g, "")
        .trim();

      if (newFramedImages.length > 0) {
        this.framedImages = [...newFramedImages, ...this.framedImages];
      }

      this.messages.push({
        id: `msg-${Date.now()}`,
        role: "assistant",
        content: cleanedResponse,
        timestamp: new Date(),
      });
    } catch (error: any) {
      console.error(error);
      let errorMsg = "Sorry, an error occurred.";
      if (error.message === "QUOTA_EXCEEDED") {
        errorMsg = "⚠️ **High Demand**\nPlease try again soon.";
      } else if (error.message === "UNAUTHORIZED") {
        errorMsg = "⚠️ **Session Expired**\nPlease sign in again.";
      }

      this.messages.push({
        id: `err-${Date.now()}`,
        role: "assistant",
        content: errorMsg,
        timestamp: new Date(),
      });
    } finally {
      this.isSending = false;
      this.scrollChatToBottom(chatScrollRef);
    }
  }

  handleGenerateCaption(chatScrollRef: HTMLElement | null) {
    this.inputMessage = "Please generate a short, professional Instagram caption and relevant hashtags for these framed images.";
    this.chatOpen = true;
    this.handleSendMessage(chatScrollRef);
  }
}

export const appState = new AppState();
