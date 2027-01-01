import { useState } from "react";
import { getRecommendation } from "../services/recommendation";
import type { RecommendationResponse } from "../types/recommendation";

export default function RecommendationForm() {
  const [requirements, setRequirements] = useState("");
  const [result, setResult] = useState<RecommendationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const response = await getRecommendation({ requirements });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <form onSubmit={handleSubmit}>
        <label htmlFor="requirements">System requirements</label>

        <textarea
          id="requirements"
          value={requirements}
          onChange={(event) => setRequirements(event.target.value)}
          placeholder="Describe the system you want to build..."
          rows={6}
          minLength={10}
          maxLength={5000}
          required
        />

        <button type="submit" disabled={loading}>
          {loading ? "Generating..." : "Generate recommendation"}
        </button>
      </form>

      {error && <p role="alert">{error}</p>}

      {result && (
        <section className="result">
          <h2>{result.recommendation}</h2>
          <p>{result.reasoning}</p>
        </section>
      )}
    </>
  );
}