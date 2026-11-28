import React, { useState, useEffect } from 'react';
import {
  Box, Card, CardContent, Typography, Alert, Button, Grid,
  Avatar, Divider, Paper, Chip, Skeleton, List, ListItem, ListItemText
} from '@mui/material';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import LogoutIcon from '@mui/icons-material/Logout';
import DescriptionIcon from '@mui/icons-material/Description';
import EventIcon from '@mui/icons-material/Event';
import NotificationsIcon from '@mui/icons-material/Notifications';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import AssignmentIndIcon from '@mui/icons-material/AssignmentInd';
import RefreshIcon from '@mui/icons-material/Refresh';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';

export const PatientPortalLandingPage = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [loadingStats, setLoadingStats] = useState(true);
  const [error, setError] = useState('');
  const [stats, setStats] = useState({
    recordsCount: 0,
    upcomingAppointmentsCount: 0,
    unreadNotificationsCount: 0,
    attendingDoctor: null,
    recentRecords: [],
    upcomingAppointments: [],
    recentNotifications: [],
  });

  const fetchDashboardStats = async () => {
    setLoadingStats(true);
    setError('');
    try {
      const [recordsRes, aptsRes, notifsRes, meRes] = await Promise.allSettled([
        api.get('/medical-records/my-records'),
        api.get('/appointments/my-appointments'),
        api.get('/auth/my-notifications'),
        api.get('/auth/me'),
      ]);

      const anyFailed = [recordsRes, aptsRes, notifsRes, meRes].some(
        (r) => r.status === 'rejected'
      );
      if (anyFailed) {
        setError('Some portal information could not be loaded. Please try refreshing.');
      }

      let recentRecords = [];
      let recordsCount = 0;
      if (recordsRes.status === 'fulfilled' && recordsRes.value.data?.status === 'success') {
        const recs = recordsRes.value.data.data || [];
        recordsCount = recs.length;
        recentRecords = recs.slice(0, 3);
      }

      let upcomingAppointments = [];
      let upcomingCount = 0;
      if (aptsRes.status === 'fulfilled' && aptsRes.value.data?.status === 'success') {
        const apts = aptsRes.value.data.data || [];
        const now = new Date();
        upcomingAppointments = apts.filter(
          (a) => a.status === 'SCHEDULED' && (!a.appointment_date || new Date(a.appointment_date) >= now)
        );
        // If all SCHEDULED appointments are counted regardless of clock skew, fall back to status === 'SCHEDULED'
        if (upcomingAppointments.length === 0) {
          upcomingAppointments = apts.filter((a) => a.status === 'SCHEDULED');
        }
        upcomingCount = upcomingAppointments.length;
      }

      let recentNotifications = [];
      let unreadNotifs = 0;
      if (notifsRes.status === 'fulfilled' && notifsRes.value.data?.status === 'success') {
        const notifs = notifsRes.value.data.data || [];
        recentNotifications = notifs.slice(0, 3);
        unreadNotifs = notifs.filter((n) => !n.is_read).length;
      }

      // Attending doctor comes strictly from canonical patients.assigned_doctor_id -> users.id
      let attendingDoc = null;
      if (meRes.status === 'fulfilled' && meRes.value.data?.status === 'success') {
        const patProfile = meRes.value.data.data?.patient_profile;
        attendingDoc = patProfile?.assigned_doctor_name || null;
      }

      setStats({
        recordsCount,
        upcomingAppointmentsCount: upcomingCount,
        unreadNotificationsCount: unreadNotifs,
        attendingDoctor: attendingDoc,
        recentRecords,
        upcomingAppointments: upcomingAppointments.slice(0, 3),
        recentNotifications,
      });
    } catch {
      setError('Failed to load patient portal data. Please try again.');
    } finally {
      setLoadingStats(false);
    }
  };

  useEffect(() => {
    fetchDashboardStats();
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <Box sx={{ maxWidth: 980, mx: 'auto', py: 2 }}>
      {/* Welcome Header */}
      <Card
        elevation={0}
        sx={{
          p: 3,
          mb: 3,
          borderRadius: 3,
          background: 'linear-gradient(135deg, #0f172a 0%, #0369a1 100%)',
          color: 'white',
        }}
      >
        <Box display="flex" justifyContent="space-between" alignItems="center" flexWrap="wrap" gap={2}>
          <Box display="flex" alignItems="center" gap={2}>
            <Avatar sx={{ bgcolor: 'secondary.main', width: 56, height: 56 }}>
              <PersonOutlineIcon sx={{ fontSize: 32 }} />
            </Avatar>
            <Box>
              <Typography variant="h5" fontWeight="700">
                Welcome, {user?.first_name || 'Patient'} {user?.last_name || ''}
              </Typography>
              <Typography variant="body2" sx={{ opacity: 0.85, mt: 0.5 }}>
                SPHINX Patient Portal
              </Typography>
            </Box>
          </Box>
          <Box display="flex" gap={1.5} flexWrap="wrap">
            <Button
              variant="contained"
              onClick={() => navigate('/patient-portal/account')}
              startIcon={<PersonOutlineIcon />}
              sx={{
                bgcolor: 'white',
                color: 'primary.dark',
                fontWeight: 700,
                textTransform: 'none',
                '&:hover': { bgcolor: 'rgba(255,255,255,0.9)' },
                borderRadius: 2,
              }}
            >
              My Account
            </Button>
            <Button
              variant="outlined"
              onClick={handleLogout}
              startIcon={<LogoutIcon />}
              sx={{
                color: 'white',
                borderColor: 'rgba(255,255,255,0.4)',
                '&:hover': { borderColor: 'white', bgcolor: 'rgba(255,255,255,0.1)' },
                borderRadius: 2,
                textTransform: 'none',
                fontWeight: 600,
              }}
            >
              Sign out
            </Button>
          </Box>
        </Box>
      </Card>

      {error && (
        <Alert severity="warning" sx={{ mb: 3 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      {/* Care Summary Banner */}
      <Card variant="outlined" sx={{ mb: 3, borderRadius: 3, bgcolor: 'background.paper' }}>
        <CardContent sx={{ p: 2.5, '&:last-child': { pb: 2.5 } }}>
          <Box display="flex" justifyContent="space-between" alignItems="center" mb={1.5}>
            <Typography variant="subtitle2" fontWeight="700" color="text.secondary">
              CARE SUMMARY
            </Typography>
            <Button
              size="small"
              startIcon={<RefreshIcon />}
              onClick={fetchDashboardStats}
              disabled={loadingStats}
              sx={{ textTransform: 'none', fontWeight: 600 }}
            >
              Refresh Stats
            </Button>
          </Box>

          <Grid container spacing={2}>
            <Grid item xs={6} sm={3}>
              <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, bgcolor: 'action.hover', textAlign: 'center' }}>
                <Box display="flex" justifyContent="center" mb={0.5}>
                  <DescriptionIcon color="primary" fontSize="small" />
                </Box>
                {loadingStats ? (
                  <Skeleton width="40%" sx={{ mx: 'auto' }} />
                ) : (
                  <Typography variant="h5" fontWeight="800" color="primary.main">
                    {stats.recordsCount}
                  </Typography>
                )}
                <Typography variant="caption" color="text.secondary" fontWeight="600">
                  Health Records
                </Typography>
              </Paper>
            </Grid>

            <Grid item xs={6} sm={3}>
              <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, bgcolor: 'action.hover', textAlign: 'center' }}>
                <Box display="flex" justifyContent="center" mb={0.5}>
                  <EventIcon color="secondary" fontSize="small" />
                </Box>
                {loadingStats ? (
                  <Skeleton width="40%" sx={{ mx: 'auto' }} />
                ) : (
                  <Typography variant="h5" fontWeight="800" color="secondary.main">
                    {stats.upcomingAppointmentsCount}
                  </Typography>
                )}
                <Typography variant="caption" color="text.secondary" fontWeight="600">
                  Upcoming Appointments
                </Typography>
              </Paper>
            </Grid>

            <Grid item xs={6} sm={3}>
              <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, bgcolor: 'action.hover', textAlign: 'center' }}>
                <Box display="flex" justifyContent="center" mb={0.5}>
                  <NotificationsIcon color="warning" fontSize="small" />
                </Box>
                {loadingStats ? (
                  <Skeleton width="40%" sx={{ mx: 'auto' }} />
                ) : (
                  <Typography variant="h5" fontWeight="800" color={stats.unreadNotificationsCount > 0 ? 'warning.main' : 'text.primary'}>
                    {stats.unreadNotificationsCount}
                  </Typography>
                )}
                <Typography variant="caption" color="text.secondary" fontWeight="600">
                  Notifications
                </Typography>
              </Paper>
            </Grid>

            <Grid item xs={6} sm={3}>
              <Paper variant="outlined" sx={{ p: 2, borderRadius: 2, bgcolor: 'action.hover', textAlign: 'center' }}>
                <Box display="flex" justifyContent="center" mb={0.5}>
                  <AssignmentIndIcon color="info" fontSize="small" />
                </Box>
                {loadingStats ? (
                  <Skeleton width="70%" sx={{ mx: 'auto' }} />
                ) : (
                  <Typography
                    variant="subtitle2"
                    fontWeight="700"
                    color={stats.attendingDoctor ? 'text.primary' : 'text.secondary'}
                    noWrap
                    title={stats.attendingDoctor || 'No doctor assigned yet'}
                  >
                    {stats.attendingDoctor || 'No doctor assigned yet'}
                  </Typography>
                )}
                <Typography variant="caption" color="text.secondary" fontWeight="600">
                  Attending Doctor
                </Typography>
              </Paper>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Main Patient Shortcuts & Live Previews */}
      <Grid container spacing={3}>
        {/* Card 1: My Health Records */}
        <Grid item xs={12} md={6}>
          <Card
            variant="outlined"
            sx={{
              p: 3,
              borderRadius: 3,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <Box>
              <Box display="flex" justifyContent="space-between" alignItems="center" mb={1.5}>
                <Box display="flex" alignItems="center" gap={1.5}>
                  <Avatar sx={{ bgcolor: 'primary.main', width: 42, height: 42 }}>
                    <DescriptionIcon />
                  </Avatar>
                  <Typography variant="h6" fontWeight="700">
                    My Health Records
                  </Typography>
                </Box>
                {!loadingStats && (
                  <Chip label={`${stats.recordsCount} Total`} size="small" color="primary" variant="outlined" />
                )}
              </Box>
              <Typography variant="body2" color="text.secondary" mb={1.5}>
                Review your diagnoses, prescriptions, lab results, and care instructions.
              </Typography>
              {loadingStats ? (
                <Skeleton variant="rectangular" height={60} sx={{ borderRadius: 1, mb: 1.5 }} />
              ) : stats.recentRecords.length === 0 ? (
                <Typography variant="caption" color="text.secondary" display="block" mb={1.5}>
                  No health records available yet.
                </Typography>
              ) : (
                <List dense disablePadding sx={{ mb: 1.5 }}>
                  {stats.recentRecords.map((rec) => (
                    <ListItem key={rec.public_id} disableGutters sx={{ py: 0.4 }}>
                      <ListItemText
                        primary={rec.disease || 'Clinical Record'}
                        secondary={rec.created_at ? new Date(rec.created_at).toLocaleDateString() : ''}
                        primaryTypographyProps={{ variant: 'body2', fontWeight: 600 }}
                        secondaryTypographyProps={{ variant: 'caption' }}
                      />
                    </ListItem>
                  ))}
                </List>
              )}
            </Box>
            <Button
              variant="contained"
              color="primary"
              onClick={() => navigate('/patient-portal/records')}
              endIcon={<ArrowForwardIcon />}
              sx={{ textTransform: 'none', fontWeight: 700, alignSelf: 'flex-start' }}
            >
              My Health Records
            </Button>
          </Card>
        </Grid>

        {/* Card 2: My Appointments */}
        <Grid item xs={12} md={6}>
          <Card
            variant="outlined"
            sx={{
              p: 3,
              borderRadius: 3,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <Box>
              <Box display="flex" justifyContent="space-between" alignItems="center" mb={1.5}>
                <Box display="flex" alignItems="center" gap={1.5}>
                  <Avatar sx={{ bgcolor: 'secondary.main', width: 42, height: 42 }}>
                    <EventIcon />
                  </Avatar>
                  <Typography variant="h6" fontWeight="700">
                    My Appointments
                  </Typography>
                </Box>
                {!loadingStats && (
                  <Chip label={`${stats.upcomingAppointmentsCount} Upcoming`} size="small" color="secondary" variant="outlined" />
                )}
              </Box>
              <Typography variant="body2" color="text.secondary" mb={1.5}>
                View your upcoming visits, appointment history, and doctor schedules.
              </Typography>
              {loadingStats ? (
                <Skeleton variant="rectangular" height={60} sx={{ borderRadius: 1, mb: 1.5 }} />
              ) : stats.upcomingAppointments.length === 0 ? (
                <Typography variant="caption" color="text.secondary" display="block" mb={1.5}>
                  No upcoming appointments scheduled.
                </Typography>
              ) : (
                <List dense disablePadding sx={{ mb: 1.5 }}>
                  {stats.upcomingAppointments.map((apt) => (
                    <ListItem key={apt.public_id} disableGutters sx={{ py: 0.4 }}>
                      <ListItemText
                        primary={`${apt.doctor_name || 'Doctor'} — ${apt.reason || 'Consultation'}`}
                        secondary={apt.appointment_date ? new Date(apt.appointment_date).toLocaleString() : ''}
                        primaryTypographyProps={{ variant: 'body2', fontWeight: 600 }}
                        secondaryTypographyProps={{ variant: 'caption' }}
                      />
                    </ListItem>
                  ))}
                </List>
              )}
            </Box>
            <Button
              variant="contained"
              color="secondary"
              onClick={() => navigate('/patient-portal/appointments')}
              endIcon={<ArrowForwardIcon />}
              sx={{ textTransform: 'none', fontWeight: 700, alignSelf: 'flex-start' }}
            >
              My Appointments
            </Button>
          </Card>
        </Grid>

        {/* Card 3: Notifications */}
        <Grid item xs={12} md={6}>
          <Card
            variant="outlined"
            sx={{
              p: 3,
              borderRadius: 3,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <Box>
              <Box display="flex" justifyContent="space-between" alignItems="center" mb={1.5}>
                <Box display="flex" alignItems="center" gap={1.5}>
                  <Avatar sx={{ bgcolor: 'warning.main', width: 42, height: 42 }}>
                    <NotificationsIcon />
                  </Avatar>
                  <Typography variant="h6" fontWeight="700">
                    Notifications
                  </Typography>
                </Box>
                {!loadingStats && stats.unreadNotificationsCount > 0 && (
                  <Chip
                    label={`${stats.unreadNotificationsCount} Unread`}
                    size="small"
                    color="warning"
                    sx={{ fontWeight: 700, color: 'white' }}
                  />
                )}
              </Box>
              <Typography variant="body2" color="text.secondary" mb={1.5}>
                Stay informed about appointment updates and new health records.
              </Typography>
              {loadingStats ? (
                <Skeleton variant="rectangular" height={60} sx={{ borderRadius: 1, mb: 1.5 }} />
              ) : stats.recentNotifications.length === 0 ? (
                <Typography variant="caption" color="text.secondary" display="block" mb={1.5}>
                  No notifications at this time.
                </Typography>
              ) : (
                <List dense disablePadding sx={{ mb: 1.5 }}>
                  {stats.recentNotifications.map((n) => (
                    <ListItem key={n.id} disableGutters sx={{ py: 0.4 }}>
                      <ListItemText
                        primary={n.title}
                        secondary={n.timestamp ? new Date(n.timestamp).toLocaleDateString() : ''}
                        primaryTypographyProps={{ variant: 'body2', fontWeight: 600 }}
                        secondaryTypographyProps={{ variant: 'caption' }}
                      />
                    </ListItem>
                  ))}
                </List>
              )}
            </Box>
            <Button
              variant="contained"
              color="warning"
              onClick={() => navigate('/patient-portal/notifications')}
              endIcon={<ArrowForwardIcon />}
              sx={{ textTransform: 'none', fontWeight: 700, alignSelf: 'flex-start', color: 'white' }}
            >
              Notifications
            </Button>
          </Card>
        </Grid>

        {/* Card 4: My Account */}
        <Grid item xs={12} md={6}>
          <Card
            variant="outlined"
            sx={{
              p: 3,
              borderRadius: 3,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <Box>
              <Box display="flex" alignItems="center" gap={1.5} mb={1.5}>
                <Avatar sx={{ bgcolor: 'primary.dark', width: 42, height: 42 }}>
                  <PersonOutlineIcon />
                </Avatar>
                <Typography variant="h6" fontWeight="700">
                  My Account
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={1.5}>
                View your personal details, update your contact information, and manage your password.
              </Typography>
              <Divider sx={{ my: 1.5 }} />
              <Typography variant="caption" color="text.secondary" display="block">
                ATTENDING DOCTOR
              </Typography>
              {loadingStats ? (
                <Skeleton width="50%" />
              ) : (
                <Typography variant="body2" fontWeight="600" color={stats.attendingDoctor ? 'primary.main' : 'text.secondary'}>
                  {stats.attendingDoctor || 'No doctor assigned yet'}
                </Typography>
              )}
            </Box>
            <Button
              variant="outlined"
              onClick={() => navigate('/patient-portal/account')}
              endIcon={<ArrowForwardIcon />}
              sx={{ textTransform: 'none', fontWeight: 600, mt: 2, alignSelf: 'flex-start' }}
            >
              My Account
            </Button>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};
