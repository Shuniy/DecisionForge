export interface RecommendationResponse {
  recommendation: string;
  reasoning: string;
}

export interface ConversationTurn {
  requirements: string;
  response: RecommendationResponse;
}

export interface RecommendationRequest {
  requirements: string;
  history?: ConversationTurn[];
}