import { useRef, useState, type FormEvent } from "react";

import {
  uploadDocument,
  getDocuments,
} from "../services/document";

import type { DocumentSummary } from "../types/document";

export default function DocumentManager() {
  const [token, setToken] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const fileInput = useRef<HTMLInputElement>(null);

  async function refreshDocuments() {
    const result = await getDocuments(token.trim());

    setDocuments(result);
    setLoaded(true);
  }

  async function handleLoad() {
    setBusy(true);
    setError("");

    try {
      await refreshDocuments();
    } catch (err) {
      setLoaded(false);
      setDocuments([]);

      setError(
        err instanceof Error ? err.message : "Loading failed."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (!file || !token.trim() || busy) return;

    setBusy(true);
    setError("");
    setMessage("");

    let indexed = false;

    try {
      const result = await uploadDocument(file, token.trim());

      indexed = true;

      setMessage(
        `${result.filename} indexed successfully (${result.chunk_count} chunks).`
      );

      setFile(null);

      if (fileInput.current) {
        fileInput.current.value = "";
      }

      await refreshDocuments();
    } catch (err) {
      if (indexed) {
        setLoaded(false);
        setError("Document indexed, but list refresh failed.");
      } else {
        setError(
          err instanceof Error ? err.message : "Upload failed."
        );
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="knowledge-base">
      <h2>Knowledge base</h2>

      <form onSubmit={handleUpload}>
        <label htmlFor="upload-token">Document upload token</label>

        <input
          id="upload-token"
          type="password"
          value={token}
          autoComplete="off"
          disabled={busy}
          onChange={event => {
            setToken(event.target.value);
            setDocuments([]);
            setLoaded(false);
            setMessage("");
            setError("");
          }}
        />

        <label htmlFor="document-file">Document</label>

        <input
          id="document-file"
          ref={fileInput}
          type="file"
          accept=".pdf,.md,.txt"
          disabled={busy}
          onChange={event =>
            setFile(event.target.files?.[0] ?? null)
          }
        />

        <button
          type="submit"
          disabled={busy || !file || !token.trim()}
        >
          {busy ? "Processing..." : "Upload and index"}
        </button>

        <button
          type="button"
          disabled={busy || !token.trim()}
          onClick={handleLoad}
        >
          Load indexed documents
        </button>
      </form>

      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}

      {loaded && (
        <div className="result">
          <h3>Indexed documents</h3>

          {documents.length === 0 ? (
            <p>No documents indexed.</p>
          ) : (
            <ul>
              {documents.map(document => (
                <li key={document.document_id}>
                  <strong>{document.filename}</strong>
                  {" — "}
                  {document.chunk_count} chunks
                  <p>
                    <small>
                      {new Date(document.created_at).toLocaleString()}
                    </small>
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}