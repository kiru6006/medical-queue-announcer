import {
  Alert,
  Box,
  Button,
  Chip,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AllCommunityModule, ModuleRegistry, type ColDef } from "ag-grid-community";
import { AgGridReact } from "ag-grid-react";
import { useState } from "react";
import { StaffLayout } from "../layouts/StaffLayout";
import { apiClient, getCsrfCookie } from "../services/api";

ModuleRegistry.registerModules([AllCommunityModule]);

interface QueueRow {
  id: string;
  token_number: string;
  patient_code: string;
  patient_name: string;
  status: string;
  recall_count: number;
  version: number;
}

const QUEUE_COLS: ColDef<QueueRow>[] = [
  { field: "token_number", headerName: "Token", width: 120 },
  { field: "patient_code", headerName: "Patient ID", width: 140 },
  { field: "patient_name", headerName: "Patient Name", flex: 1, minWidth: 180 },
  { field: "status", headerName: "Status", width: 160 },
  { field: "recall_count", headerName: "Recalls", width: 100 },
];

export default function DoctorConsolePage() {
  const queryClient = useQueryClient();
  const [doctorId, setDoctorId] = useState("");
  const [statusBanner, setStatusBanner] = useState<{
    severity: "success" | "error" | "info";
    text: string;
  } | null>(null);

  const doctorsQuery = useQuery({
    queryKey: ["doctors"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/doctors");
      if (error || !data) throw new Error("Failed to load doctors");
      return data;
    },
  });

  const activeDoctorId = doctorId || doctorsQuery.data?.[0]?.id || "";

  const queueQuery = useQuery({
    queryKey: ["queue", activeDoctorId],
    enabled: Boolean(activeDoctorId),
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/queues/{doctor_id}", {
        params: { path: { doctor_id: activeDoctorId } },
      });
      if (error || !data) throw new Error("Failed to load queue");
      return data as QueueRow[];
    },
  });

  const entries = queueQuery.data ?? [];
  const activeEntry =
    entries.find((e) => e.status === "IN_CONSULTATION" || e.status === "CALLED") ?? null;

  const csrfHeaders = () => {
    const csrf = getCsrfCookie();
    return {
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
      "Idempotency-Key": crypto.randomUUID(),
    };
  };

  const refreshQueue = () => queryClient.invalidateQueries({ queryKey: ["queue", activeDoctorId] });

  const handleCallNext = async () => {
    if (!activeDoctorId) return;
    setStatusBanner(null);
    const { data, error } = await apiClient.POST("/api/v1/queues/{doctor_id}/call-next", {
      params: { path: { doctor_id: activeDoctorId } },
      headers: csrfHeaders(),
      body: {},
    });
    if (error || !data) {
      setStatusBanner({ severity: "error", text: "Unable to call next patient (queue empty or room occupied)." });
      return;
    }
    setStatusBanner({ severity: "success", text: `Called Token ${data.token_number}` });
    await refreshQueue();
  };

  const handleRecall = async () => {
    if (!activeEntry) return;
    const { data, error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/recall", {
      params: { path: { entry_id: activeEntry.id } },
      headers: csrfHeaders(),
    });
    if (error || !data) {
      setStatusBanner({ severity: "error", text: "Recall failed." });
      return;
    }
    setStatusBanner({ severity: "info", text: `Recalled: ${data.rendered_text}` });
    await refreshQueue();
  };

  const handleStart = async () => {
    if (!activeEntry) return;
    const { error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/start", {
      params: { path: { entry_id: activeEntry.id } },
      headers: csrfHeaders(),
    });
    if (error) {
      setStatusBanner({ severity: "error", text: "Could not start consultation." });
      return;
    }
    setStatusBanner({ severity: "success", text: `Consultation started for ${activeEntry.token_number}` });
    await refreshQueue();
  };

  const handleComplete = async (callNext: boolean) => {
    if (!activeEntry) return;
    const { data, error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/complete", {
      params: { path: { entry_id: activeEntry.id } },
      headers: csrfHeaders(),
      body: { call_next: callNext },
    });
    if (error || !data) {
      setStatusBanner({ severity: "error", text: "Could not complete consultation." });
      return;
    }
    const nextMsg = data.next_called_entry
      ? ` · Next called: ${data.next_called_entry.token_number}`
      : "";
    setStatusBanner({
      severity: "success",
      text: `Completed ${data.completed_entry.token_number}${nextMsg}`,
    });
    await refreshQueue();
  };

  const handleUndo = async () => {
    if (!activeEntry) return;
    const { error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/undo", {
      params: { path: { entry_id: activeEntry.id } },
      headers: csrfHeaders(),
      body: { reason: "Doctor console undo" },
    });
    if (error) {
      setStatusBanner({ severity: "error", text: "Undo failed (allowed only while CALLED)." });
      return;
    }
    setStatusBanner({ severity: "info", text: `Returned ${activeEntry.token_number} to WAITING.` });
    await refreshQueue();
  };

  const handleLocalSpeakerFallback = () => {
    if (!activeEntry || !("speechSynthesis" in window)) {
      setStatusBanner({
        severity: "error",
        text: "Browser speech synthesis unavailable on this workstation.",
      });
      return;
    }
    const text = `Attention please. Token ${activeEntry.token_number}, please proceed to the consultation room. Thank you.`;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "en-IN";
    window.speechSynthesis.speak(utterance);
    setStatusBanner({ severity: "info", text: `Manual speaker fallback played: ${text}` });
  };

  return (
    <StaffLayout title="Doctor Consultation Console">
      <Stack spacing={3}>
        {statusBanner && <Alert severity={statusBanner.severity}>{statusBanner.text}</Alert>}

        <Paper sx={{ p: 3 }}>
          <TextField
            select
            label="Doctor Queue"
            value={activeDoctorId}
            onChange={(e) => setDoctorId(e.target.value)}
            sx={{ minWidth: 300 }}
          >
            {(doctorsQuery.data ?? []).map((d) => (
              <MenuItem key={d.id} value={d.id}>
                {d.full_name} ({d.token_prefix})
              </MenuItem>
            ))}
          </TextField>
        </Paper>

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Current Patient
          </Typography>
          {activeEntry ? (
            <Stack spacing={2}>
              <Stack direction="row" spacing={2} alignItems="center">
                <Typography variant="h3" fontWeight={800} color="primary">
                  {activeEntry.token_number}
                </Typography>
                <Box>
                  <Typography variant="h6">{activeEntry.patient_name}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    Patient ID: {activeEntry.patient_code} · Recalls: {activeEntry.recall_count}
                  </Typography>
                </Box>
                <Chip label={activeEntry.status} color="warning" />
              </Stack>
              <Stack direction="row" spacing={1.5} flexWrap="wrap" useFlexGap>
                {activeEntry.status === "CALLED" && (
                  <>
                    <Button variant="contained" color="success" size="large" onClick={handleStart}>
                      Start Consultation
                    </Button>
                    <Button variant="outlined" size="large" onClick={handleRecall}>
                      Repeat Announcement
                    </Button>
                    <Button variant="outlined" color="secondary" size="large" onClick={handleLocalSpeakerFallback}>
                      Speak Locally (Fallback)
                    </Button>
                    <Button variant="outlined" color="warning" size="large" onClick={handleUndo}>
                      Undo Call
                    </Button>
                  </>
                )}
                {activeEntry.status === "IN_CONSULTATION" && (
                  <>
                    <Button
                      variant="contained"
                      color="primary"
                      size="large"
                      onClick={() => handleComplete(false)}
                    >
                      Complete Consultation
                    </Button>
                    <Button
                      variant="contained"
                      color="success"
                      size="large"
                      onClick={() => handleComplete(true)}
                    >
                      Complete & Call Next
                    </Button>
                  </>
                )}
              </Stack>
            </Stack>
          ) : (
            <Stack spacing={2} alignItems="flex-start">
              <Typography color="text.secondary">No patient currently called.</Typography>
              <Button variant="contained" size="large" onClick={handleCallNext}>
                Call Next Patient
              </Button>
            </Stack>
          )}
        </Paper>

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Today&apos;s Queue ({entries.length})
          </Typography>
          <Box sx={{ height: 320, width: "100%" }}>
            <AgGridReact<QueueRow>
              rowData={entries}
              columnDefs={QUEUE_COLS}
              pagination
              paginationPageSize={10}
            />
          </Box>
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
