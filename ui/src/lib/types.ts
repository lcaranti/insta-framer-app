export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
};

export type UploadedImage = {
  id: string;
  file: File;
  previewUrl: string;
  aspectRatio?: number;
};

export type FramedImage = {
  id: string;
  url: string;
  label: string;
};
