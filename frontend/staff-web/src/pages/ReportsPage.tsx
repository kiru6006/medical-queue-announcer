import {
  Alert,
  Box,
  Button,
  Chip,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { StaffLayout } from "../layouts/StaffLayout";
import { apiClient, getCsrfCookie } from "../services/api";

export default function ReportsPage() {
  const queryClient = useQueryClient();
  const [banner, setBanner] = useState<string | null>(null);

  const reportQuery = useQuery({
    queryKey: ["reports", "summary"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/reports/summary");
      if (error || !data) throw new Error("Failed to load report");
      return data;
    },
  });

  const alertsQuery = useQuery({
    queryKey: ["alerts"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/alerts");
      if (error || !data) throw new Error("Failed to load alerts");
      return data;
    },
  });

  const handleResolveAlert = async (alertKey: string) => {
    const csrf = getCsrfCookie();
    const { error } = await apiClient.POST("/api/v1/alerts/{alert_key}/resolve", {
      params: { path: { alert_key: alertKey } },
      headers: csrf ? { "X-CSRF-Token": csrf } : {},
      body: { resolution_note: "Investigated and resolved via Reports console" },
    });
    if (!error) {
      setBanner(`Resolved alert: ${alertKey}`);
      await queryClient.invalidateQueries({ queryKey: ["alerts"] });
    }
  };

  const rep = reportQuery.data;

  return (
    <StaffLayout title="Operational Reports & Live Alerts">
      <Stack spacing={3}>
        {banner && <Alert severity="success">{banner}</Alert>}

        {rep && (
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Daily Queue Metrics ({rep.service_date})
            </Typography>
            <Stack direction="row" spacing={3} flexWrap="wrap" useFlexGap>
              <Box>
                <Typography variant="caption" color="text.secondary">Total Appointments</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.total_appointments}</Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">Waiting</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.waiting_count}</Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">Completed</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.completed_count}</Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">Avg Wait (s)</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.avg_wait_seconds ?? "--"}</Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">P90 Wait (s)</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.p90_wait_seconds ?? "--"}</Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">Offline Displays</Typography>
                <Typography variant="h4" fontWeight={700}>{rep.offline_displays_count}</Typography>
              </Box>
            </Stack>
          </Paper>
        )}

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Active Operational Alerts ({alertsQuery.data?.length ?? 0})
          </Typography>
          <Stack spacing={1.5}>
            {(alertsQuery.data ?? []).map((a) => (
              <Stack
                key={a.alert_key}
                direction="row"
                justifyContent="space-between"
                alignItems="center"
                sx={{ p: 1.5, border: "1px solid #e2e8f0", borderRadius: 1 }}
              >
                <Stack direction="row" spacing={1.5} alignItems="center">
                  <Chip
                    label={a.severity}
                    color={a.severity === "CRITICAL" ? "error" : "warning"}
                    size="small"
                  />
                  <Typography>{a.message}</Typography>
                  <Chip label={`Owner: ${a.owner_role}`} size="small" variant="outlined" />
                </Stack>
                <Button size="small" variant="outlined" onClick={() => handleResolveAlert(a.alert_key)}>
                  Resolve
                </Button>
              </Stack>
            ))}
            {alertsQuery.data?.length === 0 && (
              <Typography color="text.secondary">No active operational alerts.</Typography>
            )}
          </Stack>
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
