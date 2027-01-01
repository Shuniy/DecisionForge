import RecommendationForm from "./components/RecommendationForm";
import DocumentManager from "./components/DocumentManager";

import "./App.css";

export default function App() {
  const uploadsEnabled =
    import.meta.env.VITE_DOCUMENT_UPLOAD_ENABLED === "true";

  return (
    <main>
      <h1>DecisionForge</h1>
      <p>Explore architecture decisions and trade-offs.</p>

      {uploadsEnabled && <DocumentManager />}

      <RecommendationForm />
    </main>
  );
}