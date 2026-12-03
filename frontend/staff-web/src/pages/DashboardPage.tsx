import { Alert, Box, Button, Chip, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { StaffLayout } from "../layouts/StaffLayout";
import { apiClient } from "../services/api";

export default function DashboardPage() {
  const navigate = useNavigate();

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/auth/me");
      if (error || !data) throw new Error("Unauthenticated");
      return data;
    },
    retry: false,
  });

  const hospitalsQuery = useQuery({
    queryKey: ["hospitals"],
    enabled: Boolean(meQuery.data),
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/hospitals");
      if (error || !data) throw new Error("Failed to load hospitals");
      return data;
    },
  });

  if (meQuery.isLoading) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 12 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (meQuery.isError || !meQuery.data) {
    return (
      <StaffLayout title="Operational Dashboard">
        <Alert severity="warning" sx={{ mb: 2 }}>
          Session required. Sign in to connect to the live backend API.
        </Alert>
        <Button variant="contained" onClick={() => navigate("/login")}>
          Go to Login
        </Button>
      </StaffLayout>
    );
  }

  const user = meQuery.data;

  return (
    <StaffLayout title="Operational Dashboard">
      <Stack spacing={3}>
        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Authenticated Session & Role Scope
          </Typography>
          <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ mb: 1 }}>
            {user.roles.map((role) => (
              <Chip key={role} label={role} color="primary" size="small" />
            ))}
          </Stack>
          <Typography variant="body2" color="text.secondary">
            Username: {user.username} · Hospital ID: {user.hospital_id}
          </Typography>
        </Paper>

        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Accessible Clinics (Clinic-Scoped)
          </Typography>
          {hospitalsQuery.isLoading && <CircularProgress size={24} />}
          {hospitalsQuery.data?.map((h) => (
            <Box key={h.id} sx={{ py: 1 }}>
              <Typography fontWeight={600}>
                {h.name} ({h.code})
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Timezone: {h.timezone} · Default Privacy: {h.default_privacy_mode}
              </Typography>
            </Box>
          ))}
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
