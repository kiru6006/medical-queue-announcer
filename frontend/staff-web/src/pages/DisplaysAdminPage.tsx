import {
  Alert,
  Box,
  Button,
  Chip,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { StaffLayout } from "../layouts/StaffLayout";
import { TV_DISPLAY_URL, apiClient, getCsrfCookie } from "../services/api";

export default function DisplaysAdminPage() {
  const queryClient = useQueryClient();
  const [displayCode, setDisplayCode] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [activeCode, setActiveCode] = useState<{
    displayName: string;
    code: string;
    expiresAt: string;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const displaysQuery = useQuery({
    queryKey: ["displays"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/displays");
      if (error || !data) throw new Error("Failed to load displays (requires Hospital Admin role)");
      return data;
    },
  });

  const csrfHeaders = () => {
    const csrf = getCsrfCookie();
    return csrf ? { "X-CSRF-Token": csrf } : {};
  };

  const handleIssueCode = async (displayId: string, name: string) => {
    setErrorMsg(null);
    const { data, error } = await apiClient.POST("/api/v1/displays/{display_id}/pairing-code", {
      params: { path: { display_id: displayId } },
      headers: csrfHeaders(),
    });
    if (error || !data) {
      setErrorMsg("Could not generate pairing code. Sign in as hospitaladmin.");
      return;
    }
    setActiveCode({
      displayName: name,
      code: data.pairing_code,
      expiresAt: data.expires_at,
    });
  };

  const handleRevoke = async (displayId: string) => {
    setErrorMsg(null);
    const { error } = await apiClient.POST("/api/v1/displays/{display_id}/revoke", {
      params: { path: { display_id: displayId } },
      headers: csrfHeaders(),
    });
    if (error) {
      setErrorMsg("Could not revoke display.");
      return;
    }
    await queryClient.invalidateQueries({ queryKey: ["displays"] });
  };

  const handleCreate = async () => {
    if (!displayCode.trim() || !displayName.trim()) {
      setErrorMsg("Enter display code and name.");
      return;
    }
    setErrorMsg(null);
    const { error } = await apiClient.POST("/api/v1/displays", {
      headers: csrfHeaders(),
      body: {
        display_code: displayCode.trim(),
        name: displayName.trim(),
        room_ids: [],
        layout_mode: "LAYOUT_A",
        privacy_mode: "TOKEN_ONLY",
        is_primary_audio: false,
      },
    });
    if (error) {
      setErrorMsg("Could not register display (code may already exist).");
      return;
    }
    setDisplayCode("");
    setDisplayName("");
    await queryClient.invalidateQueries({ queryKey: ["displays"] });
  };

  return (
    <StaffLayout title="Display Device Management & Pairing">
      <Stack spacing={3}>
        {errorMsg && <Alert severity="error">{errorMsg}</Alert>}

        {activeCode && (
          <Alert severity="success">
            <Typography fontWeight={700}>
              Pairing Code for {activeCode.displayName}:{" "}
              <Box
                component="code"
                sx={{
                  px: 1,
                  py: 0.25,
                  bgcolor: "#0f172a",
                  color: "#38bdf8",
                  borderRadius: 1,
                  fontSize: "1.1rem",
                }}
              >
                {activeCode.code}
              </Box>
            </Typography>
            <Typography variant="body2" sx={{ mt: 0.5 }}>
              Paste into TV Display before {activeCode.expiresAt}.{" "}
              <Button
                component="a"
                href={TV_DISPLAY_URL}
                target="_blank"
                rel="noopener noreferrer"
                size="small"
                variant="outlined"
                sx={{ ml: 1 }}
              >
                Open TV Display
              </Button>
            </Typography>
          </Alert>
        )}

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Registered Displays
          </Typography>
          {displaysQuery.isError && (
            <Alert severity="warning">
              Sign in as <strong>hospitaladmin</strong> or <strong>superadmin</strong> to manage displays.
            </Alert>
          )}
          <Stack spacing={1.5}>
            {(displaysQuery.data ?? []).map((d) => (
              <Stack
                key={d.id}
                direction={{ xs: "column", sm: "row" }}
                justifyContent="space-between"
                alignItems={{ xs: "flex-start", sm: "center" }}
                spacing={1.5}
                sx={{ p: 2, border: "1px solid #e2e8f0", borderRadius: 1 }}
              >
                <Box>
                  <Typography fontWeight={700}>
                    {d.display_code} — {d.name}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Layout: {d.layout_mode} · Privacy: {d.privacy_mode} · Primary Audio:{" "}
                    {d.is_primary_audio ? "Yes" : "No"}
                  </Typography>
                </Box>
                <Stack direction="row" spacing={1} alignItems="center">
                  <Chip
                    label={d.status}
                    color={d.status === "ONLINE" ? "success" : "default"}
                    size="small"
                  />
                  <Button
                    variant="contained"
                    size="small"
                    onClick={() => handleIssueCode(d.id, d.name)}
                  >
                    Generate Pairing Code
                  </Button>
                  <Button
                    variant="outlined"
                    color="error"
                    size="small"
                    onClick={() => handleRevoke(d.id)}
                  >
                    Revoke
                  </Button>
                </Stack>
              </Stack>
            ))}
          </Stack>
        </Paper>

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Register New Display
          </Typography>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
            <TextField
              label="Display Code (e.g. TV-04)"
              size="small"
              value={displayCode}
              onChange={(e) => setDisplayCode(e.target.value)}
            />
            <TextField
              label="Display Name"
              size="small"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              sx={{ minWidth: 240 }}
            />
            <Button variant="contained" onClick={handleCreate}>
              Add Display
            </Button>
          </Stack>
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
