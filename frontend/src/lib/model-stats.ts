import { useEffect, useState } from "react";

// Validation results from RESULTS.md for the two classifiers the server can run.
// The server reports which one it loaded in /health (model_variant): the vector
// model locally, the TF-IDF fallback where PyTorch is not installed (Render).
export interface ModelStats {
  percent: string; // share of the 50 validation notes sorted correctly
  accuracy: string;
  macroF1: string;
}

const STATS: Record<string, ModelStats> = {
  embeddings: { percent: "100%", accuracy: "1.00", macroF1: "1.000" },
  "word+char-stop": { percent: "88%", accuracy: "0.88", macroF1: "0.876" },
};

let pending: Promise<ModelStats | null> | null = null;

function fetchStats(): Promise<ModelStats | null> {
  pending ??= fetch("/health")
    .then((r) => (r.ok ? r.json() : null))
    .then((h) => (h && STATS[h.model_variant]) || null)
    .catch(() => null);
  return pending;
}

/** The validation numbers of the classifier this server is running (null while loading or unknown). */
export function useModelStats(): ModelStats | null {
  const [stats, setStats] = useState<ModelStats | null>(null);
  useEffect(() => {
    let live = true;
    fetchStats().then((s) => live && setStats(s));
    return () => {
      live = false;
    };
  }, []);
  return stats;
}
