export type Orientation = "horizontal" | "vertical";

export type PageLayout = {
  full_frame: boolean;
  images: string[];
};

export type ImageMeta = {
  id: string;
  filename: string;
  orientation: Orientation;
};

export type HistoryTurn = {
  role: "user" | "model";
  text: string;
};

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
  file: File;
};

export type LightboxSource = "uploaded" | "framed";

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
