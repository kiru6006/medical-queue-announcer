import { zodResolver } from "@hookform/resolvers/zod";
import {
  Alert,
  Box,
  Button,
  FormControlLabel,
  MenuItem,
  Paper,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AllCommunityModule, ModuleRegistry, type ColDef } from "ag-grid-community";
import { AgGridReact } from "ag-grid-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { StaffLayout } from "../layouts/StaffLayout";
import { apiClient, getCsrfCookie } from "../services/api";

ModuleRegistry.registerModules([AllCommunityModule]);

const patientSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  age: z.string().optional(),
  gender: z.string().optional(),
  mobile_number: z.string().optional(),
  preferred_language: z.string().default("en-IN"),
  name_announcement_opt_in: z.boolean().default(false),
});

type PatientFormValues = z.infer<typeof patientSchema>;

interface PatientRow {
  id: string;
  patient_code: string;
  full_name: string;
  age?: number | null;
  gender?: string | null;
  preferred_language: string;
  privacy_preference: string;
}

const PATIENT_COLS: ColDef<PatientRow>[] = [
  { field: "patient_code", headerName: "Patient ID", width: 150 },
  { field: "full_name", headerName: "Full Name", flex: 1, minWidth: 180 },
  { field: "age", headerName: "Age", width: 90 },
  { field: "gender", headerName: "Gender", width: 100 },
  { field: "preferred_language", headerName: "Language", width: 120 },
  { field: "privacy_preference", headerName: "Privacy", width: 140 },
];

