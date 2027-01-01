import type {
  RecommendationRequest,
  RecommendationResponse,
} from "../types/recommendation";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

export async function getRecommendation(
  request: RecommendationRequest
): Promise<RecommendationResponse> {
  const response = await fetch(
    `${API_BASE_URL}/recommendations`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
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