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

export interface SourceCitation {
  source_id: string;
  document_id: string;
  filename: string;
  page_number: number | null;
  chunk_index: number;
  excerpt: string;
  similarity: number;
}

export interface RecommendationResponse {
  recommendation: string;
  reasoning: string;
  citations?: SourceCitation[];
}