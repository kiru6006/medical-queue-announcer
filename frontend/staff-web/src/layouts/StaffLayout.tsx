import { AppBar, Box, Button, Container, Stack, Toolbar, Typography } from "@mui/material";
import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link as RouterLink, useLocation, useNavigate } from "react-router-dom";
import { apiClient, getCsrfCookie } from "../services/api";

interface StaffLayoutProps {
  title: string;
  children: ReactNode;
}

const NAV_ITEMS = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Reception", path: "/reception" },
  { label: "Doctor Console", path: "/doctor-console" },
  { label: "Nurse Console", path: "/nurse-console" },
  { label: "Displays", path: "/displays" },
  { label: "Reports & Alerts", path: "/reports" },
];

export function StaffLayout({ title, children }: StaffLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const handleLogout = async () => {
    const csrf = getCsrfCookie();
    await apiClient.POST("/api/v1/auth/logout", {
      headers: csrf ? { "X-CSRF-Token": csrf } : {},
    });
    queryClient.clear();
    navigate("/login", { replace: true });
  };

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#f8fafc" }}>
      <AppBar position="static" color="primary" elevation={1}>
        <Toolbar sx={{ justifyContent: "space-between", gap: 2, flexWrap: "wrap" }}>
          <Stack direction="row" spacing={2} alignItems="center">
            <Typography variant="h6" fontWeight={700}>
              Medicall Queue
            </Typography>
            {NAV_ITEMS.map((item) => (
              <Button
                key={item.path}
                component={RouterLink}
                to={item.path}
                color="inherit"
                variant={location.pathname === item.path ? "outlined" : "text"}
                size="small"
              >
                {item.label}
              </Button>
            ))}
          </Stack>
          <Button color="inherit" variant="outlined" size="small" onClick={handleLogout}>
            Sign Out
          </Button>
        </Toolbar>
      </AppBar>
      <Container maxWidth="xl" sx={{ py: 3 }}>
        <Typography variant="h5" fontWeight={700} sx={{ mb: 2 }}>
          {title}
        </Typography>
        {children}
      </Container>
    </Box>
  );
}
