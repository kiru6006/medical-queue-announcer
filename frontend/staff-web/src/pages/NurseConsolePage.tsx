import {
  Alert,
  Button,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { StaffLayout } from "../layouts/StaffLayout";
import { apiClient, getCsrfCookie } from "../services/api";

export default function NurseConsolePage() {
  const queryClient = useQueryClient();
  const [doctorId, setDoctorId] = useState("");
  const [selectedEntryId, setSelectedEntryId] = useState("");
  const [targetDoctorId, setTargetDoctorId] = useState("");
  const [priorityLevel, setPriorityLevel] = useState(5);
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState<{ severity: "success" | "error"; text: string } | null>(
    null,
  );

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
      return data;
    },
  });

  const csrfHeaders = () => {
    const csrf = getCsrfCookie();
    return csrf ? { "X-CSRF-Token": csrf } : {};
  };

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["queue"] });

  const handlePriority = async () => {
    if (!selectedEntryId || reason.trim().length < 3) {
      setFeedback({ severity: "error", text: "Select queue entry and provide a reason (min 3 chars)." });
      return;
    }
    const { error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/priority", {
      params: { path: { entry_id: selectedEntryId } },
      headers: csrfHeaders(),
      body: { priority_level: priorityLevel, reason: reason.trim() },
    });
    if (error) {
      setFeedback({ severity: "error", text: "Priority override failed (requires Nurse/Admin role)." });
      return;
    }
    setFeedback({ severity: "success", text: `Priority updated to ${priorityLevel}.` });
    setReason("");
    await refresh();
  };

  const handleTransfer = async () => {
    if (!selectedEntryId || !targetDoctorId || reason.trim().length < 3) {
      setFeedback({ severity: "error", text: "Select entry, target doctor, and reason." });
      return;
    }
    const { error } = await apiClient.POST("/api/v1/queue-entries/{entry_id}/transfer", {
      params: { path: { entry_id: selectedEntryId } },
      headers: csrfHeaders(),
      body: { target_doctor_id: targetDoctorId, reason: reason.trim() },
    });
    if (error) {
      setFeedback({ severity: "error", text: "Transfer failed." });
      return;
    }
    setFeedback({ severity: "success", text: "Patient transferred (original check-in time preserved)." });
    setReason("");
    await refresh();
  };

  const handleHoldOrRequeue = async (mode: "hold" | "requeue") => {
    if (!selectedEntryId) return;
    const path =
      mode === "hold"
        ? "/api/v1/queue-entries/{entry_id}/hold"
        : "/api/v1/queue-entries/{entry_id}/requeue";
    const { error } = await apiClient.POST(path, {
      params: { path: { entry_id: selectedEntryId } },
      headers: csrfHeaders(),
      body: { reason: reason.trim() || undefined },
    });
    if (error) {
      setFeedback({ severity: "error", text: `Could not ${mode} entry in current status.` });
      return;
    }
    setFeedback({ severity: "success", text: `Queue entry ${mode} succeeded.` });
    await refresh();
  };

  return (
    <StaffLayout title="Nurse Console — Readiness, Priority & Transfers">
      <Stack spacing={3}>
        {feedback && <Alert severity={feedback.severity}>{feedback.text}</Alert>}
        <Paper sx={{ p: 3 }}>
          <Stack spacing={2} maxWidth={640}>
            <TextField
              select
              label="Source Doctor Queue"
              value={activeDoctorId}
              onChange={(e) => setDoctorId(e.target.value)}
            >
              {(doctorsQuery.data ?? []).map((d) => (
                <MenuItem key={d.id} value={d.id}>
                  {d.full_name} ({d.availability_status})
                </MenuItem>
              ))}
            </TextField>

            <TextField
              select
              label="Queue Entry"
              value={selectedEntryId}
              onChange={(e) => setSelectedEntryId(e.target.value)}
            >
              {(queueQuery.data ?? []).map((e) => (
                <MenuItem key={e.id} value={e.id}>
                  {e.token_number} — {e.patient_name} [{e.status}] (P{e.priority_level})
                </MenuItem>
              ))}
            </TextField>

            <TextField
              label="Mandatory Reason Code / Clinical Note (Non-Diagnostic)"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              fullWidth
            />

            <Stack direction="row" spacing={2} alignItems="center">
              <TextField
                label="Priority (0-10)"
                type="number"
                value={priorityLevel}
                onChange={(e) => setPriorityLevel(Number(e.target.value))}
                sx={{ width: 140 }}
              />
              <Button variant="contained" onClick={handlePriority}>
                Apply Priority Override
              </Button>
              <Button variant="outlined" color="warning" onClick={() => handleHoldOrRequeue("hold")}>
                Place On Hold
              </Button>
              <Button variant="outlined" color="success" onClick={() => handleHoldOrRequeue("requeue")}>
                Requeue
              </Button>
            </Stack>

            <Typography variant="subtitle1" fontWeight={700} sx={{ pt: 1 }}>
              Transfer to Another Doctor
            </Typography>
            <Stack direction="row" spacing={2}>
              <TextField
                select
                label="Target Doctor"
                value={targetDoctorId}
                onChange={(e) => setTargetDoctorId(e.target.value)}
                sx={{ flex: 1 }}
              >
                {(doctorsQuery.data ?? []).map((d) => (
                  <MenuItem key={d.id} value={d.id}>
                    {d.full_name} ({d.availability_status})
                  </MenuItem>
                ))}
              </TextField>
              <Button variant="contained" color="secondary" onClick={handleTransfer}>
                Transfer Patient
              </Button>
            </Stack>
          </Stack>
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
