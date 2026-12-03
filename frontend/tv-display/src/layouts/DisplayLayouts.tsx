export interface MaskedQueueItem {
  queue_entry_id: string;
  token_number: string;
  display_name: string | null;
  patient_code: string | null;
  room_number: string | null;
  doctor_name: string;
  status: string;
  recall_count: number;
}

export interface SnapshotData {
  display_id: string;
  hospital_name: string;
  display_name: string;
  layout_mode: string;
  privacy_mode: string;
  is_primary_audio: boolean;
  fencing_epoch: number;
  latest_sequence: number;
  now_calling: MaskedQueueItem[];
  upcoming: MaskedQueueItem[];
}

export function LayoutDisconnected({ message }: { message: string }) {
  return (
    <section
      role="alert"
      style={{
        background: "#450a0a",
        border: "2px solid #ef4444",
        borderRadius: "1rem",
        padding: "2.5rem",
        textAlign: "center",
      }}
    >
      <h2 style={{ margin: 0, fontSize: "2.5rem", color: "#fecaca" }}>
        DISPLAY DISCONNECTED
      </h2>
      <p style={{ fontSize: "1.25rem", color: "#fee2e2", marginTop: "0.75rem" }}>{message}</p>
    </section>
  );
}

export function LayoutHighlight({ item }: { item: MaskedQueueItem }) {
  return (
    <section
      style={{
        background: "#1e3a8a",
        border: "3px solid #38bdf8",
        borderRadius: "1rem",
        padding: "3rem",
        textAlign: "center",
      }}
    >
      <p style={{ margin: 0, fontSize: "1.75rem", letterSpacing: "0.14em", color: "#bae6fd" }}>
        NOW CALLING
      </p>
      <div style={{ fontSize: "7rem", fontWeight: 900, margin: "0.5rem 0", color: "#ffffff" }}>
        {item.token_number}
      </div>
      {item.display_name && (
        <div style={{ fontSize: "2.5rem", fontWeight: 700, color: "#e0f2fe" }}>
          {item.display_name}
        </div>
      )}
      <div style={{ fontSize: "2.25rem", marginTop: "1rem", color: "#fde047", fontWeight: 700 }}>
        {item.room_number ?? "Consultation Room"} · {item.doctor_name}
      </div>
      <p style={{ marginTop: "1rem", fontSize: "1.35rem", color: "#cbd5e1" }}>
        Please proceed to the consultation room
      </p>
    </section>
  );
}

export function LayoutMultiDoctor({ snapshot }: { snapshot: SnapshotData }) {
  return (
    <table
      style={{
        width: "100%",
        borderCollapse: "collapse",
        fontSize: "1.5rem",
        background: "#0f172a",
        borderRadius: "0.75rem",
        overflow: "hidden",
      }}
    >
      <thead>
        <tr style={{ background: "#1e293b", textAlign: "left" }}>
          <th style={{ padding: "1rem" }}>Room</th>
          <th style={{ padding: "1rem" }}>Doctor</th>
          <th style={{ padding: "1rem" }}>Now Calling</th>
          <th style={{ padding: "1rem" }}>Status</th>
        </tr>
      </thead>
      <tbody>
        {snapshot.now_calling.length === 0 ? (
          <tr>
            <td colSpan={4} style={{ padding: "2rem", textAlign: "center", color: "#94a3b8" }}>
              No active calls
            </td>
          </tr>
        ) : (
          snapshot.now_calling.map((item) => (
            <tr key={item.queue_entry_id} style={{ borderTop: "1px solid #334155" }}>
              <td style={{ padding: "1rem", fontWeight: 700 }}>{item.room_number ?? "--"}</td>
              <td style={{ padding: "1rem" }}>{item.doctor_name}</td>
              <td style={{ padding: "1rem", fontSize: "2rem", fontWeight: 800, color: "#38bdf8" }}>
                {item.token_number}
                {item.display_name ? ` (${item.display_name})` : ""}
              </td>
              <td style={{ padding: "1rem", color: "#fde047" }}>{item.status}</td>
            </tr>
          ))
        )}
      </tbody>
    </table>
  );
}

export function LayoutSplitScreen({ snapshot }: { snapshot: SnapshotData }) {
  const active = snapshot.now_calling[0] ?? null;
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }}>
      <div>
        {active ? (
          <LayoutHighlight item={active} />
        ) : (
          <section
            style={{
              background: "#0f172a",
              borderRadius: "1rem",
              padding: "3rem",
              textAlign: "center",
              color: "#94a3b8",
            }}
          >
            Waiting for next patient call...
          </section>
        )}
      </div>
      <div>
        <LayoutMultiDoctor snapshot={snapshot} />
      </div>
    </div>
  );
}
