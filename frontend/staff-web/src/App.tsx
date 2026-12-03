import { CircularProgress, CssBaseline, ThemeProvider, createTheme } from "@mui/material";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

const LoginPage = lazy(() => import("./pages/LoginPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const ReceptionPage = lazy(() => import("./pages/ReceptionPage"));
const DoctorConsolePage = lazy(() => import("./pages/DoctorConsolePage"));
const NurseConsolePage = lazy(() => import("./pages/NurseConsolePage"));
const DisplaysAdminPage = lazy(() => import("./pages/DisplaysAdminPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));

const theme = createTheme({
  palette: {
    primary: { main: "#1d4ed8" },
    success: { main: "#15803d" },
    warning: { main: "#b45309" },
    error: { main: "#b91c1c" },
    background: { default: "#f8fafc" },
  },
});

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <BrowserRouter basename={import.meta.env.BASE_URL}>
          <Suspense fallback={<CircularProgress sx={{ m: 4 }} />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/reception" element={<ReceptionPage />} />
              <Route path="/doctor-console" element={<DoctorConsolePage />} />
              <Route path="/nurse-console" element={<NurseConsolePage />} />
              <Route path="/displays" element={<DisplaysAdminPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="*" element={<Navigate to="/login" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
