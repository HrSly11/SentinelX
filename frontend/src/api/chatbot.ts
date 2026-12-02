import { apiClient } from "@/api/client";
import type { ChatbotStatusResponse, ChatRequest, ChatResponse } from "@/types/api";

export async function getChatbotStatus(): Promise<ChatbotStatusResponse> {
  const { data } = await apiClient.get<ChatbotStatusResponse>("/ai/chatbot/status");
  return data;
}

export async function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>("/ai/chat", payload);
  return data;
}
