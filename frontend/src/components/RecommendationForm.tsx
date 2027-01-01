import { useState } from "react";

export default function RecommendationForm() {
  const [requirements, setRequirements] = useState("");

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    console.log(requirements);
  }

  return (
    <form onSubmit={handleSubmit}>
      <label htmlFor="requirements">
        System requirements
      </label>

      <textarea
        id="requirements"
        value={requirements}
        onChange={(event) => setRequirements(event.target.value)}
        placeholder="Describe the system you want to build..."
        rows={6}
        required
      />

      <button type="submit">Generate recommendation</button>
    </form>
  );
}