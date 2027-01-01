import type {
  RecommendationRequest,
  RecommendationResponse,
} from "../types/recommendation";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

export async function getRecommendation(
  request: RecommendationRequest,
  accessToken?: string
): Promise<RecommendationResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(
    `${API_BASE_URL}/recommendations`,
    {
      method: "POST",
      headers,
      body: JSON.stringify(request),
    }
  );

  if (!response.ok) {
    const body = await response.json().catch(() => null);

    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : `Request failed (${response.status})`
    );
  }

  return await response.json();
}
