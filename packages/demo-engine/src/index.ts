/**
 * GitHub Pages static-only Demo Engine (same-origin localStorage + BroadcastChannel).
 *
 * Strictly for static GitHub Pages demonstration (VITE_DEMO_MODE=true) where no
 * backend server exists. Production & local Docker deployments use FastAPI + PostgreSQL 16.
 * All data is strictly fictional (zero PHI).
 */

export const DEMO_CHANNEL_NAME = "medicall_queue_demo_v1";
const STATE_KEY = "medicall_demo_state_v1";
const SESSION_KEY = "medicall_demo_session_v1";

interface DemoUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  roles: string[];
}

interface DemoPatient {
  id: string;
  hospital_id: string;
  patient_code: string;
  full_name: string;
  preferred_display_name: string | null;
  preferred_pronunciation: string | null;
  age: number | null;
  gender: string | null;
  mobile_number: string | null;
  preferred_language: string;
  name_announcement_opt_in: boolean;
  patient_id_display_consent: boolean;
  privacy_preference: string;
  potential_duplicates: string[];
}

interface DemoDoctor {
  id: string;
  hospital_id: string;
  department_id: string;
  default_room_id: string;
  doctor_code: string;
  full_name: string;
  specialization: string;
  token_prefix: string;
  availability_status: string;
}

interface DemoRoom {
  id: string;
  hospital_id: string;
  department_id: string;
  room_number: string;
  name: string;
}

interface DemoQueueEntry {
  id: string;
  hospital_id: string;
  appointment_id: string;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  doctor_id: string;
  room_id: string | null;
  service_date: string;
  token_number: string;
  token_sequence: number;
  status: string;
  priority_level: number;
  priority_reason: string | null;
  checked_in_at: string;
  called_at: string | null;
  consultation_started_at: string | null;
  consultation_completed_at: string | null;
  recall_count: number;
  version: number;
}

interface DemoDisplay {
  id: string;
  hospital_id: string;
  display_code: string;
  name: string;
  layout_mode: string;
  privacy_mode: string;
  is_primary_audio: boolean;
  audio_enabled: boolean;
  status: string;
  room_ids: string[];
  last_heartbeat_at: string | null;
  last_error: string | null;
  pairing_code: string | null;
  pairing_expires_at: string | null;
  device_token: string | null;
}

interface DemoState {
  hospital: {
    id: string;
    code: string;
    name: string;
    timezone: string;
    default_privacy_mode: string;
    default_announcement_mode: string;
    allow_patient_id_on_display: boolean;
    is_active: boolean;
  };
  users: DemoUser[];
  rooms: DemoRoom[];
  doctors: DemoDoctor[];
  patients: DemoPatient[];
  queueEntries: DemoQueueEntry[];
  displays: DemoDisplay[];
  tokenCounters: Record<string, number>;
  sequence: number;
  resolvedAlerts: string[];
}

const HOSP_ID = "11111111-1111-1111-1111-111111111111";
const DEPT_GM = "22222222-2222-2222-2222-222222222201";
const DEPT_CD = "22222222-2222-2222-2222-222222222202";
const ROOM_1 = "33333333-3333-3333-3333-333333333301";
const ROOM_2 = "33333333-3333-3333-3333-333333333302";
const DOC_1 = "44444444-4444-4444-4444-444444444401";
const DOC_2 = "44444444-4444-4444-4444-444444444402";
const DISP_1 = "55555555-5555-5555-5555-555555555501";
const DISP_2 = "55555555-5555-5555-5555-555555555502";

function todayStr(): string {
  return new Date().toISOString().slice(0, 10);
}

