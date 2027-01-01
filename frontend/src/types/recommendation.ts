export interface RecommendationRequest {
  requirements: string;
}

export interface RecommendationResponse {
  recommendation: string;
  reasoning: string;
}