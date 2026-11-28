import React, { useState, useEffect, useMemo } from 'react';
import {
  Box, Card, CardContent, Typography, Button, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, Chip, Alert,
  Dialog, DialogTitle, DialogContent, DialogActions, TextField, Grid, MenuItem,
  CircularProgress, TablePagination, TableSortLabel, InputAdornment, IconButton
} from '@mui/material';
import EventIcon from '@mui/icons-material/Event';
import AddIcon from '@mui/icons-material/Add';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CancelIcon from '@mui/icons-material/Cancel';
import SearchIcon from '@mui/icons-material/Search';
import ClearIcon from '@mui/icons-material/Clear';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';

export const AppointmentsPage = () => {
  const { user, role } = useAuth();

  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Filtering & Sorting State
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [dateFilter, setDateFilter] = useState('ALL');
  const [orderBy, setOrderBy] = useState('appointment_date');
  const [order, setOrder] = useState('desc');
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);

  // Dropdown options for Schedule Dialog
  const [patientsList, setPatientsList] = useState([]);
  const [doctorsList, setDoctorsList] = useState([]);
  const [nursesList, setNursesList] = useState([]);
  const [dropdownLoading, setDropdownLoading] = useState(false);
  const [dropdownErrors, setDropdownErrors] = useState([]);
  const [modalError, setModalError] = useState('');

  // Schedule Modal State
  const [openBookModal, setOpenBookModal] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [newApt, setNewApt] = useState({
    patient_public_id: '',
    doctor_public_id: '',
    nurse_public_id: '',
    appointment_date: '',
    reason: ''
  });

  const fetchAppointments = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/appointments');
      if (response.data?.status === 'success') {
        setAppointments(response.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to fetch appointments from server.');
    } finally {
      setLoading(false);
    }
  };

  const fetchDropdownOptions = async () => {
    setDropdownLoading(true);
    setDropdownErrors([]);

    const errors = [];

    const patPromise = api.get('/patients?per_page=500').then((res) => {
      if (res.data?.status === 'success') {
        setPatientsList(res.data.data || []);
      } else {
        setPatientsList([]);
      }
    }).catch((err) => {
      const msg = err.response?.data?.message || 'Unable to load patient directory.';
      errors.push(`Patients: ${msg}`);
      setPatientsList([]);
    });

    const docPromise = api.get('/users/doctors').then((res) => {
      if (res.data?.status === 'success') {
        setDoctorsList(res.data.data || []);
      } else {
        setDoctorsList([]);
      }
    }).catch((err) => {
      const msg = err.response?.data?.message || 'Unable to load active doctors.';
      errors.push(`Doctors: ${msg}`);
      setDoctorsList([]);
    });

    const nurPromise = api.get('/users/nurses').then((res) => {
      if (res.data?.status === 'success') {
        setNursesList(res.data.data || []);
      } else {
        setNursesList([]);
      }
    }).catch((err) => {
      const msg = err.response?.data?.message || 'Unable to load nursing staff.';
      errors.push(`Nurses: ${msg}`);
      setNursesList([]);
    });

    await Promise.allSettled([patPromise, docPromise, nurPromise]);

    if (errors.length > 0) {
      setDropdownErrors(errors);
    }
    setDropdownLoading(false);
  };

  useEffect(() => {
    fetchAppointments();
  }, [role]);

  const handleOpenScheduleModal = () => {
    setModalError('');
    setDropdownErrors([]);
    setOpenBookModal(true);
    if (role === 'DOCTOR' && user?.public_id) {
      setNewApt((prev) => ({ ...prev, doctor_public_id: user.public_id }));
    }
    fetchDropdownOptions();
  };

  const handleScheduleSubmit = async () => {
    setModalError('');
    if (!newApt.patient_public_id || !newApt.doctor_public_id || !newApt.appointment_date) {
      setModalError('Please select Patient, Doctor, and Appointment Date & Time.');
      return;
    }

    setSubmitting(true);
    setError('');
    setSuccessMsg('');
    try {
      const payload = {
        patient_public_id: newApt.patient_public_id,
        doctor_public_id: newApt.doctor_public_id,
        appointment_date: newApt.appointment_date,
      };
      if (newApt.nurse_public_id && newApt.nurse_public_id.trim()) {
        payload.nurse_public_id = newApt.nurse_public_id.trim();
      }
      if (newApt.reason && newApt.reason.trim()) {
        payload.reason = newApt.reason.trim();
      }

      const response = await api.post('/appointments', payload);
      if (response.data?.status === 'success') {
        setSuccessMsg('Appointment scheduled successfully.');
        setOpenBookModal(false);
        setNewApt({
          patient_public_id: '',
          doctor_public_id: role === 'DOCTOR' && user?.public_id ? user.public_id : '',
          nurse_public_id: '',
          appointment_date: '',
          reason: ''
        });
        await fetchAppointments();
      }
    } catch (err) {
      const serverMsg = err.response?.data?.message;
      const errorDetails = err.response?.data?.errors;
      const firstFieldErr = errorDetails && typeof errorDetails === 'object'
        ? Object.values(errorDetails).flat()[0]
        : null;
      setModalError(firstFieldErr || serverMsg || 'Failed to schedule appointment.');
    } finally {
      setSubmitting(false);
    }
  };

  const updateStatus = async (public_id, newStatus) => {
    setError('');
    setSuccessMsg('');
    try {
      const response = await api.patch(`/appointments/${public_id}/status`, { status: newStatus });
      if (response.data?.status === 'success') {
        setSuccessMsg(`Appointment status updated to ${newStatus}.`);
        fetchAppointments();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to update appointment status.');
    }
  };

  const handleSort = (property) => {
    const isAsc = orderBy === property && order === 'asc';
    setOrder(isAsc ? 'desc' : 'asc');
    setOrderBy(property);
  };

  const handleResetFilters = () => {
    setSearchTerm('');
    setStatusFilter('ALL');
    setDateFilter('ALL');
    setOrderBy('appointment_date');
    setOrder('desc');
    setPage(0);
  };

  // Filtered and Sorted Appointments
  const filteredAppointments = useMemo(() => {
    const now = new Date();
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const todayEnd = todayStart + 86400000;

    return appointments.filter((apt) => {
      // Status filter
      if (statusFilter !== 'ALL' && apt.status !== statusFilter) {
        return false;
      }

      // Date filter
      if (dateFilter !== 'ALL') {
        const aptTime = new Date(apt.appointment_date).getTime();
        if (dateFilter === 'TODAY') {
          if (aptTime < todayStart || aptTime >= todayEnd) return false;
        } else if (dateFilter === 'UPCOMING') {
          if (aptTime < now.getTime()) return false;
        } else if (dateFilter === 'PAST') {
          if (aptTime >= now.getTime()) return false;
        }
      }

      // Search term filter
      if (searchTerm.trim()) {
        const term = searchTerm.toLowerCase();
        const patName = (apt.patient_name || '').toLowerCase();
        const docName = (apt.doctor_name || '').toLowerCase();
        const nurseName = (apt.nurse_name || '').toLowerCase();
        const reason = (apt.reason || '').toLowerCase();
        const pubId = (apt.public_id || '').toLowerCase();
        if (!patName.includes(term) && !docName.includes(term) && !nurseName.includes(term) && !reason.includes(term) && !pubId.includes(term)) {
          return false;
        }
      }

      return true;
    }).sort((a, b) => {
      let valA = a[orderBy] || '';
      let valB = b[orderBy] || '';

      if (orderBy === 'appointment_date') {
        valA = new Date(valA).getTime() || 0;
        valB = new Date(valB).getTime() || 0;
      } else if (typeof valA === 'string') {
        valA = valA.toLowerCase();
        valB = valB.toLowerCase();
      }

      if (valA < valB) return order === 'asc' ? -1 : 1;
      if (valA > valB) return order === 'asc' ? 1 : -1;
      return 0;
    });
  }, [appointments, statusFilter, dateFilter, searchTerm, orderBy, order]);

  const paginatedAppointments = useMemo(() => {
    const start = page * rowsPerPage;
    return filteredAppointments.slice(start, start + rowsPerPage);
  }, [filteredAppointments, page, rowsPerPage]);

  const canSchedule = ['ADMIN', 'DOCTOR', 'RECEPTIONIST'].includes(role);
  const canUpdateStatus = ['ADMIN', 'DOCTOR', 'RECEPTIONIST'].includes(role);
  const canComplete = ['ADMIN', 'DOCTOR'].includes(role);
  const canCancel = ['ADMIN', 'DOCTOR', 'RECEPTIONIST'].includes(role);

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Box display="flex" alignItems="center" gap={1.5}>
          <EventIcon color="primary" sx={{ fontSize: 36 }} />
          <Box>
            <Typography variant="h4" fontWeight="700">
              {role === 'DOCTOR' ? 'My Appointments' : 'Patient Appointment Scheduling'}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {role === 'DOCTOR'
                ? 'Manage your scheduled consultations and appointment statuses'
                : 'Manage hospital consultations, schedules, and appointment statuses'}
            </Typography>
          </Box>
        </Box>
        {canSchedule && (
          <Button
            variant="contained"
            color="primary"
            startIcon={<AddIcon />}
            onClick={handleOpenScheduleModal}
          >
            Schedule Appointment
          </Button>
        )}
      </Box>

      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>{error}</Alert>}
      {successMsg && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccessMsg('')}>{successMsg}</Alert>}

      {/* Filter and Search Bar */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ pb: '16px !important' }}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                size="small"
                label="Search appointments..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setPage(0);
                }}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon fontSize="small" />
                    </InputAdornment>
                  ),
                  endAdornment: searchTerm ? (
                    <InputAdornment position="end">
                      <IconButton size="small" onClick={() => setSearchTerm('')}>
                        <ClearIcon fontSize="small" />
                      </IconButton>
                    </InputAdornment>
                  ) : null,
                }}
              />
            </Grid>

            <Grid item xs={6} sm={2.5}>
              <TextField
                select
                fullWidth
                size="small"
                label="Status Filter"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(0);
                }}
              >
                <MenuItem value="ALL">All Statuses</MenuItem>
                <MenuItem value="SCHEDULED">Scheduled</MenuItem>
                <MenuItem value="COMPLETED">Completed</MenuItem>
                <MenuItem value="CANCELLED">Cancelled</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={6} sm={2.5}>
              <TextField
                select
                fullWidth
                size="small"
                label="Date Filter"
                value={dateFilter}
                onChange={(e) => {
                  setDateFilter(e.target.value);
                  setPage(0);
                }}
              >
                <MenuItem value="ALL">All Dates</MenuItem>
                <MenuItem value="TODAY">Today Only</MenuItem>
                <MenuItem value="UPCOMING">Upcoming</MenuItem>
                <MenuItem value="PAST">Past Consultations</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={12} sm={3} display="flex" gap={1} justifyContent="flex-end">
              {(searchTerm || statusFilter !== 'ALL' || dateFilter !== 'ALL') && (
                <Button
                  variant="outlined"
                  color="inherit"
                  size="small"
                  startIcon={<FilterAltOffIcon />}
                  onClick={handleResetFilters}
                >
                  Reset Filters
                </Button>
              )}
              <Chip
                label={`${filteredAppointments.length} of ${appointments.length} appointments`}
                size="medium"
                color="primary"
                variant="outlined"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {loading ? (
        <Box display="flex" justifyContent="center" py={5}>
          <CircularProgress />
        </Box>
      ) : appointments.length === 0 ? (
        <Card variant="outlined" sx={{ p: 4, textAlign: 'center' }}>
          <Typography variant="h6" fontWeight="600" color="text.secondary">
            No scheduled appointments found in database.
          </Typography>
          <Typography variant="body2" color="text.secondary" mt={1}>
            {canSchedule ? 'Click "Schedule Appointment" above to create a new appointment.' : 'Currently no active appointments assigned to view.'}
          </Typography>
        </Card>
      ) : filteredAppointments.length === 0 ? (
        <Card variant="outlined" sx={{ p: 4, textAlign: 'center' }}>
          <Typography variant="h6" fontWeight="600" color="text.secondary">
            No appointments match the selected filters.
          </Typography>
          <Typography variant="body2" color="text.secondary" mt={1} mb={2}>
            Try clearing search keywords or selecting a broader status/date range.
          </Typography>
          <Button variant="outlined" startIcon={<FilterAltOffIcon />} onClick={handleResetFilters}>
            Clear All Filters
          </Button>
        </Card>
      ) : (
        <TableContainer component={Card} variant="outlined">
          <Table>
            <TableHead sx={{ bgcolor: 'action.hover' }}>
              <TableRow>
                <TableCell>Appointment ID</TableCell>
                <TableCell>
                  <TableSortLabel
                    active={orderBy === 'patient_name'}
                    direction={orderBy === 'patient_name' ? order : 'asc'}
                    onClick={() => handleSort('patient_name')}
                  >
                    Patient
                  </TableSortLabel>
                </TableCell>
                {role !== 'DOCTOR' && (
                  <TableCell>
                    <TableSortLabel
                      active={orderBy === 'doctor_name'}
                      direction={orderBy === 'doctor_name' ? order : 'asc'}
                      onClick={() => handleSort('doctor_name')}
                    >
                      Assigned Doctor
                    </TableSortLabel>
                  </TableCell>
                )}
                <TableCell>Assigned Nurse</TableCell>
                <TableCell>
                  <TableSortLabel
                    active={orderBy === 'appointment_date'}
                    direction={orderBy === 'appointment_date' ? order : 'asc'}
                    onClick={() => handleSort('appointment_date')}
                  >
                    Scheduled Date & Time
                  </TableSortLabel>
                </TableCell>
                <TableCell>Reason</TableCell>
                <TableCell>
                  <TableSortLabel
                    active={orderBy === 'status'}
                    direction={orderBy === 'status' ? order : 'asc'}
                    onClick={() => handleSort('status')}
                  >
                    Status
                  </TableSortLabel>
                </TableCell>
                {canUpdateStatus && <TableCell align="right">Actions</TableCell>}
              </TableRow>
            </TableHead>
            <TableBody>
              {paginatedAppointments.map((apt) => (
                <TableRow key={apt.public_id} hover>
                  <TableCell fontFamily="monospace" fontWeight="700">#{apt.public_id?.substring(0, 8)}</TableCell>
                  <TableCell fontWeight="600">{apt.patient_name || 'Patient'}</TableCell>
                  {role !== 'DOCTOR' && <TableCell>{apt.doctor_name || 'Doctor'}</TableCell>}
                  <TableCell>{apt.nurse_name && apt.nurse_name !== 'Unassigned' ? apt.nurse_name : '—'}</TableCell>
                  <TableCell>{new Date(apt.appointment_date).toLocaleString()}</TableCell>
                  <TableCell>{apt.reason || 'Consultation'}</TableCell>
                  <TableCell>
                    <Chip
                      label={apt.status}
                      size="small"
                      color={apt.status === 'COMPLETED' ? 'success' : apt.status === 'CANCELLED' ? 'error' : 'warning'}
                      variant="outlined"
                    />
                  </TableCell>
                  {canUpdateStatus && (
                    <TableCell align="right">
                      {apt.status === 'SCHEDULED' && (
                        <Box display="flex" gap={1} justifyContent="flex-end">
                          {canComplete && (
                            <Button
                              size="small"
                              color="success"
                              startIcon={<CheckCircleIcon />}
                              onClick={() => updateStatus(apt.public_id, 'COMPLETED')}
                            >
                              Complete
                            </Button>
                          )}
                          {canCancel && (
                            <Button
                              size="small"
                              color="error"
                              startIcon={<CancelIcon />}
                              onClick={() => updateStatus(apt.public_id, 'CANCELLED')}
                            >
                              Cancel
                            </Button>
                          )}
                        </Box>
                      )}
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <TablePagination
            rowsPerPageOptions={[10, 25, 50]}
            component="div"
            count={filteredAppointments.length}
            rowsPerPage={rowsPerPage}
            page={page}
            onPageChange={(_, newPage) => setPage(newPage)}
            onRowsPerPageChange={(e) => {
              setRowsPerPage(parseInt(e.target.value, 10));
              setPage(0);
            }}
          />
        </TableContainer>
      )}

      {/* Schedule Modal */}
      <Dialog open={openBookModal} onClose={() => setOpenBookModal(false)} maxWidth="sm" fullWidth>
        <DialogTitle fontWeight="700">Schedule New Patient Appointment</DialogTitle>
        <DialogContent dividers>
          {dropdownLoading && (
            <Box display="flex" alignItems="center" gap={1} mb={2}>
              <CircularProgress size={16} />
              <Typography variant="caption" color="text.secondary">Loading directory options...</Typography>
            </Box>
          )}

          {dropdownErrors.length > 0 && (
            <Alert severity="warning" sx={{ mb: 2 }}>
              {dropdownErrors.map((e, idx) => <div key={idx}>{e}</div>)}
            </Alert>
          )}

          {modalError && (
            <Alert severity="error" sx={{ mb: 2 }}>{modalError}</Alert>
          )}

          <Grid container spacing={2}>
            <Grid item xs={12}>
              <TextField
                select
                label="Select Patient"
                fullWidth
                required
                value={newApt.patient_public_id}
                onChange={(e) => setNewApt({ ...newApt, patient_public_id: e.target.value })}
              >
                {patientsList.map((pat) => (
                  <MenuItem key={pat.public_id} value={pat.public_id}>
                    {pat.first_name} {pat.last_name} (#{pat.public_id.substring(0, 8)})
                    {role === 'DOCTOR' && pat.assigned_doctor_public_id === user?.public_id
                      ? ' • Assigned to You'
                      : pat.assigned_doctor_name && pat.assigned_doctor_name !== 'Unassigned'
                        ? ` • ${pat.assigned_doctor_name}`
                        : ''}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                select
                label="Attending Doctor"
                fullWidth
                required
                disabled={role === 'DOCTOR'}
                value={newApt.doctor_public_id}
                onChange={(e) => setNewApt({ ...newApt, doctor_public_id: e.target.value })}
              >
                {doctorsList.map((doc) => (
                  <MenuItem key={doc.public_id} value={doc.public_id}>
                    Dr. {doc.first_name} {doc.last_name} ({doc.department || doc.email})
                  </MenuItem>
                ))}
              </TextField>
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                select
                label="Assisting Nurse (Optional)"
                fullWidth
                value={newApt.nurse_public_id}
                onChange={(e) => setNewApt({ ...newApt, nurse_public_id: e.target.value })}
              >
                <MenuItem value="">
                  <em>None (Optional)</em>
                </MenuItem>
                {nursesList.map((nur) => (
                  <MenuItem key={nur.public_id} value={nur.public_id}>
                    Nurse {nur.first_name} {nur.last_name}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>

            <Grid item xs={12}>
              <TextField
                type="datetime-local"
                label="Appointment Date & Time"
                fullWidth
                required
                InputLabelProps={{ shrink: true }}
                value={newApt.appointment_date}
                onChange={(e) => setNewApt({ ...newApt, appointment_date: e.target.value })}
              />
            </Grid>

            <Grid item xs={12}>
              <TextField
                label="Consultation Reason / Clinical Notes"
                fullWidth
                multiline
                rows={3}
                placeholder="e.g. Follow-up consultation for hypertension check..."
                value={newApt.reason}
                onChange={(e) => setNewApt({ ...newApt, reason: e.target.value })}
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setOpenBookModal(false)} color="inherit">Cancel</Button>
          <Button
            onClick={handleScheduleSubmit}
            variant="contained"
            color="primary"
            disabled={submitting || dropdownLoading}
          >
            {submitting ? 'Booking...' : 'Book Appointment'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};
