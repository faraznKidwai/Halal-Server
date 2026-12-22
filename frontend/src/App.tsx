import { useEffect, useState } from "react";
import { DbResponse, apiFetch, getAdminToken, setAdminToken } from "./api";
import CompanyView from "./components/CompanyView";
import FormulaEditorView from "./components/FormulaEditorView";
import ScreeningView from "./components/ScreeningView";
import Stage3TableView from "./components/Stage3TableView";

type ViewId = "screening" | "stage3" | "formulas" | "company";

export default function App() {
  const [activeView, setActiveView] = useState<ViewId>("screening");
  const [db, setDb] = useState<DbResponse>({
    counts: { halal: 0, haram: 0, pending: 0, total: 0 },
    halal: {},
    haram: {},
    pending: {},
    all: [],
  });
  const [tokenInput, setTokenInput] = useState(getAdminToken());
  const [tokenSaved, setTokenSaved] = useState(false);

  const loadDb = async () => {
    try {
      const data = await apiFetch<DbResponse>("/api/db");
      setDb(data);
    } catch {
      // Ignore initial load errors if auth token is required before entry
    }
  };

  useEffect(() => {
    loadDb();
  }, []);

  const handleSaveToken = () => {
    setAdminToken(tokenInput);
    setTokenSaved(true);
    setTimeout(() => setTokenSaved(false), 2000);
    loadDb();
  };

  const navItems: Array<{ id: ViewId; label: string }> = [
    { id: "screening", label: "1. Screening" },
    { id: "stage3", label: `2. Stage 3 Table (${db.counts.total})` },
    { id: "formulas", label: "3. Formula Editor" },
    { id: "company", label: "4. Company View" },
  ];

  return (
    <div style={{ minHeight: "100vh", background: "#ffffff", color: "#111827" }}>
      <header
        style={{
          borderBottom: "1px solid #e5e7eb",
          padding: "0.85rem 1.5rem",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "0.75rem",
          background: "#ffffff",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
          <strong style={{ fontSize: "1.1rem" }}>Shariah Equity Screener</strong>
          <nav style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            {navItems.map((item) => {
              const active = activeView === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveView(item.id);
                    if (item.id === "stage3") loadDb();
                  }}
                  style={{
                    background: active ? "#111827" : "#ffffff",
                    color: active ? "#ffffff" : "#111827",
                    borderColor: active ? "#111827" : "#d1d5db",
                  }}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="Remote Access Token (optional)"
            style={{ width: 205, fontSize: "0.82rem", padding: "0.4rem 0.6rem" }}
          />
          <button
            onClick={handleSaveToken}
            style={{ fontSize: "0.82rem", padding: "0.4rem 0.65rem" }}
          >
            {tokenSaved ? "Saved" : "Set Token"}
          </button>
        </div>
      </header>

      <main style={{ maxWidth: 1320, margin: "0 auto", padding: "1.5rem" }}>
        {activeView === "screening" && (
          <ScreeningView
            allRecords={db.all}
            onScreeningComplete={loadDb}
            onOpenStage3Table={() => setActiveView("stage3")}
          />
        )}
        {activeView === "stage3" && (
          <Stage3TableView
            records={db.all}
            counts={db.counts}
            onRefresh={loadDb}
          />
        )}
        {activeView === "formulas" && <FormulaEditorView />}
        {activeView === "company" && <CompanyView />}
      </main>
    </div>
  );
}
