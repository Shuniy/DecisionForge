import { useState } from "react";
import { getRecommendation } from "../services/recommendation";
import type { ConversationTurn } from "../types/recommendation";

export default function RecommendationForm() {
  const [requirements, setRequirements] = useState("");
  const [history, setHistory] = useState<ConversationTurn[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [accessToken, setAccessToken] = useState("");

  async function handleSubmit(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      const response = await getRecommendation({
        requirements,
        history: history.slice(-5)
      }, accessToken);

      setHistory(previous => [
        ...previous,
        { requirements, response }
      ]);

      setRequirements("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Request failed"
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      {history.map((turn, index) => (
        <section className="result" key={index}>
          <p><strong>You:</strong> {turn.requirements}</p>

          <h2>{turn.response.recommendation}</h2>
          <p>{turn.response.reasoning}</p>
          {(turn.response.citations ?? []).length > 0 && (
            <div>
              <h3>Sources</h3>

              <ul>
                {turn.response.citations?.map(source => (
                  <li key={source.source_id}>
                    <strong>
                      {source.source_id}: {source.filename}
                    </strong>

                    {source.page_number !== null &&
                      ` — Page ${source.page_number}`}

                    <p>{source.excerpt}</p>

                    <small>
                      Similarity: {source.similarity.toFixed(3)}
                    </small>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      ))}

      <form onSubmit={handleSubmit}>
        <label htmlFor="access-token">Demo access token (if required)</label>
        <input
          id="access-token"
          type="password"
          autoComplete="off"
          value={accessToken}
          onChange={event => setAccessToken(event.target.value)}
          disabled={loading}
        />

        <label htmlFor="requirements">
          System requirements or follow-up question
        </label>

        <textarea
          id="requirements"
          value={requirements}
          onChange={event => setRequirements(event.target.value)}
          rows={6}
          minLength={10}
          maxLength={5000}
          disabled={loading}
          required
        />

        <button type="submit" disabled={loading}>
          {loading ? "Generating..." : "Generate recommendation"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() => setHistory([])}
        >
          New conversation
        </button>
      </form>

      {error && <p role="alert">{error}</p>}
    </>
  );
}