export default function ReceptionPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedDoctorId, setSelectedDoctorId] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [feedback, setFeedback] = useState<{ severity: "success" | "error"; text: string } | null>(
    null,
  );

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PatientFormValues>({
    resolver: zodResolver(patientSchema),
    defaultValues: {
      full_name: "",
      age: "",
      gender: "",
      mobile_number: "",
      preferred_language: "en-IN",
      name_announcement_opt_in: false,
    },
  });

  const patientsQuery = useQuery({
    queryKey: ["patients", search],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/patients", {
        params: { query: search ? { q: search } : {} },
      });
      if (error || !data) throw new Error("Failed to load patients");
      return data as PatientRow[];
    },
  });

  const doctorsQuery = useQuery({
    queryKey: ["doctors"],
    queryFn: async () => {
      const { data, error } = await apiClient.GET("/api/v1/doctors");
      if (error || !data) throw new Error("Failed to load doctors");
      return data;
    },
  });

  const onRegister = async (values: PatientFormValues) => {
    setFeedback(null);
    const csrf = getCsrfCookie();
    const { data, error } = await apiClient.POST("/api/v1/patients", {
      headers: {
        ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        "Idempotency-Key": crypto.randomUUID(),
      },
      body: {
        full_name: values.full_name,
        age: values.age ? Number(values.age) : null,
        gender: values.gender || null,
        mobile_number: values.mobile_number || null,
        preferred_language: values.preferred_language,
        name_announcement_opt_in: values.name_announcement_opt_in,
        patient_id_display_consent: false,
        privacy_preference: "TOKEN_ONLY",
      },
    });
    if (error || !data) {
      setFeedback({ severity: "error", text: "Could not register patient. Check session/inputs." });
      return;
    }
    const dupNote =
      data.potential_duplicates && data.potential_duplicates.length > 0
        ? ` (Potential duplicate: ${data.potential_duplicates.join(", ")})`
        : "";
    setFeedback({
      severity: "success",
      text: `Registered ${data.full_name} [${data.patient_code}]${dupNote}`,
    });
    setSelectedPatientId(data.id);
    reset();
    await queryClient.invalidateQueries({ queryKey: ["patients"] });
  };

  const handleWalkInCheckIn = async () => {
    if (!selectedPatientId || !selectedDoctorId) {
      setFeedback({ severity: "error", text: "Select both patient and doctor for walk-in check-in." });
      return;
    }
    setFeedback(null);
    const csrf = getCsrfCookie();
    const { data, error } = await apiClient.POST("/api/v1/appointments", {
      headers: {
        ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        "Idempotency-Key": crypto.randomUUID(),
      },
      body: {
        patient_id: selectedPatientId,
        doctor_id: selectedDoctorId,
        appointment_type: "WALK_IN",
        check_in_immediately: true,
      },
    });
    if (error || !data) {
      setFeedback({ severity: "error", text: "Check-in failed." });
      return;
    }
    setFeedback({
      severity: "success",
      text: `Checked in! Consultation Token: ${data.token_number ?? "--"}`,
    });
    await queryClient.invalidateQueries({ queryKey: ["queue"] });
  };

  return (
    <StaffLayout title="Reception & Patient Registration">
      <Stack spacing={3}>
        {feedback && <Alert severity={feedback.severity}>{feedback.text}</Alert>}

        <Stack direction={{ xs: "column", md: "row" }} spacing={3}>
          <Paper sx={{ p: 3, flex: 1 }}>
            <Typography variant="h6" gutterBottom>
              Register New Patient
            </Typography>
            <Box component="form" onSubmit={handleSubmit(onRegister)} noValidate>
              <Stack spacing={2}>
                <TextField
                  label="Patient Full Name"
                  fullWidth
                  error={Boolean(errors.full_name)}
                  helperText={errors.full_name?.message}
                  {...register("full_name")}
                />
                <Stack direction="row" spacing={2}>
                  <TextField label="Age" type="number" fullWidth {...register("age")} />
                  <TextField label="Gender" fullWidth {...register("gender")} />
                </Stack>
                <Stack direction="row" spacing={2}>
                  <TextField label="Mobile (Optional)" fullWidth {...register("mobile_number")} />
                  <TextField
                    select
                    label="Announcement Language"
                    defaultValue="en-IN"
                    fullWidth
                    {...register("preferred_language")}
                  >
                    <MenuItem value="en-IN">English (en-IN)</MenuItem>
                    <MenuItem value="ta-IN">Tamil (ta-IN)</MenuItem>
                    <MenuItem value="kn-IN">Kannada (kn-IN)</MenuItem>
                    <MenuItem value="hi-IN">Hindi (hi-IN)</MenuItem>
                    <MenuItem value="te-IN">Telugu (te-IN)</MenuItem>
                    <MenuItem value="ml-IN">Malayalam (ml-IN)</MenuItem>
                  </TextField>
                </Stack>
                <FormControlLabel
                  control={<Switch {...register("name_announcement_opt_in")} />}
                  label="Opt in to public name announcement (default: token only)"
                />
                <Button type="submit" variant="contained" disabled={isSubmitting}>
                  {isSubmitting ? "Registering..." : "Register Patient"}
                </Button>
              </Stack>
            </Box>
          </Paper>

          <Paper sx={{ p: 3, flex: 1 }}>
            <Typography variant="h6" gutterBottom>
              Walk-In Check-In & Token Generation
            </Typography>
            <Stack spacing={2}>
              <TextField
                select
                label="Select Patient"
                value={selectedPatientId}
                onChange={(e) => setSelectedPatientId(e.target.value)}
                fullWidth
              >
                {(patientsQuery.data ?? []).map((p) => (
                  <MenuItem key={p.id} value={p.id}>
                    {p.patient_code} — {p.full_name}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                select
                label="Assign Doctor"
                value={selectedDoctorId}
                onChange={(e) => setSelectedDoctorId(e.target.value)}
                fullWidth
              >
                {(doctorsQuery.data ?? []).map((d) => (
                  <MenuItem key={d.id} value={d.id}>
                    {d.full_name} ({d.token_prefix})
                  </MenuItem>
                ))}
              </TextField>
              <Button variant="contained" color="success" size="large" onClick={handleWalkInCheckIn}>
                Check In & Generate Token
              </Button>
            </Stack>
          </Paper>
        </Stack>

        <Paper sx={{ p: 3 }}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 2 }}>
            <Typography variant="h6">Registered Patients</Typography>
            <TextField
              size="small"
              placeholder="Search by ID or name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </Stack>
          <Box sx={{ height: 340, width: "100%" }}>
            <AgGridReact<PatientRow>
              rowData={patientsQuery.data ?? []}
              columnDefs={PATIENT_COLS}
              pagination
              paginationPageSize={10}
            />
          </Box>
        </Paper>
      </Stack>
    </StaffLayout>
  );
}
