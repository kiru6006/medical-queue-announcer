import { useState } from "react";

export function App() {
  const [audioEnabled, setAudioEnabled] = useState(false);

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: "2rem 3rem",
        boxSizing: "border-box",
      }}
    >
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ margin: 0, fontSize: "2.25rem" }}>Medicall Queue Display</h1>
          <p style={{ margin: "0.25rem 0 0", color: "#94a3b8" }}>
            Privacy Default: Token Only · Awaiting Device Pairing (Gate 3)
          </p>
        </div>
        <div
          role="status"
          style={{
            padding: "0.5rem 1rem",
            borderRadius: "0.5rem",
            background: "#7f1d1d",
            color: "#fecaca",
            fontWeight: 700,
          }}
        >
          DISCONNECTED · NOT PAIRED
        </div>
      </header>

      <section style={{ textAlign: "center", padding: "3rem 0" }}>
        <p style={{ fontSize: "1.5rem", letterSpacing: "0.12em", color: "#38bdf8", margin: 0 }}>
          NOW CALLING
        </p>
        <div style={{ fontSize: "6rem", fontWeight: 800, margin: "1rem 0" }}>--</div>
        {!audioEnabled && (
          <button
            type="button"
            onClick={() => setAudioEnabled(true)}
            style={{
              padding: "1rem 2rem",
              fontSize: "1.25rem",
              fontWeight: 700,
              background: "#2563eb",
              color: "#ffffff",
              border: "none",
              borderRadius: "0.75rem",
              cursor: "pointer",
            }}
          >
            Enable Audio Announcements
          </button>
        )}
      </section>

      <footer style={{ borderTop: "1px solid #1e293b", paddingTop: "1rem", color: "#cbd5e1" }}>
        Please wait for your consultation token to be announced before entering the consultation room.
      </footer>
    </main>
  );
}
