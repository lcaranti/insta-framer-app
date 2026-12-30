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

export type Usage = {
  today: {
    images_used: number;
    images_limit: number;
    chats_used: number;
    chats_limit: number;
  };
  month: {
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
  };
};
