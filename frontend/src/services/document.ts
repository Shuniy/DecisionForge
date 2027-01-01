import type {
  DocumentIndexResponse,
  DocumentSummary,
} from "../types/document";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

async function parseResponse<T>(
  response: Response
): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => null);

    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : `Request failed (${response.status})`
    );
  }

  return response.json();
}

export async function uploadDocument(
  file: File,
  token: string
): Promise<DocumentIndexResponse> {
  const formData = new FormData();

  formData.append("file", file);

  const response = await fetch(
    `${API_BASE_URL}/documents`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    }
  );

  return parseResponse<DocumentIndexResponse>(response);
}

export async function getDocuments(
  token: string
): Promise<DocumentSummary[]> {
  const response = await fetch(
    `${API_BASE_URL}/documents`,
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return parseResponse<DocumentSummary[]>(response);
}