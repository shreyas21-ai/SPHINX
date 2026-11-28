import React, { useState, useEffect, useMemo } from 'react';
import {
  Box, Card, CardContent, Typography, Grid, Chip, Divider,
  CircularProgress, Alert, Button, Tabs, Tab, Dialog,
  DialogTitle, DialogContent, DialogActions, Paper, TextField,
  InputAdornment, IconButton, MenuItem
} from '@mui/material';
import EventIcon from '@mui/icons-material/Event';
import CancelIcon from '@mui/icons-material/Cancel';
import AccessTimeIcon from '@mui/icons-material/AccessTime';
import PersonIcon from '@mui/icons-material/Person';
import RefreshIcon from '@mui/icons-material/Refresh';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import EventBusyIcon from '@mui/icons-material/EventBusy';
import SearchIcon from '@mui/icons-material/Search';
import ClearIcon from '@mui/icons-material/Clear';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import CloseIcon from '@mui/icons-material/Close';
import api from '../services/api';

const formatIstDate = (isoStr) => {
  if (!isoStr) return 'N/A';
  try {
    return new Date(isoStr).toLocaleDateString('en-IN', {
      timeZone: 'Asia/Kolkata',
      weekday: 'short',
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return 'N/A';
  }
};

const formatIstTime = (isoStr) => {
  if (!isoStr) return '';
  try {
    return `${new Date(isoStr).toLocaleTimeString('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    })} IST`;
  } catch {
    return '';
  }
};

export const PatientAppointmentsPage = () => {
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [activeTab, setActiveTab] = useState(0);

  const [searchTerm, setSearchTerm] = useState('');
  const [sortOption, setSortOption] = useState('date_asc');

  const [selectedAppointment, setSelectedAppointment] = useState(null);
  const [cancelModalOpen, setCancelModalOpen] = useState(false);
  const [appointmentToCancel, setAppointmentToCancel] = useState(null);
  const [cancelling, setCancelling] = useState(false);

  const fetchAppointments = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/appointments/my-appointments');
      if (res.data?.status === 'success') {
        setAppointments(res.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Unable to load appointments.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAppointments();
  }, []);

  const counts = useMemo(() => {
    return {
      total: appointments.length,
      upcoming: appointments.filter((a) => a.status === 'SCHEDULED').length,
      completed: appointments.filter((a) => a.status === 'COMPLETED').length,
      cancelled: appointments.filter((a) => a.status === 'CANCELLED').length,
    };
  }, [appointments]);

  const handleOpenCancelModal = (apt) => {
    setAppointmentToCancel(apt);
    setCancelModalOpen(true);
  };

  const handleCloseCancelModal = () => {
    if (cancelling) return;
    setCancelModalOpen(false);
    setAppointmentToCancel(null);
  };

  const handleConfirmCancel = async () => {
    if (!appointmentToCancel) return;
    setCancelling(true);
    setError('');
    setSuccessMsg('');

    try {
      const res = await api.patch(`/appointments/my-appointments/${appointmentToCancel.public_id}/cancel`);
      if (res.data?.status === 'success') {
        setSuccessMsg('Your appointment has been cancelled.');
        handleCloseCancelModal();
        await fetchAppointments();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to cancel appointment. Please try again.');
      handleCloseCancelModal();
    } finally {
      setCancelling(false);
    }
  };

  const handleResetFilters = () => {
    setSearchTerm('');
    setActiveTab(0);
    setSortOption('date_asc');
  };

  const filteredAppointments = useMemo(() => {
    return appointments.filter((apt) => {
      if (activeTab === 1 && apt.status !== 'SCHEDULED') return false;
      if (activeTab === 2 && apt.status !== 'COMPLETED') return false;
      if (activeTab === 3 && apt.status !== 'CANCELLED') return false;

      if (searchTerm.trim()) {
        const term = searchTerm.toLowerCase();
        const doc = (apt.doctor_name || '').toLowerCase();
        const reason = (apt.reason || '').toLowerCase();
        if (!doc.includes(term) && !reason.includes(term)) {
          return false;
        }
      }
      return true;
    }).sort((a, b) => {
      const timeA = new Date(a.appointment_date).getTime() || 0;
      const timeB = new Date(b.appointment_date).getTime() || 0;
      return sortOption === 'date_asc' ? timeA - timeB : timeB - timeA;
    });
  }, [appointments, activeTab, searchTerm, sortOption]);

  const getStatusChip = (status) => {
    switch (status) {
      case 'SCHEDULED':
        return (
          <Chip
            icon={<EventIcon fontSize="small" />}
            label="Upcoming"
            color="primary"
            size="small"
            sx={{ fontWeight: 700 }}
          />
        );
      case 'COMPLETED':
        return (
          <Chip
            icon={<CheckCircleOutlineIcon fontSize="small" />}
            label="Completed"
            color="success"
            size="small"
            sx={{ fontWeight: 700 }}
          />
        );
      case 'CANCELLED':
        return (
          <Chip
            icon={<CancelIcon fontSize="small" />}
            label="Cancelled"
            color="default"
            size="small"
            sx={{ fontWeight: 600 }}
          />
        );
      default:
        return <Chip label={status} size="small" />;
    }
  };

  const hasActiveFilters = searchTerm.trim() !== '' || activeTab !== 0 || sortOption !== 'date_asc';

  return (
    <Box sx={{ maxWidth: 1000, mx: 'auto', py: 2 }}>
      {/* Page Header */}
      <Box sx={{ mb: 3, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
        <Box>
          <Box display="flex" alignItems="center" gap={1.5}>
            <EventIcon color="primary" sx={{ fontSize: 32 }} />
            <Typography variant="h4" fontWeight="700" color="text.primary">
              My Appointments
            </Typography>
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            View your scheduled consultations, attending doctors, and visit history.
          </Typography>
        </Box>
        <Button
          variant="outlined"
          size="small"
          startIcon={<RefreshIcon />}
          onClick={fetchAppointments}
          disabled={loading}
          sx={{ textTransform: 'none', fontWeight: 600 }}
        >
          Refresh
        </Button>
      </Box>

      {/* Appointment Summary Cards */}
      <Grid container spacing={2} mb={3}>
        <Grid item xs={6} sm={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, textAlign: 'center', bgcolor: 'action.hover' }}>
            <Typography variant="h5" fontWeight="800" color="text.primary">{counts.total}</Typography>
            <Typography variant="caption" color="text.secondary" fontWeight="600">Total Appointments</Typography>
          </Paper>
        </Grid>
        <Grid item xs={6} sm={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, textAlign: 'center', bgcolor: 'action.hover' }}>
            <Typography variant="h5" fontWeight="800" color="primary.main">{counts.upcoming}</Typography>
            <Typography variant="caption" color="text.secondary" fontWeight="600">Upcoming</Typography>
          </Paper>
        </Grid>
        <Grid item xs={6} sm={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, textAlign: 'center', bgcolor: 'action.hover' }}>
            <Typography variant="h5" fontWeight="800" color="success.main">{counts.completed}</Typography>
            <Typography variant="caption" color="text.secondary" fontWeight="600">Completed</Typography>
          </Paper>
        </Grid>
        <Grid item xs={6} sm={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, textAlign: 'center', bgcolor: 'action.hover' }}>
            <Typography variant="h5" fontWeight="800" color="text.secondary">{counts.cancelled}</Typography>
            <Typography variant="caption" color="text.secondary" fontWeight="600">Cancelled</Typography>
          </Paper>
        </Grid>
      </Grid>

      {/* Simple Reception Notice */}
      <Alert severity="info" icon={<InfoOutlinedIcon fontSize="inherit" />} sx={{ mb: 3, borderRadius: 2 }}>
        To schedule a new consultation, please contact the hospital reception.
      </Alert>

      {successMsg && (
        <Alert role="status" aria-live="polite" severity="success" sx={{ mb: 2, borderRadius: 2 }} onClose={() => setSuccessMsg('')}>
          {successMsg}
        </Alert>
      )}
      {error && (
        <Alert role="alert" aria-live="assertive" severity="error" sx={{ mb: 2, borderRadius: 2 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      {/* Filter Toolbar */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ pb: '16px !important' }}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                size="small"
                placeholder="Search by doctor or consultation reason..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon color="action" fontSize="small" />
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

            <Grid item xs={6} sm={3}>
              <TextField
                select
                fullWidth
                size="small"
                label="Sort By"
                value={sortOption}
                onChange={(e) => setSortOption(e.target.value)}
              >
                <MenuItem value="date_asc">Earliest First</MenuItem>
                <MenuItem value="date_desc">Latest First</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={6} sm={3} display="flex" justifyContent="flex-end" alignItems="center" gap={1}>
              {hasActiveFilters && (
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<FilterAltOffIcon />}
                  onClick={handleResetFilters}
                >
                  Reset
                </Button>
              )}
              <Chip label={`${filteredAppointments.length} Visits`} size="medium" color="primary" variant="outlined" />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Filter Tabs */}
      <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 3 }}>
        <Tabs
          value={activeTab}
          onChange={(_, val) => setActiveTab(val)}
          textColor="primary"
          indicatorColor="primary"
          variant="scrollable"
          scrollButtons="auto"
        >
          <Tab label={`All (${counts.total})`} sx={{ textTransform: 'none', fontWeight: 600 }} />
          <Tab label={`Upcoming (${counts.upcoming})`} sx={{ textTransform: 'none', fontWeight: 600 }} />
          <Tab label={`Completed (${counts.completed})`} sx={{ textTransform: 'none', fontWeight: 600 }} />
          <Tab label={`Cancelled (${counts.cancelled})`} sx={{ textTransform: 'none', fontWeight: 600 }} />
        </Tabs>
      </Box>

      {/* Content */}
      {loading ? (
        <Box display="flex" flexDirection="column" alignItems="center" justifyContent="center" py={8}>
          <CircularProgress color="primary" sx={{ mb: 2 }} />
          <Typography variant="body2" color="text.secondary">
            Loading your appointments...
          </Typography>
        </Box>
      ) : appointments.length === 0 ? (
        <Card variant="outlined" sx={{ p: 6, textAlign: 'center', borderRadius: 3 }}>
          <EventBusyIcon sx={{ fontSize: 56, color: 'text.secondary', opacity: 0.6, mb: 1.5 }} />
          <Typography variant="h6" fontWeight="700" color="text.primary" gutterBottom>
            No Appointments Found
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 480, mx: 'auto' }}>
            You do not have any appointments on record. To schedule a new consultation, please contact the hospital reception.
          </Typography>
        </Card>
      ) : filteredAppointments.length === 0 ? (
        <Card variant="outlined" sx={{ p: 6, textAlign: 'center', borderRadius: 3 }}>
          <EventBusyIcon sx={{ fontSize: 56, color: 'text.secondary', opacity: 0.6, mb: 1.5 }} />
          <Typography variant="h6" fontWeight="700" color="text.primary" gutterBottom>
            No matching appointments
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 480, mx: 'auto', mb: 2 }}>
            Try adjusting your search or status filter.
          </Typography>
          <Button variant="outlined" startIcon={<FilterAltOffIcon />} onClick={handleResetFilters}>
            Reset Filters
          </Button>
        </Card>
      ) : (
        <Grid container spacing={2.5}>
          {filteredAppointments.map((apt) => (
            <Grid item xs={12} key={apt.public_id}>
              <Card variant="outlined" sx={{ borderRadius: 2.5, p: { xs: 2.5, sm: 3 } }}>
                <Box display="flex" justifyContent="space-between" alignItems="flex-start" flexWrap="wrap" gap={1.5} mb={2}>
                  <Box>
                    <Box display="flex" alignItems="center" gap={1.5} flexWrap="wrap">
                      <Typography variant="h6" fontWeight="700" color="text.primary">
                        {apt.reason || 'Clinical Consultation'}
                      </Typography>
                      {getStatusChip(apt.status)}
                    </Box>
                  </Box>

                  <Box display="flex" gap={1}>
                    <Button
                      variant="outlined"
                      size="small"
                      onClick={() => setSelectedAppointment(apt)}
                      sx={{ textTransform: 'none', fontWeight: 600, borderRadius: 2 }}
                    >
                      View Details
                    </Button>
                    {apt.status === 'SCHEDULED' && (
                      <Button
                        variant="outlined"
                        color="error"
                        size="small"
                        startIcon={<CancelIcon />}
                        onClick={() => handleOpenCancelModal(apt)}
                        sx={{ textTransform: 'none', fontWeight: 600, borderRadius: 2 }}
                      >
                        Cancel Visit
                      </Button>
                    )}
                  </Box>
                </Box>

                <Divider sx={{ mb: 2 }} />

                <Grid container spacing={2}>
                  <Grid item xs={12} sm={6}>
                    <Box display="flex" alignItems="center" gap={1}>
                      <AccessTimeIcon color="primary" fontSize="small" />
                      <Box>
                        <Typography variant="caption" color="text.secondary" fontWeight="700" display="block">
                          DATE &amp; TIME (IST)
                        </Typography>
                        <Typography variant="body2" fontWeight="600">
                          {formatIstDate(apt.appointment_date)} • {formatIstTime(apt.appointment_date)}
                        </Typography>
                      </Box>
                    </Box>
                  </Grid>

                  <Grid item xs={12} sm={6}>
                    <Box display="flex" alignItems="center" gap={1}>
                      <PersonIcon color="secondary" fontSize="small" />
                      <Box>
                        <Typography variant="caption" color="text.secondary" fontWeight="700" display="block">
                          APPOINTMENT DOCTOR
                        </Typography>
                        <Typography variant="body2" fontWeight="600">
                          {apt.doctor_name || 'Assigned Doctor'}
                        </Typography>
                      </Box>
                    </Box>
                  </Grid>

                  {apt.nurse_name && apt.nurse_name !== 'Unassigned' && (
                    <Grid item xs={12} sm={6}>
                      <Box display="flex" alignItems="center" gap={1}>
                        <PersonIcon color="info" fontSize="small" />
                        <Box>
                          <Typography variant="caption" color="text.secondary" fontWeight="700" display="block">
                            ASSISTING NURSE
                          </Typography>
                          <Typography variant="body2">{apt.nurse_name}</Typography>
                        </Box>
                      </Box>
                    </Grid>
                  )}
                </Grid>
              </Card>
            </Grid>
          ))}
        </Grid>
      )}

      {/* View Appointment Details Dialog */}
      <Dialog
        open={Boolean(selectedAppointment)}
        onClose={() => setSelectedAppointment(null)}
        maxWidth="sm"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        {selectedAppointment && (
          <>
            <DialogTitle sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography variant="h6" fontWeight="700">
                Appointment Details
              </Typography>
              <IconButton size="small" onClick={() => setSelectedAppointment(null)}>
                <CloseIcon />
              </IconButton>
            </DialogTitle>
            <Divider />
            <DialogContent sx={{ p: 3 }}>
              <Grid container spacing={2}>
                <Grid item xs={12}>
                  <Typography variant="caption" color="text.secondary" fontWeight="700">CONSULTATION REASON</Typography>
                  <Typography variant="body1" fontWeight="600">{selectedAppointment.reason || 'Clinical Consultation'}</Typography>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <Typography variant="caption" color="text.secondary" fontWeight="700">DATE (IST)</Typography>
                  <Typography variant="body2" fontWeight="600">{formatIstDate(selectedAppointment.appointment_date)}</Typography>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <Typography variant="caption" color="text.secondary" fontWeight="700">TIME (IST)</Typography>
                  <Typography variant="body2" fontWeight="600">{formatIstTime(selectedAppointment.appointment_date)}</Typography>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <Typography variant="caption" color="text.secondary" fontWeight="700">DOCTOR</Typography>
                  <Typography variant="body2" fontWeight="600">{selectedAppointment.doctor_name || 'Assigned Doctor'}</Typography>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <Typography variant="caption" color="text.secondary" fontWeight="700">STATUS</Typography>
                  <Box mt={0.5}>{getStatusChip(selectedAppointment.status)}</Box>
                </Grid>
                {selectedAppointment.nurse_name && selectedAppointment.nurse_name !== 'Unassigned' && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">ASSISTING NURSE</Typography>
                    <Typography variant="body2">{selectedAppointment.nurse_name}</Typography>
                  </Grid>
                )}
              </Grid>
            </DialogContent>
            <Divider />
            <DialogActions sx={{ px: 3, py: 2 }}>
              <Button onClick={() => setSelectedAppointment(null)} variant="outlined">Close</Button>
            </DialogActions>
          </>
        )}
      </Dialog>

      {/* Cancellation Confirmation Dialog */}
      <Dialog
        open={cancelModalOpen}
        onClose={handleCloseCancelModal}
        maxWidth="xs"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        <DialogTitle fontWeight="700">Cancel Appointment</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" gutterBottom>
            Are you sure you want to cancel your appointment?
          </Typography>
          <Paper variant="outlined" sx={{ p: 2, my: 1.5, bgcolor: 'action.hover' }}>
            <Typography variant="body2" fontWeight="700" color="primary">
              {appointmentToCancel?.reason || 'Clinical Consultation'}
            </Typography>
            <Typography variant="caption" color="text.secondary" display="block">
              {formatIstDate(appointmentToCancel?.appointment_date)} • {formatIstTime(appointmentToCancel?.appointment_date)}
            </Typography>
            <Typography variant="caption" color="text.secondary" display="block">
              Doctor: {appointmentToCancel?.doctor_name || 'Assigned Doctor'}
            </Typography>
          </Paper>
          <Typography variant="caption" color="text.secondary">
            To book a new appointment after cancelling, please contact the hospital reception.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={handleCloseCancelModal} disabled={cancelling} color="inherit">
            Keep Appointment
          </Button>
          <Button
            onClick={handleConfirmCancel}
            color="error"
            variant="contained"
            disabled={cancelling}
          >
            {cancelling ? 'Cancelling...' : 'Confirm Cancellation'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};
