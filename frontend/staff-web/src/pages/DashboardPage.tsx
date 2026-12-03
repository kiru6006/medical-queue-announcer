import {
  Alert,
  AppBar,
  Box,
  Button,
  Chip,
  CircularProgress,
  Container,
  Paper,
  Stack,
  Toolbar,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { apiClient, getCsrfCookie } from "../services/api";

export default function DashboardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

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

  const handleLogout = async () => {
    const csrf = getCsrfCookie();
    await apiClient.POST("/api/v1/auth/logout", {
      headers: csrf ? { "X-CSRF-Token": csrf } : {},
    });
    queryClient.clear();
    navigate("/login", { replace: true });
  };

  if (meQuery.isLoading) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 12 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (meQuery.isError || !meQuery.data) {
    return (
      <Container maxWidth="sm" sx={{ mt: 8 }}>
        <Alert severity="warning" sx={{ mb: 2 }}>
          Session required. Please sign in.
        </Alert>
        <Button variant="contained" onClick={() => navigate("/login")}>
          Go to Login
        </Button>
      </Container>
    );
  }

  const user = meQuery.data;

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#f8fafc" }}>
      <AppBar position="static" color="primary" elevation={1}>
        <Toolbar sx={{ justifyContent: "space-between" }}>
          <Typography variant="h6" fontWeight={700}>
            Medicall Queue — Staff Console
          </Typography>
          <Stack direction="row" spacing={2} alignItems="center">
            <Typography variant="body2">{user.full_name}</Typography>
            <Button color="inherit" variant="outlined" size="small" onClick={handleLogout}>
              Sign Out
            </Button>
          </Stack>
        </Toolbar>
      </AppBar>

      <Container maxWidth="lg" sx={{ py: 4 }}>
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
      </Container>
    </Box>
  );
}