function uid(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function createInitialState(): DemoState {
  return {
    hospital: {
      id: HOSP_ID,
      code: "DEMO-HOSP-01",
      name: "Medicall Demo Outpatient Clinic (GitHub Pages Demo)",
      timezone: "Asia/Kolkata",
      default_privacy_mode: "TOKEN_ONLY",
      default_announcement_mode: "TOKEN_ONLY",
      allow_patient_id_on_display: false,
      is_active: true,
    },
    users: [
      { id: "u-super", username: "superadmin", email: "superadmin@demo.local", full_name: "Demo Super Admin", roles: ["SUPER_ADMIN"] },
      { id: "u-admin", username: "hospitaladmin", email: "admin@demo.local", full_name: "Demo Hospital Admin", roles: ["HOSPITAL_ADMIN"] },
      { id: "u-rec", username: "reception", email: "reception@demo.local", full_name: "Demo Receptionist", roles: ["RECEPTIONIST"] },
      { id: "u-doc", username: "dr.anand", email: "dr.anand@demo.local", full_name: "Dr. Anand Demo", roles: ["DOCTOR"] },
      { id: "u-nurse", username: "nurse.meera", email: "nurse@demo.local", full_name: "Nurse Meera Demo", roles: ["NURSE"] },
      { id: "u-op", username: "operator", email: "operator@demo.local", full_name: "Queue Operator Demo", roles: ["QUEUE_OPERATOR"] },
      { id: "u-aud", username: "auditor", email: "auditor@demo.local", full_name: "Auditor Demo", roles: ["AUDITOR"] },
    ],
    rooms: [
      { id: ROOM_1, hospital_id: HOSP_ID, department_id: DEPT_GM, room_number: "Room 01", name: "Consultation Room 01" },
      { id: ROOM_2, hospital_id: HOSP_ID, department_id: DEPT_CD, room_number: "Room 02", name: "Consultation Room 02" },
    ],
    doctors: [
      {
        id: DOC_1,
        hospital_id: HOSP_ID,
        department_id: DEPT_GM,
        default_room_id: ROOM_1,
        doctor_code: "DOC-01",
        full_name: "Dr. Anand Demo",
        specialization: "General Medicine",
        token_prefix: "GM",
        availability_status: "AVAILABLE",
      },
      {
        id: DOC_2,
        hospital_id: HOSP_ID,
        department_id: DEPT_CD,
        default_room_id: ROOM_2,
        doctor_code: "DOC-02",
        full_name: "Dr. Priya Demo",
        specialization: "Cardiology",
        token_prefix: "CD",
        availability_status: "AVAILABLE",
      },
    ],
    patients: [
      {
        id: "p-001",
        hospital_id: HOSP_ID,
        patient_code: "PT10001",
        full_name: "Fictional Patient 01",
        preferred_display_name: "Patient 01",
        preferred_pronunciation: null,
        age: 34,
        gender: "F",
        mobile_number: null,
        preferred_language: "en-IN",
        name_announcement_opt_in: false,
        patient_id_display_consent: false,
        privacy_preference: "TOKEN_ONLY",
        potential_duplicates: [],
      },
      {
        id: "p-002",
        hospital_id: HOSP_ID,
        patient_code: "PT10002",
        full_name: "Fictional Patient 02",
        preferred_display_name: "Patient 02",
        preferred_pronunciation: null,
        age: 48,
        gender: "M",
        mobile_number: null,
        preferred_language: "ta-IN",
        name_announcement_opt_in: false,
        patient_id_display_consent: false,
        privacy_preference: "TOKEN_ONLY",
        potential_duplicates: [],
      },
      {
        id: "p-003",
        hospital_id: HOSP_ID,
        patient_code: "PT10003",
        full_name: "Fictional Patient 03",
        preferred_display_name: "Patient 03",
        preferred_pronunciation: null,
        age: 29,
        gender: "F",
        mobile_number: null,
        preferred_language: "kn-IN",
        name_announcement_opt_in: false,
        patient_id_display_consent: false,
        privacy_preference: "TOKEN_ONLY",
        potential_duplicates: [],
      },
    ],
    queueEntries: [],
    displays: [
      {
        id: DISP_1,
        hospital_id: HOSP_ID,
        display_code: "TV-01",
        name: "Waiting TV 1 (General Medicine)",
        layout_mode: "LAYOUT_A",
        privacy_mode: "TOKEN_ONLY",
        is_primary_audio: true,
        audio_enabled: false,
        status: "OFFLINE",
        room_ids: [ROOM_1, ROOM_2],
        last_heartbeat_at: null,
        last_error: null,
        pairing_code: null,
        pairing_expires_at: null,
        device_token: null,
      },
      {
        id: DISP_2,
        hospital_id: HOSP_ID,
        display_code: "TV-02",
        name: "Waiting TV 2 (Multi-Doctor Grid)",
        layout_mode: "LAYOUT_B",
        privacy_mode: "TOKEN_ONLY",
        is_primary_audio: false,
        audio_enabled: false,
        status: "OFFLINE",
        room_ids: [ROOM_1, ROOM_2],
        last_heartbeat_at: null,
        last_error: null,
        pairing_code: null,
        pairing_expires_at: null,
        device_token: null,
      },
    ],
    tokenCounters: {},
    sequence: 1,
    resolvedAlerts: [],
  };
}

function loadState(): DemoState {
  const raw = localStorage.getItem(STATE_KEY);
  if (!raw) {
    const init = createInitialState();
    localStorage.setItem(STATE_KEY, JSON.stringify(init));
    return init;
  }
  return JSON.parse(raw) as DemoState;
}

function saveState(state: DemoState): void {
  localStorage.setItem(STATE_KEY, JSON.stringify(state));
}

function broadcastEvent(envelope: Record<string, unknown>): void {
  if (typeof BroadcastChannel !== "undefined") {
    const ch = new BroadcastChannel(DEMO_CHANNEL_NAME);
    ch.postMessage(envelope);
    ch.close();
  }
}

function jsonResp(body: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function errResp(status: number, code: string, message: string): Response {
  return jsonResp({ error: { code, message, details: null } }, status);
}

function getCurrentUser(state: DemoState): DemoUser | null {
  const username = localStorage.getItem(SESSION_KEY);
  if (!username) return null;
  return state.users.find((u) => u.username === username) ?? null;
}

function emitDemoEvent(
  state: DemoState,
  eventType: string,
  payload: Record<string, unknown>,
): void {
  state.sequence += 1;
  const envelope = {
    event_id: uid(),
    event_type: eventType,
    sequence_number: state.sequence,
    timestamp: new Date().toISOString(),
    payload,
  };
  saveState(state);
  broadcastEvent(envelope);
}

export async function demoFetch(
  input: RequestInfo | URL,
  init?: RequestInit,
): Promise<Response> {
  const req = input instanceof Request ? input : new Request(input, init);
  const url = new URL(req.url, window.location.origin);
  const path = url.pathname;
  const method = req.method.toUpperCase();
  const state = loadState();

  let body: Record<string, unknown> = {};
  if (method !== "GET" && method !== "HEAD") {
    try {
      const txt = await req.clone().text();
      if (txt) body = JSON.parse(txt) as Record<string, unknown>;
    } catch {
      body = {};
    }
  }

  // Health
  if (path === "/healthz") return jsonResp({ status: "ok" });
  if (path === "/readyz") return jsonResp({ status: "ready", database: "demo-local" });

  // Auth
  if (path === "/api/v1/auth/login" && method === "POST") {
    const identifier = String(body.identifier ?? "").trim();
    const password = String(body.password ?? "");
    const user = state.users.find(
      (u) => u.username === identifier || u.email === identifier,
    );
    if (!user || password !== "DemoPass!2026") {
      return errResp(401, "INVALID_CREDENTIALS", "Invalid username or password");
    }
    localStorage.setItem(SESSION_KEY, user.username);
    return jsonResp({
      user: {
        user_id: user.id,
        hospital_id: HOSP_ID,
        username: user.username,
        email: user.email,
        full_name: user.full_name,
        roles: user.roles,
        permissions: ["demo:all"],
      },
      csrf_token: "demo-csrf-token",
    });
  }

  if (path === "/api/v1/auth/logout" && method === "POST") {
    localStorage.removeItem(SESSION_KEY);
    return jsonResp({ status: "logged_out" });
  }

  if (path === "/api/v1/auth/me" && method === "GET") {
    const user = getCurrentUser(state);
    if (!user) return errResp(401, "UNAUTHENTICATED", "Authentication required");
    return jsonResp({
      user_id: user.id,
      hospital_id: HOSP_ID,
      username: user.username,
      email: user.email,
      full_name: user.full_name,
      roles: user.roles,
      permissions: ["demo:all"],
    });
  }

  // Device-authenticated TV endpoints
  if (path === "/api/v1/displays/pair" && method === "POST") {
    const code = String(body.pairing_code ?? "").trim().toUpperCase();
    const disp = state.displays.find((d) => d.pairing_code === code);
    if (!disp) return errResp(401, "INVALID_PAIRING_CODE", "Invalid or expired pairing code");
    const token = `dev-${uid()}`;
    disp.device_token = token;
    disp.pairing_code = null;
    disp.pairing_expires_at = null;
    disp.status = "ONLINE";
    disp.last_heartbeat_at = new Date().toISOString();
    saveState(state);
    return jsonResp({
      display_id: disp.id,
      hospital_id: HOSP_ID,
      display_name: disp.name,
      device_token: token,
      layout_mode: disp.layout_mode,
      is_primary_audio: disp.is_primary_audio,
    });
  }

  if (path === "/api/v1/displays/snapshot" && method === "GET") {
    const tok = req.headers.get("X-Device-Token");
    const disp = state.displays.find((d) => d.device_token && d.device_token === tok);
    if (!disp) return errResp(401, "INVALID_DEVICE_CREDENTIAL", "Invalid device credential");

    const mapItem = (e: DemoQueueEntry) => {
      const doc = state.doctors.find((d) => d.id === e.doctor_id);
      const room = state.rooms.find((r) => r.id === e.room_id);
      const pat = state.patients.find((p) => p.id === e.patient_id);
      const showName = pat?.name_announcement_opt_in ? pat.full_name : null;
      return {
        queue_entry_id: e.id,
        token_number: e.token_number,
        display_name: showName,
        patient_code: null,
        room_number: room?.room_number ?? null,
        doctor_name: doc?.full_name ?? "Doctor",
        status: e.status,
        recall_count: e.recall_count,
        called_at: e.called_at,
      };
    };

    return jsonResp({
      display_id: disp.id,
      hospital_name: state.hospital.name,
      display_name: disp.name,
      layout_mode: disp.layout_mode,
      privacy_mode: disp.privacy_mode,
      is_primary_audio: disp.is_primary_audio,
      fencing_epoch: 1,
      latest_sequence: state.sequence,
      server_time: new Date().toISOString(),
      now_calling: state.queueEntries
        .filter((e) => e.status === "CALLED" || e.status === "IN_CONSULTATION")
        .map(mapItem),
      upcoming: state.queueEntries
        .filter((e) => e.status === "WAITING")
        .sort((a, b) => b.priority_level - a.priority_level || a.token_sequence - b.token_sequence)
        .map(mapItem),
    });
  }

  if (path === "/api/v1/displays/heartbeat" && method === "POST") {
    const tok = req.headers.get("X-Device-Token");
    const disp = state.displays.find((d) => d.device_token && d.device_token === tok);
    if (!disp) return errResp(401, "INVALID_DEVICE_CREDENTIAL", "Invalid device credential");
    disp.status = "ONLINE";
    disp.audio_enabled = Boolean(body.audio_enabled);
    disp.last_heartbeat_at = new Date().toISOString();
    saveState(state);
    return jsonResp({ display_id: disp.id, status: "ONLINE", server_time: disp.last_heartbeat_at });
  }

  const ackMatch = path.match(/^\/api\/v1\/announcements\/([^/]+)\/ack$/);
  if (ackMatch && method === "POST") {
    const tok = req.headers.get("X-Device-Token");
    const disp = state.displays.find((d) => d.device_token && d.device_token === tok);
    if (!disp) return errResp(401, "INVALID_DEVICE_CREDENTIAL", "Invalid device credential");
    return jsonResp({
      announcement_event_id: ackMatch[1],
      display_device_id: disp.id,
      status: String(body.status ?? "COMPLETED"),
    });
  }

  // Staff-authenticated endpoints below
  const user = getCurrentUser(state);
  if (!user) return errResp(401, "UNAUTHENTICATED", "Authentication required");

  if (path === "/api/v1/hospitals" && method === "GET") {
    return jsonResp([state.hospital]);
  }
  if (path === "/api/v1/doctors" && method === "GET") {
    return jsonResp(state.doctors);
  }
  if (path === "/api/v1/rooms" && method === "GET") {
    return jsonResp(state.rooms);
  }

  // Patients
  if (path === "/api/v1/patients" && method === "GET") {
    const q = (url.searchParams.get("q") ?? "").trim().toLowerCase();
    const list = q
      ? state.patients.filter(
          (p) =>
            p.full_name.toLowerCase().includes(q) ||
            p.patient_code.toLowerCase().includes(q),
        )
      : state.patients;
    return jsonResp(list);
  }

  if (path === "/api/v1/patients" && method === "POST") {
    const nextNum = 10001 + state.patients.length;
    const p: DemoPatient = {
      id: uid(),
      hospital_id: HOSP_ID,
      patient_code: `PT${nextNum}`,
      full_name: String(body.full_name ?? "Fictional Patient").trim(),
      preferred_display_name: null,
      preferred_pronunciation: null,
      age: body.age != null ? Number(body.age) : null,
      gender: body.gender ? String(body.gender) : null,
      mobile_number: body.mobile_number ? String(body.mobile_number) : null,
      preferred_language: String(body.preferred_language ?? "en-IN"),
      name_announcement_opt_in: Boolean(body.name_announcement_opt_in),
      patient_id_display_consent: false,
      privacy_preference: "TOKEN_ONLY",
      potential_duplicates: [],
    };
    state.patients.unshift(p);
    saveState(state);
    return jsonResp(p, 201);
  }

  // Appointments & walk-in check-in
  if (path === "/api/v1/appointments" && method === "POST") {
    const patient = state.patients.find((p) => p.id === body.patient_id);
    const doctor = state.doctors.find((d) => d.id === body.doctor_id);
    if (!patient || !doctor) return errResp(404, "NOT_FOUND", "Patient or doctor not found");

    const seq = (state.tokenCounters[doctor.id] ?? 0) + 1;
    state.tokenCounters[doctor.id] = seq;
    const token = `${doctor.token_prefix}-${String(seq).padStart(3, "0")}`;
    const apptId = uid();
    const entryId = uid();
    const now = new Date().toISOString();

    const entry: DemoQueueEntry = {
      id: entryId,
      hospital_id: HOSP_ID,
      appointment_id: apptId,
      patient_id: patient.id,
      patient_code: patient.patient_code,
      patient_name: patient.full_name,
      doctor_id: doctor.id,
      room_id: null,
      service_date: todayStr(),
      token_number: token,
      token_sequence: seq,
      status: "WAITING",
      priority_level: 0,
      priority_reason: null,
      checked_in_at: now,
      called_at: null,
      consultation_started_at: null,
      consultation_completed_at: null,
      recall_count: 0,
      version: 1,
    };
    state.queueEntries.push(entry);
    emitDemoEvent(state, "patient.checked_in", { queue_entry_id: entry.id, token_number: token });

    return jsonResp(
      {
        id: apptId,
        hospital_id: HOSP_ID,
        patient_id: patient.id,
        doctor_id: doctor.id,
        department_id: doctor.department_id,
        room_id: doctor.default_room_id,
        appointment_code: `APT-${seq}`,
        appointment_type: "WALK_IN",
        service_date: todayStr(),
        scheduled_time: null,
        status: "WAITING",
        checked_in_at: now,
        queue_entry_id: entryId,
        token_number: token,
      },
      201,
    );
  }

  // Doctor queue list
  const queueGetMatch = path.match(/^\/api\/v1\/queues\/([^/]+)$/);
  if (queueGetMatch && method === "GET") {
    const docId = queueGetMatch[1];
    const items = state.queueEntries
      .filter((e) => e.doctor_id === docId)
      .sort((a, b) => b.priority_level - a.priority_level || a.token_sequence - b.token_sequence);
    return jsonResp(items);
  }

  // Call Next
  const callNextMatch = path.match(/^\/api\/v1\/queues\/([^/]+)\/call-next$/);
  if (callNextMatch && method === "POST") {
    const docId = callNextMatch[1];
    const doctor = state.doctors.find((d) => d.id === docId);
    if (!doctor) return errResp(404, "DOCTOR_NOT_FOUND", "Doctor not found");
    const room = state.rooms.find((r) => r.id === doctor.default_room_id);
    const occupied = state.queueEntries.find(
      (e) =>
        e.room_id === doctor.default_room_id &&
        (e.status === "CALLED" || e.status === "IN_CONSULTATION"),
    );
    if (occupied) return errResp(409, "ROOM_OCCUPIED", "Room already occupied");

    const nextEntry = state.queueEntries
      .filter((e) => e.doctor_id === docId && e.status === "WAITING")
      .sort((a, b) => b.priority_level - a.priority_level || a.token_sequence - b.token_sequence)[0];
    if (!nextEntry) return errResp(404, "QUEUE_EMPTY", "No waiting patients");

    nextEntry.status = "CALLED";
    nextEntry.room_id = doctor.default_room_id;
    nextEntry.called_at = new Date().toISOString();
    nextEntry.version += 1;

    const pat = state.patients.find((p) => p.id === nextEntry.patient_id);
    const roomLabel = room?.room_number ?? "Consultation Room";
    const renderedText = pat?.name_announcement_opt_in
      ? `Attention please. Patient ${pat.full_name}, appointment number ${nextEntry.token_number}, please proceed to ${roomLabel}. Thank you.`
      : `Attention please. Token ${nextEntry.token_number}, please proceed to ${roomLabel}. Thank you.`;

    emitDemoEvent(state, "patient.called", {
      queue_entry_id: nextEntry.id,
      token_number: nextEntry.token_number,
      room_number: roomLabel,
      announcement_event_id: uid(),
      rendered_text: renderedText,
    });
    return jsonResp(nextEntry);
  }

  // Entry actions
  const entryActionMatch = path.match(
    /^\/api\/v1\/queue-entries\/([^/]+)\/(recall|undo|start|complete|priority|hold|requeue|transfer)$/,
  );
  if (entryActionMatch && method === "POST") {
    const entryId = entryActionMatch[1];
    const action = entryActionMatch[2];
    const entry = state.queueEntries.find((e) => e.id === entryId);
    if (!entry) return errResp(404, "QUEUE_ENTRY_NOT_FOUND", "Entry not found");

    if (action === "recall") {
      entry.recall_count += 1;
      const room = state.rooms.find((r) => r.id === entry.room_id);
      const roomLabel = room?.room_number ?? "Consultation Room";
      const annId = uid();
      const renderedText = `Recall announcement. Token ${entry.token_number}, please proceed to ${roomLabel}. Thank you.`;
      emitDemoEvent(state, "patient.recalled", {
        queue_entry_id: entry.id,
        token_number: entry.token_number,
        announcement_event_id: annId,
        rendered_text: renderedText,
      });
      return jsonResp({
        queue_entry: entry,
        announcement_event_id: annId,
        rendered_text: renderedText,
      });
    }
    if (action === "undo") {
      entry.status = "WAITING";
      entry.room_id = null;
      entry.called_at = null;
      emitDemoEvent(state, "queue.updated", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
    if (action === "start") {
      entry.status = "IN_CONSULTATION";
      entry.consultation_started_at = new Date().toISOString();
      emitDemoEvent(state, "consultation.started", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
    if (action === "complete") {
      entry.status = "COMPLETED";
      entry.consultation_completed_at = new Date().toISOString();
      let nextCalled: DemoQueueEntry | null = null;
      if (body.call_next) {
        const nextWaiting = state.queueEntries
          .filter((e) => e.doctor_id === entry.doctor_id && e.status === "WAITING")
          .sort((a, b) => b.priority_level - a.priority_level || a.token_sequence - b.token_sequence)[0];
        if (nextWaiting) {
          const doc = state.doctors.find((d) => d.id === entry.doctor_id);
          const room = state.rooms.find((r) => r.id === doc?.default_room_id);
          nextWaiting.status = "CALLED";
          nextWaiting.room_id = doc?.default_room_id ?? null;
          nextWaiting.called_at = new Date().toISOString();
          nextCalled = nextWaiting;
          emitDemoEvent(state, "patient.called", {
            queue_entry_id: nextWaiting.id,
            token_number: nextWaiting.token_number,
            announcement_event_id: uid(),
            rendered_text: `Attention please. Token ${nextWaiting.token_number}, please proceed to ${room?.room_number ?? "Consultation Room"}. Thank you.`,
          });
        }
      }
      emitDemoEvent(state, "consultation.completed", { queue_entry_id: entry.id });
      return jsonResp({ completed_entry: entry, next_called_entry: nextCalled });
    }
    if (action === "priority") {
      entry.priority_level = Number(body.priority_level ?? 0);
      entry.priority_reason = String(body.reason ?? "");
      emitDemoEvent(state, "queue.updated", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
    if (action === "hold") {
      entry.status = "ON_HOLD";
      entry.room_id = null;
      emitDemoEvent(state, "queue.updated", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
    if (action === "requeue") {
      entry.status = "WAITING";
      emitDemoEvent(state, "queue.updated", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
    if (action === "transfer") {
      entry.doctor_id = String(body.target_doctor_id ?? entry.doctor_id);
      entry.room_id = null;
      entry.status = "WAITING";
      emitDemoEvent(state, "patient.transferred", { queue_entry_id: entry.id });
      return jsonResp(entry);
    }
  }

  // Displays admin
  if (path === "/api/v1/displays" && method === "GET") {
    return jsonResp(state.displays);
  }
  if (path === "/api/v1/displays" && method === "POST") {
    const d: DemoDisplay = {
      id: uid(),
      hospital_id: HOSP_ID,
      display_code: String(body.display_code ?? "TV-NEW"),
      name: String(body.name ?? "Waiting TV"),
      layout_mode: String(body.layout_mode ?? "LAYOUT_A"),
      privacy_mode: "TOKEN_ONLY",
      is_primary_audio: Boolean(body.is_primary_audio),
      audio_enabled: false,
      status: "OFFLINE",
      room_ids: [ROOM_1, ROOM_2],
      last_heartbeat_at: null,
      last_error: null,
      pairing_code: null,
      pairing_expires_at: null,
      device_token: null,
    };
    state.displays.push(d);
    saveState(state);
    return jsonResp(d, 201);
  }

  const pairCodeMatch = path.match(/^\/api\/v1\/displays\/([^/]+)\/pairing-code$/);
  if (pairCodeMatch && method === "POST") {
    const disp = state.displays.find((d) => d.id === pairCodeMatch[1]);
    if (!disp) return errResp(404, "DISPLAY_NOT_FOUND", "Display not found");
    const code = `PAIR-${Math.random().toString(16).slice(2, 10).toUpperCase()}`;
    const expires = new Date(Date.now() + 10 * 60 * 1000).toISOString();
    disp.pairing_code = code;
    disp.pairing_expires_at = expires;
    saveState(state);
    return jsonResp({ display_id: disp.id, pairing_code: code, expires_at: expires });
  }

  const revokeMatch = path.match(/^\/api\/v1\/displays\/([^/]+)\/revoke$/);
  if (revokeMatch && method === "POST") {
    const disp = state.displays.find((d) => d.id === revokeMatch[1]);
    if (disp) {
      disp.device_token = null;
      disp.pairing_code = null;
      disp.status = "REVOKED";
      saveState(state);
    }
    return jsonResp(null, 204);
  }

  // Reports & Alerts
  if (path === "/api/v1/reports/summary" && method === "GET") {
    const entries = state.queueEntries;
    return jsonResp({
      service_date: todayStr(),
      total_appointments: entries.length,
      checked_in_count: entries.length,
      waiting_count: entries.filter((e) => e.status === "WAITING").length,
      called_count: entries.filter((e) => e.status === "CALLED").length,
      in_consultation_count: entries.filter((e) => e.status === "IN_CONSULTATION").length,
      completed_count: entries.filter((e) => e.status === "COMPLETED").length,
      no_show_count: entries.filter((e) => e.status === "NO_SHOW").length,
      avg_wait_seconds: null,
      median_wait_seconds: null,
      p90_wait_seconds: null,
      longest_current_wait_seconds: null,
      avg_consultation_seconds: null,
      no_show_rate: 0,
      recall_rate: 0,
      announcement_failure_rate: 0,
      offline_displays_count: state.displays.filter((d) => d.status !== "ONLINE").length,
      patients_served_per_doctor: state.doctors.map((d) => ({
        doctor_id: d.id,
        doctor_name: d.full_name,
        served_count: entries.filter((e) => e.doctor_id === d.id && e.status === "COMPLETED").length,
        waiting_count: entries.filter((e) => e.doctor_id === d.id && e.status === "WAITING").length,
      })),
      hourly_arrivals: [],
    });
  }

  if (path === "/api/v1/alerts" && method === "GET") {
    const alerts = state.displays
      .filter((d) => d.status !== "ONLINE" && !state.resolvedAlerts.includes(`display-offline:${d.id}`))
      .map((d) => ({
        alert_key: `display-offline:${d.id}`,
        severity: "CRITICAL",
        category: "DISPLAY_OFFLINE",
        message: `Display ${d.display_code} (${d.name}) is ${d.status}`,
        owner_role: "HOSPITAL_ADMIN",
        status: "OPEN",
        detected_at: new Date().toISOString(),
      }));
    return jsonResp(alerts);
  }

  const resolveMatch = path.match(/^\/api\/v1\/alerts\/(.+)\/resolve$/);
  if (resolveMatch && method === "POST") {
    const key = decodeURIComponent(resolveMatch[1] ?? "");
    if (!state.resolvedAlerts.includes(key)) state.resolvedAlerts.push(key);
    saveState(state);
    return jsonResp({ alert_key: key, status: "RESOLVED", resolved_at: new Date().toISOString() });
  }

  return errResp(404, "NOT_FOUND", `Demo route not found: ${method} ${path}`);
}
