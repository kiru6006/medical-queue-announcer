import { useCallback, useEffect, useRef, useState } from "react";
import { DEMO_CHANNEL_NAME, demoFetch } from "../../../packages/demo-engine/src/index";
import {
  WebSpeechTtsProvider,
  ZoneAudioQueue,
  type PlaybackAckStatus,
} from "./audio/zoneAudioQueue";
import {
  LayoutDisconnected,
  LayoutHighlight,
  LayoutMultiDoctor,
  LayoutSplitScreen,
  type SnapshotData,
} from "./layouts/DisplayLayouts";
import { DisplayEventProcessor, type DisplayEventEnvelope } from "./sync/eventProcessor";

const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === "true";
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const WS_BASE = import.meta.env.VITE_WS_BASE_URL ?? "ws://localhost:8000";
const STORAGE_KEY = "mq_tv_device_token";
const apiFetch: typeof fetch = IS_DEMO_MODE ? demoFetch : window.fetch.bind(window);

export function App() {
  const [deviceToken, setDeviceToken] = useState<string>(() =>
    sessionStorage.getItem(STORAGE_KEY) ?? "",
  );
  const [pairingInput, setPairingInput] = useState("");
  const [pairingError, setPairingError] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<SnapshotData | null>(null);
  const [connectionState, setConnectionState] = useState<"CONNECTED" | "RECONNECTING" | "OFFLINE">(
    "OFFLINE",
  );
  const [audioEnabled, setAudioEnabled] = useState(false);

  const processorRef = useRef(new DisplayEventProcessor(0));
  const audioQueueRef = useRef<ZoneAudioQueue | null>(null);

  const sendAck = useCallback(
    async (announcementEventId: string, status: PlaybackAckStatus) => {
      if (!deviceToken) return;
      try {
        await apiFetch(`${API_BASE}/api/v1/announcements/${announcementEventId}/ack`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Device-Token": deviceToken,
          },
          body: JSON.stringify({ status }),
        });
      } catch {
        // Network failures reported via heartbeat & disconnect banner
      }
    },
    [deviceToken],
  );

  const fetchSnapshot = useCallback(async () => {
    if (!deviceToken) return;
    try {
      const res = await apiFetch(`${API_BASE}/api/v1/displays/snapshot`, {
        headers: { "X-Device-Token": deviceToken },
      });
      if (!res.ok) {
        setConnectionState("OFFLINE");
        return;
      }
      const data = (await res.json()) as SnapshotData;
      setSnapshot(data);
      processorRef.current.resetCursor(data.latest_sequence);
      if (!audioQueueRef.current) {
        audioQueueRef.current = new ZoneAudioQueue(new WebSpeechTtsProvider(), sendAck, {
          isPrimaryAudio: data.is_primary_audio,
          audioEnabled,
        });
      } else {
        audioQueueRef.current.setPrimaryAudio(data.is_primary_audio);
      }
    } catch {
      setConnectionState("OFFLINE");
    }
  }, [audioEnabled, deviceToken, sendAck]);

  useEffect(() => {
    audioQueueRef.current?.setAudioEnabled(audioEnabled);
  }, [audioEnabled]);

  useEffect(() => {
    if (!deviceToken) return;
    void fetchSnapshot();

    const handleEnvelope = (parsed: DisplayEventEnvelope) => {
      if (!parsed.event_id) return;
      processorRef.current.process(
        parsed,
        (evt) => {
          void fetchSnapshot();
          if (
            (evt.event_type === "patient.called" || evt.event_type === "patient.recalled") &&
            typeof evt.payload.announcement_event_id === "string" &&
            typeof evt.payload.rendered_text === "string"
          ) {
            audioQueueRef.current?.enqueue({
              announcementEventId: evt.payload.announcement_event_id,
              text: evt.payload.rendered_text,
              languageCode: "en-IN",
            });
          }
        },
        () => {
          void fetchSnapshot();
        },
      );
    };

    if (IS_DEMO_MODE) {
      setConnectionState("CONNECTED");
      const channel =
        typeof BroadcastChannel !== "undefined" ? new BroadcastChannel(DEMO_CHANNEL_NAME) : null;
      if (channel) {
        channel.onmessage = (ev: MessageEvent) => {
          handleEnvelope(ev.data as DisplayEventEnvelope);
        };
      }
      const onStorage = () => {
        void fetchSnapshot();
      };
      window.addEventListener("storage", onStorage);
      return () => {
        channel?.close();
        window.removeEventListener("storage", onStorage);
      };
    }

    let closed = false;
    let attempt = 0;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;

    const connect = () => {
      if (closed) return;
      ws = new WebSocket(`${WS_BASE}/api/v1/ws/display`, [`device-token.${deviceToken}`]);
      ws.onopen = () => {
        attempt = 0;
        setConnectionState("CONNECTED");
      };
      ws.onmessage = (msg) => {
        try {
          handleEnvelope(JSON.parse(String(msg.data)) as DisplayEventEnvelope);
        } catch {
          // Ignore malformed frames
        }
      };
      ws.onclose = () => {
        if (closed) return;
        setConnectionState("RECONNECTING");
        const delayMs = Math.min(30000, 1000 * 2 ** attempt);
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delayMs);
      };
    };

    connect();
    const hbInterval = window.setInterval(() => {
      void apiFetch(`${API_BASE}/api/v1/displays/heartbeat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Device-Token": deviceToken,
        },
        body: JSON.stringify({ audio_enabled: audioEnabled }),
      }).catch(() => {});
    }, 15000);

    return () => {
      closed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      window.clearInterval(hbInterval);
      ws?.close();
    };
  }, [audioEnabled, deviceToken, fetchSnapshot]);

  const handlePair = async () => {
    setPairingError(null);
    try {
      const res = await apiFetch(`${API_BASE}/api/v1/displays/pair`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pairing_code: pairingInput.trim() }),
      });
      if (!res.ok) {
        setPairingError("Invalid or expired pairing code.");
        return;
      }
      const data = (await res.json()) as { device_token: string };
      sessionStorage.setItem(STORAGE_KEY, data.device_token);
      setDeviceToken(data.device_token);
    } catch {
      setPairingError("Cannot reach backend API.");
    }
  };

  if (!deviceToken) {
    return (
      <main
        style={{
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          padding: "2rem",
        }}
      >
        <section
          style={{
            maxWidth: "480px",
            width: "100%",
            background: "#1e293b",
            padding: "2rem",
            borderRadius: "1rem",
          }}
        >
          <h1 style={{ marginTop: 0 }}>Pair Waiting-Room TV</h1>
          <p style={{ color: "#cbd5e1" }}>
            Enter the short-lived pairing code generated by Hospital Admin. No credentials are stored
            in the URL.
          </p>
          {pairingError && (
            <p role="alert" style={{ color: "#fca5a5", fontWeight: 700 }}>
              {pairingError}
            </p>
          )}
          <input
            type="text"
            value={pairingInput}
            onChange={(e) => setPairingInput(e.target.value)}
            placeholder="PAIR-XXXXXXXX"
            style={{
              width: "100%",
              padding: "0.75rem",
              fontSize: "1.25rem",
              boxSizing: "border-box",
              marginBottom: "1rem",
              borderRadius: "0.5rem",
              border: "1px solid #475569",
            }}
          />
          <button
            type="button"
            onClick={() => void handlePair()}
            style={{
              width: "100%",
              padding: "0.9rem",
              fontSize: "1.1rem",
              fontWeight: 700,
              background: "#2563eb",
              color: "#fff",
              border: "none",
              borderRadius: "0.5rem",
              cursor: "pointer",
            }}
          >
            Pair Display Device
          </button>
        </section>
      </main>
    );
  }

  const firstCalling = snapshot?.now_calling[0] ?? null;

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: "2rem 3rem",
        boxSizing: "border-box",
        gap: "1.5rem",
      }}
    >
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ margin: 0, fontSize: "2.25rem" }}>
            {snapshot?.hospital_name ?? "Medicall Queue Display"}
          </h1>
          <p style={{ margin: "0.25rem 0 0", color: "#94a3b8" }}>
            {snapshot?.display_name ?? "Display"} · Privacy: {snapshot?.privacy_mode ?? "TOKEN_ONLY"}
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
          <span
            role="status"
            style={{
              padding: "0.5rem 1rem",
              borderRadius: "0.5rem",
              background: connectionState === "CONNECTED" ? "#14532d" : "#7f1d1d",
              color: connectionState === "CONNECTED" ? "#bbf7d0" : "#fecaca",
              fontWeight: 700,
            }}
          >
            {connectionState}
          </span>
          {!audioEnabled && (
            <button
              type="button"
              onClick={() => setAudioEnabled(true)}
              style={{
                padding: "0.6rem 1.2rem",
                fontWeight: 700,
                background: "#2563eb",
                color: "#fff",
                border: "none",
                borderRadius: "0.5rem",
                cursor: "pointer",
              }}
            >
              Enable Audio
            </button>
          )}
        </div>
      </header>

      {connectionState !== "CONNECTED" && !snapshot ? (
        <LayoutDisconnected message="Waiting for live connection to clinic queue server..." />
      ) : snapshot?.layout_mode === "LAYOUT_F" ? (
        <LayoutSplitScreen snapshot={snapshot} />
      ) : snapshot?.layout_mode === "LAYOUT_B" || snapshot?.layout_mode === "LAYOUT_D" ? (
        <LayoutMultiDoctor snapshot={snapshot} />
      ) : firstCalling ? (
        <LayoutHighlight item={firstCalling} />
      ) : (
        <section style={{ textAlign: "center", padding: "4rem 0" }}>
          <p style={{ fontSize: "2rem", color: "#94a3b8" }}>Waiting for next patient call...</p>
        </section>
      )}

      {snapshot && snapshot.upcoming.length > 0 && (
        <section>
          <h2 style={{ margin: "0 0 0.75rem", color: "#94a3b8", fontSize: "1.25rem" }}>
            UPCOMING TOKENS
          </h2>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
            {snapshot.upcoming.slice(0, 6).map((item) => (
              <div
                key={item.queue_entry_id}
                style={{
                  background: "#1e293b",
                  padding: "0.75rem 1.5rem",
                  borderRadius: "0.75rem",
                  fontSize: "1.75rem",
                  fontWeight: 700,
                }}
              >
                {item.token_number}
              </div>
            ))}
          </div>
        </section>
      )}

      <footer style={{ borderTop: "1px solid #1e293b", paddingTop: "1rem", color: "#cbd5e1" }}>
        Please proceed to your consultation room only when your token is announced.
      </footer>
    </main>
  );
}
