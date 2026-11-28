import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Grid, Card, CardContent, Typography, Box, Button, CircularProgress,
  Paper, Divider, Chip, Avatar, Skeleton, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, Alert, AlertTitle, Collapse, IconButton,
  Tabs, Tab, Dialog, DialogTitle, DialogContent, DialogActions
} from '@mui/material';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import PeopleIcon from '@mui/icons-material/People';
import LocalHospitalIcon from '@mui/icons-material/LocalHospital';
import EventIcon from '@mui/icons-material/Event';
import LockSearchIcon from '@mui/icons-material/ManageSearch';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import ShieldIcon from '@mui/icons-material/Shield';
import ReceiptLongIcon from '@mui/icons-material/ReceiptLong';
import CalculateIcon from '@mui/icons-material/Calculate';
import PersonIcon from '@mui/icons-material/Person';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';

const StatCard = ({ title, value, icon, color, subtitle, loading }) => (
  <Card variant="outlined">
    <CardContent>
      <Box display="flex" justifyContent="space-between" alignItems="flex-start">
        <Box>
          <Typography variant="caption" color="text.secondary" fontWeight="700" textTransform="uppercase">
            {title}
          </Typography>
          {loading ? (
            <Skeleton width={80} height={40} />
          ) : (
            <Typography variant="h4" fontWeight="700" sx={{ my: 0.5 }}>
              {value ?? 0}
            </Typography>
          )}
          <Typography variant="caption" color="text.secondary">
            {subtitle}
          </Typography>
        </Box>
        <Avatar sx={{ bgcolor: `${color}.main`, width: 48, height: 48 }}>
          {icon}
        </Avatar>
      </Box>
    </CardContent>
  </Card>
);

export const DashboardPage = () => {
  const navigate = useNavigate();
  const { user, role } = useAuth();

  const [stats, setStats] = useState(null);
  const [patientsList, setPatientsList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [alerts, setAlerts] = useState(null);
  const [alertsLoading, setAlertsLoading] = useState(false);
  const [alertsError, setAlertsError] = useState(null);
  const [alertsExpanded, setAlertsExpanded] = useState(true);
  const [alertTab, setAlertTab] = useState(0);
  const [alertActionLoading, setAlertActionLoading] = useState(false);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [receptionistTab, setReceptionistTab] = useState(0);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const response = await api.get('/dashboard/stats');
        if (response.data?.status === 'success') {
          setStats(response.data.data);
        }
        if (role === 'NURSE') {
          const patRes = await api.get('/patients').catch(() => ({ data: { data: [] } }));
          if (patRes.data?.status === 'success') {
            setPatientsList(patRes.data.data || []);
          }
        }
        // Fetch security alerts for ADMIN only
        if (role === 'ADMIN') {
          setAlertsLoading(true);
          setAlertsError(null);
          try {
            const alertRes = await api.get('/dashboard/alerts');
            if (alertRes?.data?.status === 'success') {
              setAlerts(alertRes.data.data);
            } else {
              setAlerts(null);
            }
          } catch (err) {
            console.error("Failed to load dashboard alerts:", err);
            setAlertsError(err.response?.data?.message || 'Failed to retrieve security activity alerts.');
          } finally {
            setAlertsLoading(false);
          }
        }
      } catch (err) {
        console.error("Failed to load dashboard stats:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, [role]);

  const refreshAlerts = async () => {
    try {
      const alertRes = await api.get('/dashboard/alerts');
      if (alertRes.data?.status === 'success') {
        setAlerts(alertRes.data.data);
      }
    } catch {
      // Keep existing alert state on transient failure
    }
  };

  const handleAlertAction = async (publicId, action) => {
    if (!publicId) return;
    setAlertActionLoading(true);
    try {
      await api.patch(`/dashboard/alerts/${publicId}/${action}`, {});
      setSelectedAlert(null);
      await refreshAlerts();
    } finally {
      setAlertActionLoading(false);
    }
  };

  if (role === 'NURSE') {
    return (
      <Box>
        {/* Nurse Header Banner */}
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
          <Box>
            <Typography variant="h4" fontWeight="700">
              Healthcare Dashboard
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Welcome back, {user?.first_name} {user?.last_name} (NURSE) • Patient Care Overview
            </Typography>
          </Box>
          <Button
            variant="contained"
            color="primary"
            startIcon={<LockSearchIcon />}
            onClick={() => navigate('/search')}
            size="large"
          >
            Cryptographic Search
          </Button>
        </Box>

        {/* Nurse Metric Cards */}
        <Grid container spacing={2.5} mb={3}>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              title="MY ASSIGNED PATIENTS"
              value={stats?.statistics?.patient_count}
              subtitle="Authorized patients under nursing care"
              icon={<PeopleIcon />}
              color="primary"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              title="TODAY'S APPOINTMENTS"
              value={stats?.statistics?.today_appointments}
              subtitle="Consultations scheduled for today"
              icon={<EventIcon />}
              color="warning"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              title="UPCOMING APPOINTMENTS"
              value={stats?.statistics?.upcoming_appointments_count}
              subtitle="Scheduled upcoming consultations"
              icon={<EventIcon />}
              color="secondary"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              title="RECENT PATIENT ACCESSES"
              value={stats?.statistics?.today_searches}
              subtitle="Patient record lookups today"
              icon={<LockSearchIcon />}
              color="info"
              loading={loading}
            />
          </Grid>
        </Grid>

        {/* Section 1: Today's Schedule */}
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" fontWeight="700" mb={1}>
              Today's Schedule
            </Typography>
            <Divider sx={{ mb: 2 }} />

            {!stats?.upcoming_appointments || stats.upcoming_appointments.length === 0 ? (
              <Typography variant="body2" color="text.secondary" py={2}>
                No scheduled appointments found for today.
              </Typography>
            ) : (
              <TableContainer component={Paper} variant="outlined">
                <Table size="small">
                  <TableHead sx={{ bgcolor: 'action.hover' }}>
                    <TableRow>
                      <TableCell fontWeight="700">Time</TableCell>
                      <TableCell fontWeight="700">Patient</TableCell>
                      <TableCell fontWeight="700">Assigned Doctor</TableCell>
                      <TableCell fontWeight="700">Assigned Nurse</TableCell>
                      <TableCell fontWeight="700">Reason</TableCell>
                      <TableCell fontWeight="700">Status</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {stats.upcoming_appointments.map((apt) => (
                      <TableRow key={apt.public_id} hover>
                        <TableCell fontWeight="600">{new Date(apt.appointment_date).toLocaleString()}</TableCell>
                        <TableCell fontWeight="600">{apt.patient_name || 'Patient'}</TableCell>
                        <TableCell>{apt.doctor_name || 'Doctor'}</TableCell>
                        <TableCell>{apt.nurse_name || 'Unassigned'}</TableCell>
                        <TableCell>{apt.reason || 'Consultation'}</TableCell>
                        <TableCell>
                          <Chip
                            label={apt.status}
                            size="small"
                            color={apt.status === 'COMPLETED' ? 'success' : apt.status === 'CANCELLED' ? 'error' : 'warning'}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        {/* Section 2: My Patients Overview */}
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={1}>
              <Typography variant="h6" fontWeight="700">
                My Patients
              </Typography>
              <Button size="small" onClick={() => navigate('/patients')}>View All Patients</Button>
            </Box>
            <Divider sx={{ mb: 2 }} />

            {patientsList.length === 0 ? (
              <Typography variant="body2" color="text.secondary" py={2}>
                No patient records loaded.
              </Typography>
            ) : (
              <TableContainer component={Paper} variant="outlined">
                <Table size="small">
                  <TableHead sx={{ bgcolor: 'action.hover' }}>
                    <TableRow>
                      <TableCell fontWeight="700">Patient</TableCell>
                      <TableCell fontWeight="700">Attending Doctor</TableCell>
                      <TableCell fontWeight="700">Blood Group</TableCell>
                      <TableCell fontWeight="700">Gender / Contact</TableCell>
                      <TableCell align="right" fontWeight="700">Action</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {patientsList.slice(0, 5).map((p) => (
                      <TableRow key={p.public_id} hover>
                        <TableCell fontWeight="600">{p.first_name} {p.last_name}</TableCell>
                        <TableCell>{p.assigned_doctor_name || 'Unassigned'}</TableCell>
                        <TableCell>
                          <Chip label={p.blood_group || 'N/A'} size="small" variant="outlined" color="primary" />
                        </TableCell>
                        <TableCell>{p.gender || 'N/A'} • {p.phone || 'N/A'}</TableCell>
                        <TableCell align="right">
                          <Button
                            size="small"
                            variant="outlined"
                            onClick={() => navigate(`/patients/${p.public_id}`)}
                          >
                            View Patient
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        {/* Nurse Quick Actions */}
        <Grid container spacing={2}>
          <Grid item xs={12} sm={6}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/search')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <LockSearchIcon color="primary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Cryptographic Search
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Search encrypted patient records using blind HMAC search index under nursing scope.
              </Typography>
              <Button size="small" endIcon={<ArrowForwardIcon />}>Launch Console</Button>
            </Paper>
          </Grid>

          <Grid item xs={12} sm={6}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/patients')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <PeopleIcon color="secondary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Patient Directory
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                View authorized patient records and clinical history for patients under nursing care.
              </Typography>
              <Button size="small" color="secondary" endIcon={<ArrowForwardIcon />}>View Patient Directory</Button>
            </Paper>
          </Grid>
        </Grid>
      </Box>
    );
  }

  if (role === 'DOCTOR') {
    return (
      <Box>
        {/* Doctor Header Banner */}
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
          <Box>
            <Typography variant="h4" fontWeight="700">
              Doctor Clinical Workspace
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Welcome back, Dr. {user?.first_name} {user?.last_name} • Scoped Patient Care Console
            </Typography>
          </Box>
          <Button
            variant="contained"
            color="primary"
            startIcon={<LockSearchIcon />}
            onClick={() => navigate('/search')}
            size="large"
          >
            Secure Search
          </Button>
        </Box>

        {/* Doctor Metric Cards */}
        <Grid container spacing={2.5} mb={3}>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="My Patients"
              value={stats?.statistics?.patient_count}
              subtitle="Authorized patients under my care"
              icon={<PeopleIcon />}
              color="primary"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="My Today's Appointments"
              value={stats?.statistics?.today_appointments}
              subtitle="Consultations scheduled for today"
              icon={<EventIcon />}
              color="warning"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="My Secure Searches Today"
              value={stats?.statistics?.today_searches}
              subtitle="Cryptographic index lookups"
              icon={<LockSearchIcon />}
              color="info"
              loading={loading}
            />
          </Grid>
        </Grid>

        {/* Doctor Upcoming Appointments Table */}
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" fontWeight="700" mb={1}>
              My Assigned Appointments
            </Typography>
            <Divider sx={{ mb: 2 }} />

            {!stats?.upcoming_appointments || stats.upcoming_appointments.length === 0 ? (
              <Typography variant="body2" color="text.secondary" py={2}>
                No upcoming appointments currently assigned to you.
              </Typography>
            ) : (
              <TableContainer component={Paper} variant="outlined">
                <Table size="small">
                  <TableHead sx={{ bgcolor: 'action.hover' }}>
                    <TableRow>
                      <TableCell fontWeight="700">Appointment ID</TableCell>
                      <TableCell fontWeight="700">Patient</TableCell>
                      <TableCell fontWeight="700">Assigned Nurse</TableCell>
                      <TableCell fontWeight="700">Scheduled Date & Time</TableCell>
                      <TableCell fontWeight="700">Reason / Clinical Notes</TableCell>
                      <TableCell fontWeight="700">Status</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {stats.upcoming_appointments.map((apt) => (
                      <TableRow key={apt.public_id} hover>
                        <TableCell>#{apt.public_id?.substring(0, 8)}</TableCell>
                        <TableCell fontWeight="600">{apt.patient_name || 'Patient'}</TableCell>
                        <TableCell>{apt.nurse_name || 'Unassigned'}</TableCell>
                        <TableCell>{new Date(apt.appointment_date).toLocaleString()}</TableCell>
                        <TableCell>{apt.reason || 'General Consultation'}</TableCell>
                        <TableCell>
                          <Chip
                            label={apt.status}
                            size="small"
                            color={apt.status === 'COMPLETED' ? 'success' : apt.status === 'CANCELLED' ? 'error' : 'warning'}
                            variant="outlined"
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        {/* Doctor Quick Actions */}
        <Grid container spacing={2}>
          <Grid item xs={12} sm={6}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/search')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <LockSearchIcon color="primary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Secure Cryptographic Search
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Search encrypted patient records using HMAC blind index (Exact & Substring).
              </Typography>
              <Button size="small" endIcon={<ArrowForwardIcon />}>Launch Console</Button>
            </Paper>
          </Grid>

          <Grid item xs={12} sm={6}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/patients')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <PeopleIcon color="secondary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  My Patients Directory
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                View authorized patient records and clinical history for patients under your care.
              </Typography>
              <Button size="small" color="secondary" endIcon={<ArrowForwardIcon />}>View My Patients</Button>
            </Paper>
          </Grid>
        </Grid>
      </Box>
    );
  }

  if (role === 'RECEPTIONIST') {
    const todayAppointments = stats?.today_appointments || [];
    const upcomingAppointments = stats?.upcoming_appointments || [];
    const recentClaims = stats?.recent_claims || [];

    return (
      <Box>
        {/* Receptionist Header Banner */}
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
          <Box>
            <Typography variant="h4" fontWeight="700">
              Patient Intake & Reception Dashboard
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Welcome back, {user?.first_name} {user?.last_name} ({role}) • Patient Intake & Scheduling Console
            </Typography>
          </Box>
          <Button
            variant="contained"
            color="primary"
            startIcon={<PeopleIcon />}
            onClick={() => navigate('/patients')}
            size="large"
          >
            Patient Directory
          </Button>
        </Box>

        {/* Receptionist KPI Metric Cards */}
        <Grid container spacing={2.5} mb={3}>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="Today's Appointments"
              value={stats?.statistics?.today_appointments}
              subtitle="Scheduled consultations for today"
              icon={<EventIcon />}
              color="primary"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="Upcoming Appointments"
              value={stats?.statistics?.upcoming_appointments_count}
              subtitle="Future scheduled consultations"
              icon={<EventIcon />}
              color="secondary"
              loading={loading}
            />
          </Grid>
          <Grid item xs={12} sm={4}>
            <StatCard
              title="Total Registered Patients"
              value={stats?.statistics?.patient_count}
              subtitle="Hospital directory intake scope"
              icon={<PeopleIcon />}
              color="info"
              loading={loading}
            />
          </Grid>
        </Grid>

        {/* Compact Appointment Overview */}
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={1} flexWrap="wrap" gap={1}>
              <Box>
                <Typography variant="h6" fontWeight="700">
                  Appointment Schedule Overview
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Compact administrative overview of patient visits and consultation statuses
                </Typography>
              </Box>
              <Button
                size="small"
                variant="outlined"
                onClick={() => navigate('/appointments')}
                endIcon={<ArrowForwardIcon />}
              >
                View All Appointments
              </Button>
            </Box>

            <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 2, mt: 1 }}>
              <Tabs
                value={receptionistTab}
                onChange={(e, val) => setReceptionistTab(val)}
                aria-label="receptionist appointment tabs"
              >
                <Tab label={`Today's Appointments (${todayAppointments.length})`} />
                <Tab label={`Upcoming Appointments (${upcomingAppointments.length})`} />
              </Tabs>
            </Box>

            {loading ? (
              <Box display="flex" justifyContent="center" py={4}>
                <CircularProgress size={32} />
              </Box>
            ) : receptionistTab === 0 ? (
              todayAppointments.length === 0 ? (
                <Box sx={{ py: 4, textAlign: 'center', bgcolor: 'action.hover', borderRadius: 1 }}>
                  <EventIcon sx={{ fontSize: 40, color: 'text.secondary', mb: 1, opacity: 0.6 }} />
                  <Typography variant="body2" color="text.secondary" fontWeight="600">
                    No appointments scheduled for today.
                  </Typography>
                  <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                    View the Upcoming Appointments tab or navigate to the Appointments directory to schedule visits.
                  </Typography>
                </Box>
              ) : (
                <TableContainer component={Paper} variant="outlined">
                  <Table size="small">
                    <TableHead sx={{ bgcolor: 'action.hover' }}>
                      <TableRow>
                        <TableCell fontWeight="700">Scheduled Time</TableCell>
                        <TableCell fontWeight="700">Patient</TableCell>
                        <TableCell fontWeight="700">Assigned Doctor</TableCell>
                        <TableCell fontWeight="700">Assigned Nurse</TableCell>
                        <TableCell fontWeight="700">Reason</TableCell>
                        <TableCell fontWeight="700">Status</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {todayAppointments.map((apt) => (
                        <TableRow key={apt.public_id} hover>
                          <TableCell fontWeight="600">
                            {new Date(apt.appointment_date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </TableCell>
                          <TableCell fontWeight="600">{apt.patient_name || 'Patient'}</TableCell>
                          <TableCell>{apt.doctor_name || 'Unassigned'}</TableCell>
                          <TableCell>{apt.nurse_name || 'Unassigned'}</TableCell>
                          <TableCell>{apt.reason || 'Consultation'}</TableCell>
                          <TableCell>
                            <Chip
                              label={apt.status}
                              size="small"
                              color={apt.status === 'COMPLETED' ? 'success' : apt.status === 'CANCELLED' ? 'error' : 'warning'}
                              variant="outlined"
                            />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )
            ) : (
              upcomingAppointments.length === 0 ? (
                <Box sx={{ py: 4, textAlign: 'center', bgcolor: 'action.hover', borderRadius: 1 }}>
                  <EventIcon sx={{ fontSize: 40, color: 'text.secondary', mb: 1, opacity: 0.6 }} />
                  <Typography variant="body2" color="text.secondary" fontWeight="600">
                    No upcoming appointments found.
                  </Typography>
                  <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                    New appointments can be scheduled from the Appointments workspace.
                  </Typography>
                </Box>
              ) : (
                <TableContainer component={Paper} variant="outlined">
                  <Table size="small">
                    <TableHead sx={{ bgcolor: 'action.hover' }}>
                      <TableRow>
                        <TableCell fontWeight="700">Scheduled Date & Time</TableCell>
                        <TableCell fontWeight="700">Patient</TableCell>
                        <TableCell fontWeight="700">Assigned Doctor</TableCell>
                        <TableCell fontWeight="700">Assigned Nurse</TableCell>
                        <TableCell fontWeight="700">Reason</TableCell>
                        <TableCell fontWeight="700">Status</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {upcomingAppointments.map((apt) => (
                        <TableRow key={apt.public_id} hover>
                          <TableCell fontWeight="600">
                            {new Date(apt.appointment_date).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
                          </TableCell>
                          <TableCell fontWeight="600">{apt.patient_name || 'Patient'}</TableCell>
                          <TableCell>{apt.doctor_name || 'Unassigned'}</TableCell>
                          <TableCell>{apt.nurse_name || 'Unassigned'}</TableCell>
                          <TableCell>{apt.reason || 'Consultation'}</TableCell>
                          <TableCell>
                            <Chip
                              label={apt.status}
                              size="small"
                              color={apt.status === 'COMPLETED' ? 'success' : apt.status === 'CANCELLED' ? 'error' : 'warning'}
                              variant="outlined"
                            />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )
            )}
          </CardContent>
        </Card>

        {/* Insurance & Billing Section (Integrated into Receptionist Dashboard) */}
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={2} flexWrap="wrap" gap={1}>
              <Box>
                <Typography variant="h6" fontWeight="700">
                  Insurance &amp; Billing
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Patient insurance claim status, billed charges, and billing workflow overview
                </Typography>
              </Box>
              <Button
                size="small"
                variant="contained"
                startIcon={<ReceiptLongIcon />}
                onClick={() => navigate('/billing')}
              >
                Open Billing &amp; Claims
              </Button>
            </Box>

            <Grid container spacing={2} mb={2.5}>
              <Grid item xs={12} sm={6} md={3}>
                <StatCard
                  title="Processed Claims"
                  value={stats?.statistics?.total_claims ?? 0}
                  subtitle="Generated billing statements"
                  icon={<ReceiptLongIcon />}
                  color="primary"
                  loading={loading}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <StatCard
                  title="Total Billed Charges"
                  value={stats?.statistics?.total_bill_amount != null ? `₹${Number(stats.statistics.total_bill_amount).toLocaleString()}` : '₹0'}
                  subtitle="Gross itemized hospital charges"
                  icon={<CalculateIcon />}
                  color="secondary"
                  loading={loading}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <StatCard
                  title="Approved Coverage"
                  value={stats?.statistics?.approved_amount != null ? `₹${Number(stats.statistics.approved_amount).toLocaleString()}` : '₹0'}
                  subtitle="Insurance covered payouts"
                  icon={<ShieldIcon />}
                  color="success"
                  loading={loading}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <StatCard
                  title="Patient Out-of-Pocket"
                  value={stats?.statistics?.patient_payable != null ? `₹${Number(stats.statistics.patient_payable).toLocaleString()}` : '₹0'}
                  subtitle="Patient payable balance"
                  icon={<PersonIcon />}
                  color="warning"
                  loading={loading}
                />
              </Grid>
            </Grid>

            {loading ? (
              <Box display="flex" justifyContent="center" py={3}>
                <CircularProgress size={28} />
              </Box>
            ) : recentClaims.length === 0 ? (
              <Box sx={{ py: 3, textAlign: 'center', bgcolor: 'action.hover', borderRadius: 1 }}>
                <ReceiptLongIcon sx={{ fontSize: 36, color: 'text.secondary', mb: 1, opacity: 0.6 }} />
                <Typography variant="body2" color="text.secondary" fontWeight="600">
                  No billing statements or insurance claims generated yet.
                </Typography>
              </Box>
            ) : (
              <TableContainer component={Paper} variant="outlined">
                <Table size="small">
                  <TableHead sx={{ bgcolor: 'action.hover' }}>
                    <TableRow>
                      <TableCell fontWeight="700">Claim ID</TableCell>
                      <TableCell fontWeight="700">Patient</TableCell>
                      <TableCell fontWeight="700">Insurance Provider</TableCell>
                      <TableCell fontWeight="700">Policy #</TableCell>
                      <TableCell fontWeight="700" align="right">Billed Amount</TableCell>
                      <TableCell fontWeight="700" align="right">Approved Payout</TableCell>
                      <TableCell fontWeight="700" align="right">Patient Payable</TableCell>
                      <TableCell fontWeight="700">Status</TableCell>
                      <TableCell fontWeight="700">Date</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {recentClaims.map((claim) => (
                      <TableRow key={claim.public_id} hover>
                        <TableCell fontWeight="600">#{claim.public_id?.substring(0, 8)}</TableCell>
                        <TableCell fontWeight="600">{claim.patient_name || 'Patient'}</TableCell>
                        <TableCell>{claim.insurance_provider || 'Self / Direct'}</TableCell>
                        <TableCell>{claim.policy_number || 'N/A'}</TableCell>
                        <TableCell align="right" fontWeight="600">
                          ₹{Number(claim.total_bill || 0).toLocaleString()}
                        </TableCell>
                        <TableCell align="right" sx={{ color: 'success.main', fontWeight: 600 }}>
                          ₹{Number(claim.approved_amount || 0).toLocaleString()}
                        </TableCell>
                        <TableCell align="right" sx={{ color: 'warning.main', fontWeight: 600 }}>
                          ₹{Number(claim.patient_payable || 0).toLocaleString()}
                        </TableCell>
                        <TableCell>
                          <Chip
                            label={claim.claim_status || 'PROCESSED'}
                            size="small"
                            color={claim.claim_status === 'APPROVED' ? 'success' : 'primary'}
                            variant="outlined"
                          />
                        </TableCell>
                        <TableCell sx={{ fontSize: '0.8rem', color: 'text.secondary' }}>
                          {claim.created_at ? new Date(claim.created_at).toLocaleDateString() : '—'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        {/* Quick Action Workspaces */}
        <Grid container spacing={2.5}>
          <Grid item xs={12} sm={4}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/patients')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <PeopleIcon color="primary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Patient Intake &amp; Directory
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Search registered patients, assign doctors, and manage demographic and insurance profiles.
              </Typography>
              <Button size="small" endIcon={<ArrowForwardIcon />}>Open Directory</Button>
            </Paper>
          </Grid>

          <Grid item xs={12} sm={4}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'secondary.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/appointments')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <EventIcon color="secondary" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Appointment Scheduling
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Schedule patient visits, assign attending doctors and nurses, and coordinate consultation schedules.
              </Typography>
              <Button size="small" color="secondary" endIcon={<ArrowForwardIcon />}>Manage Appointments</Button>
            </Paper>
          </Grid>

          <Grid item xs={12} sm={4}>
            <Paper
              variant="outlined"
              sx={{
                p: 2.5,
                cursor: 'pointer',
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'success.main', bgcolor: 'action.hover' }
              }}
              onClick={() => navigate('/billing')}
            >
              <Box display="flex" alignItems="center" gap={1.5} mb={1}>
                <ReceiptLongIcon color="success" fontSize="large" />
                <Typography variant="subtitle1" fontWeight="700">
                  Insurance &amp; Billing
                </Typography>
              </Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Review patient insurance policy details, itemize charges, and manage billing claims.
              </Typography>
              <Button size="small" color="success" endIcon={<ArrowForwardIcon />}>Open Billing</Button>
            </Paper>
          </Grid>
        </Grid>
      </Box>
    );
  }

  // Admin / General View
  const activeRoleOrder = ['ADMIN', 'DOCTOR', 'NURSE', 'RECEPTIONIST', 'PATIENT'];
  const roleMap = stats?.audit_summary?.events_by_role && typeof stats.audit_summary.events_by_role === 'object'
    ? stats.audit_summary.events_by_role
    : {};
  const roleChartData = activeRoleOrder
    .filter((rName) => Number(roleMap[rName] || 0) > 0)
    .map((rName) => ({ name: rName, value: Number(roleMap[rName]) }));

  return (
    <Box>
      {/* Header Banner */}
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Box>
          <Typography variant="h4" fontWeight="700">
            Hospital Admin Dashboard
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Hospital Operations &amp; Security Overview • Welcome, {user?.first_name} {user?.last_name}
          </Typography>
        </Box>
        <Button
          variant="contained"
          color="primary"
          startIcon={<PeopleIcon />}
          onClick={() => navigate('/patients')}
          size="large"
        >
          Patient Directory
        </Button>
      </Box>


      {/* Metric Cards Grid */}
      <Grid container spacing={2.5} mb={3}>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Total Registered Patients"
            value={stats?.statistics?.patient_count}
            subtitle="Active patient records"
            icon={<PeopleIcon />}
            color="primary"
            loading={loading}
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Active Doctors"
            value={stats?.statistics?.doctor_count}
            subtitle="Licensed medical staff"
            icon={<LocalHospitalIcon />}
            color="secondary"
            loading={loading}
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Today's Appointments"
            value={stats?.statistics?.today_appointments}
            subtitle="Scheduled for today"
            icon={<EventIcon />}
            color="warning"
            loading={loading}
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Scheduled Appointments"
            value={stats?.statistics?.upcoming_appointments}
            subtitle="Upcoming consultations"
            icon={<EventIcon />}
            color="info"
            loading={loading}
          />
        </Grid>
      </Grid>

      {/* ── Security Alert Panel (ADMIN only) ── */}
      {role === 'ADMIN' && (
        <>
          {alertsLoading && (
            <Card variant="outlined" sx={{ mb: 3 }}>
              <CardContent sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 2.5 }}>
                <CircularProgress size={24} />
                <Typography variant="body2" color="text.secondary">
                  Evaluating security anomaly detection and audit telemetry...
                </Typography>
              </CardContent>
            </Card>
          )}

          {alertsError && !alertsLoading && (
            <Alert severity="warning" sx={{ mb: 3, borderRadius: 2 }}>
              <AlertTitle>Security Monitoring Unavailable</AlertTitle>
              {alertsError}. Immutable Audit Trail logging remains active and operational.
            </Alert>
          )}

          {alerts !== null && !alertsLoading && (
            <Card
              variant="outlined"
              sx={{
                mb: 3,
                borderColor: alerts.total_alerts > 0 ? 'warning.main' : 'success.main',
                bgcolor: alerts.total_alerts > 0 ? 'warning.50' : 'success.50'
              }}
            >
              <CardContent>
                <Box display="flex" justifyContent="space-between" alignItems="center">
                  <Box display="flex" alignItems="center" gap={1}>
                    <WarningAmberIcon
                      color={alerts.total_alerts > 0 ? 'warning' : 'success'}
                    />
                    <Typography variant="h6" fontWeight="700">
                      Security Activity Alerts
                    </Typography>
                    <Chip
                      label={alerts.total_alerts === 0 ? 'No Active Alerts' : `${alerts.total_alerts} Active`}
                      color={alerts.total_alerts > 0 ? 'warning' : 'success'}
                      size="small"
                    />
                  </Box>
                  <IconButton
                    size="small"
                    onClick={() => setAlertsExpanded(prev => !prev)}
                    aria-label="toggle alerts"
                  >
                    {alertsExpanded ? <ExpandLessIcon /> : <ExpandMoreIcon />}
                  </IconButton>
                </Box>

                <Collapse in={alertsExpanded}>
                  <Divider sx={{ my: 1.5 }} />

                  {/* Summary row */}
                  <Box display="flex" gap={1.5} flexWrap="wrap" mb={2}>
                    <Chip size="small" label={`Active Break-Glass: ${alerts.summary?.emergency_break_glass ?? 0}`} color={(alerts.summary?.emergency_break_glass || 0) > 0 ? 'error' : 'default'} />
                    <Chip size="small" label={`Expired Break-Glass: ${alerts.summary?.expired_emergency_break_glass ?? 0}`} variant="outlined" />
                    <Chip size="small" label={`Failed Logins: ${alerts.summary?.repeated_failed_logins ?? 0}`} color={(alerts.summary?.repeated_failed_logins || 0) > 0 ? 'error' : 'default'} />
                    <Chip size="small" label={`Excessive Searches: ${alerts.summary?.excessive_searches ?? 0}`} color={(alerts.summary?.excessive_searches || 0) > 0 ? 'warning' : 'default'} />
                    <Chip size="small" label={`Off-Hours Logins: ${alerts.summary?.off_hours_logins ?? 0}`} color={(alerts.summary?.off_hours_logins || 0) > 0 ? 'info' : 'default'} />
                    <Chip size="small" label={`IsoForest Anomalies: ${alerts.summary?.isolation_forest_anomalies ?? 0}`} color={(alerts.summary?.isolation_forest_anomalies || 0) > 0 ? 'secondary' : 'default'} />
                    <Chip size="small" label={`High-Volume Access: ${alerts.summary?.large_downloads ?? 0}`} color={(alerts.summary?.large_downloads || 0) > 0 ? 'error' : 'default'} />
                    <Chip
                      size="small"
                      label={
                        alerts.ml_model?.model_trained
                          ? `ML Engine: Isolation Forest Trained (${alerts.ml_model?.sample_count} profiles, ${alerts.ml_model?.window_count ?? alerts.ml_model?.sample_count} windows, ${alerts.ml_model?.lookback_days ?? 30}d)`
                          : 'ML Engine: Insufficient Data (Rule Fallbacks Active)'
                      }
                      color={alerts.ml_model?.model_trained ? 'secondary' : 'warning'}
                      variant="outlined"
                    />
                  </Box>

                  <Tabs value={alertTab} onChange={(_, v) => setAlertTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
                    <Tab label={`Active (${alerts.alerts?.length ?? 0})`} />
                    <Tab label={`Acknowledged (${alerts.acknowledged_alerts?.length ?? 0})`} />
                    <Tab label={`Resolved (${alerts.resolved_alerts?.length ?? 0})`} />
                  </Tabs>

                  {(() => {
                    const currentList = alertTab === 0
                      ? (alerts.alerts || [])
                      : alertTab === 1
                        ? (alerts.acknowledged_alerts || [])
                        : (alerts.resolved_alerts || []);

                    if (currentList.length === 0) {
                      return (
                        <Alert severity={alertTab === 0 ? 'success' : 'info'} sx={{ borderRadius: 2 }}>
                          {alertTab === 0
                            ? 'No active security alerts requiring immediate attention.'
                            : alertTab === 1
                              ? 'No acknowledged alerts pending resolution.'
                              : 'No resolved security alerts recorded yet.'}
                        </Alert>
                      );
                    }

                    return (
                      <TableContainer component={Paper} variant="outlined">
                        <Table size="small">
                          <TableHead sx={{ bgcolor: 'action.hover' }}>
                            <TableRow>
                              <TableCell><strong>Severity</strong></TableCell>
                              <TableCell><strong>Type</strong></TableCell>
                              <TableCell><strong>User</strong></TableCell>
                              <TableCell><strong>Role</strong></TableCell>
                              <TableCell><strong>Summary</strong></TableCell>
                              <TableCell><strong>Event Time</strong></TableCell>
                              <TableCell><strong>Detection</strong></TableCell>
                              <TableCell align="right"><strong>Actions</strong></TableCell>
                            </TableRow>
                          </TableHead>
                          <TableBody>
                            {currentList.map((alert, idx) => (
                              <TableRow key={alert.public_id || idx} hover>
                                <TableCell>
                                  <Chip
                                    label={alert.severity}
                                    size="small"
                                    color={alert.severity === 'HIGH' ? 'error' : alert.severity === 'MEDIUM' ? 'warning' : 'info'}
                                  />
                                </TableCell>
                                <TableCell sx={{ fontSize: '0.75rem', fontFamily: 'monospace' }}>
                                  {alert.alert_type}
                                </TableCell>
                                <TableCell sx={{ fontSize: '0.8rem' }}>{alert.user_email}</TableCell>
                                <TableCell>
                                  <Chip label={alert.user_role} size="small" variant="outlined" />
                                </TableCell>
                                <TableCell sx={{ maxWidth: 260, fontSize: '0.8rem' }}>
                                  {alert.summary || alert.detail}
                                </TableCell>
                                <TableCell sx={{ fontSize: '0.75rem', whiteSpace: 'nowrap', color: 'text.secondary' }}>
                                  {alert.timestamp ? new Date(alert.timestamp).toLocaleString() : '—'}
                                </TableCell>
                                <TableCell>
                                  <Chip
                                    label={alert.detection_method === 'ISOLATION_FOREST' ? 'ML: IsoForest' : 'Rule'}
                                    size="small"
                                    color={alert.detection_method === 'ISOLATION_FOREST' ? 'secondary' : 'default'}
                                  />
                                </TableCell>
                                <TableCell align="right">
                                  <Box display="flex" gap={0.5} justifyContent="flex-end">
                                    <Button size="small" variant="outlined" onClick={() => setSelectedAlert(alert)}>
                                      Details
                                    </Button>
                                    {alert.public_id && alert.status === 'ACTIVE' && (
                                      <Button
                                        size="small"
                                        variant="contained"
                                        color="warning"
                                        disabled={alertActionLoading}
                                        onClick={() => handleAlertAction(alert.public_id, 'acknowledge')}
                                      >
                                        Ack
                                      </Button>
                                    )}
                                    {alert.public_id && alert.status !== 'RESOLVED' && (
                                      <Button
                                        size="small"
                                        variant="contained"
                                        color="success"
                                        disabled={alertActionLoading}
                                        onClick={() => handleAlertAction(alert.public_id, 'resolve')}
                                      >
                                        Resolve
                                      </Button>
                                    )}
                                  </Box>
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </TableContainer>
                    );
                  })()}

                  {alerts.expired_emergency_events?.length > 0 && (
                    <Box mt={2}>
                      <Typography variant="subtitle2" fontWeight="700" color="text.secondary" gutterBottom>
                        Historical / Expired Break-Glass Events ({alerts.expired_emergency_events.length})
                      </Typography>
                      <TableContainer component={Paper} variant="outlined">
                        <Table size="small">
                          <TableHead sx={{ bgcolor: 'action.hover' }}>
                            <TableRow>
                              <TableCell><strong>Status</strong></TableCell>
                              <TableCell><strong>User</strong></TableCell>
                              <TableCell><strong>Role</strong></TableCell>
                              <TableCell><strong>Summary</strong></TableCell>
                              <TableCell><strong>Event Time</strong></TableCell>
                              <TableCell align="right"><strong>Details</strong></TableCell>
                            </TableRow>
                          </TableHead>
                          <TableBody>
                            {alerts.expired_emergency_events.map((ev, idx) => (
                              <TableRow key={idx} hover>
                                <TableCell>
                                  <Chip label={ev.status || 'EXPIRED'} size="small" variant="outlined" />
                                </TableCell>
                                <TableCell sx={{ fontSize: '0.8rem' }}>{ev.user_email}</TableCell>
                                <TableCell>
                                  <Chip label={ev.user_role} size="small" variant="outlined" />
                                </TableCell>
                                <TableCell sx={{ fontSize: '0.8rem' }}>{ev.summary || ev.detail}</TableCell>
                                <TableCell sx={{ fontSize: '0.75rem', whiteSpace: 'nowrap', color: 'text.secondary' }}>
                                  {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '—'}
                                </TableCell>
                                <TableCell align="right">
                                  <Button size="small" variant="text" onClick={() => setSelectedAlert(ev)}>
                                    View Details
                                  </Button>
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </TableContainer>
                    </Box>
                  )}

                  {/* Limitation notice */}
                  {alerts.limitations?.length > 0 && (
                    <Alert severity="info" sx={{ mt: 1.5, borderRadius: 2, fontSize: '0.75rem' }}>
                      <AlertTitle sx={{ fontSize: '0.85rem' }}>Monitoring Scope & Limitations</AlertTitle>
                      {alerts.limitations.length === 1 ? (
                        alerts.limitations[0]
                      ) : (
                        <ul style={{ margin: 0, paddingLeft: 18 }}>
                          {alerts.limitations.map((lim, idx) => (
                            <li key={idx} style={{ marginBottom: 4 }}>{lim}</li>
                          ))}
                        </ul>
                      )}
                    </Alert>
                  )}

                  <Typography variant="caption" color="text.secondary" display="block" mt={1}>
                    Generated at: {alerts.generated_at ? new Date(alerts.generated_at).toLocaleString() : '—'}
                  </Typography>
                </Collapse>
              </CardContent>
            </Card>
          )}
        </>
      )}

      {/* Primary Analytics Chart: System Access Events by Active Role */}
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <Card variant="outlined" sx={{ p: 2.5 }}>
            <Typography variant="h6" fontWeight="700" gutterBottom>
              System Access Events by Active Role
            </Typography>
            <Typography variant="caption" color="text.secondary" display="block" mb={2}>
              Audit activity across active hospital roles (ADMIN, DOCTOR, NURSE, RECEPTIONIST, PATIENT). Historical retired-role records remain preserved in the Audit Trail.
            </Typography>
            <Box height={300} display="flex" flexDirection="column" justifyContent="center">
              {loading ? (
                <Box display="flex" justifyContent="center" alignItems="center" height="100%">
                  <CircularProgress size={32} />
                </Box>
              ) : roleChartData.length === 0 ? (
                <Box
                  display="flex"
                  flexDirection="column"
                  alignItems="center"
                  justifyContent="center"
                  height="100%"
                  bgcolor="action.hover"
                  borderRadius={1}
                  p={2}
                >
                  <PeopleIcon sx={{ fontSize: 40, color: 'text.secondary', mb: 1, opacity: 0.6 }} />
                  <Typography variant="body2" color="text.secondary" fontWeight="600">
                    No role-based access events recorded
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    Audit telemetry will display here as active system roles access resources.
                  </Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={roleChartData} margin={{ top: 10, right: 24, left: 8, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="name" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="value" name="Audit Events" fill="#0284c7" radius={[4, 4, 0, 0]} maxBarSize={64} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </Box>
          </Card>
        </Grid>
      </Grid>

      <Dialog open={Boolean(selectedAlert)} onClose={() => setSelectedAlert(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Security Alert Details</DialogTitle>
        <DialogContent dividers>
          {selectedAlert && (
            <Box display="flex" flexDirection="column" gap={1.5}>
              <Box display="flex" gap={1} alignItems="center" flexWrap="wrap">
                <Chip label={selectedAlert.severity} size="small" color={selectedAlert.severity === 'HIGH' ? 'error' : selectedAlert.severity === 'MEDIUM' ? 'warning' : 'info'} />
                <Chip label={selectedAlert.alert_type} size="small" variant="outlined" />
                {selectedAlert.status && <Chip label={selectedAlert.status} size="small" variant="outlined" />}
              </Box>
              <Typography variant="body2"><strong>User:</strong> {selectedAlert.user_email} ({selectedAlert.user_role})</Typography>
              <Typography variant="body2"><strong>Timestamp:</strong> {selectedAlert.timestamp ? new Date(selectedAlert.timestamp).toLocaleString() : '—'}</Typography>
              {selectedAlert.acknowledged_by && (
                <Typography variant="body2">
                  <strong>Acknowledged By:</strong> {selectedAlert.acknowledged_by} ({selectedAlert.acknowledged_at ? new Date(selectedAlert.acknowledged_at).toLocaleString() : '—'})
                </Typography>
              )}
              {selectedAlert.resolved_by && (
                <Typography variant="body2">
                  <strong>Resolved By:</strong> {selectedAlert.resolved_by} ({selectedAlert.resolved_at ? new Date(selectedAlert.resolved_at).toLocaleString() : '—'})
                </Typography>
              )}
              {selectedAlert.anomaly_score !== null && selectedAlert.anomaly_score !== undefined && (
                <Typography variant="body2">
                  <strong>Anomaly Score:</strong> {selectedAlert.anomaly_score} (statistical isolation indicator, not a probability of malicious activity)
                </Typography>
              )}
              <Divider />
              <Typography variant="body2">{selectedAlert.detail}</Typography>
              {selectedAlert.recommendation && (
                <Alert severity="info" sx={{ mt: 1 }}>
                  <strong>Recommendation:</strong> {selectedAlert.recommendation}
                </Alert>
              )}
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          {selectedAlert?.public_id && selectedAlert?.status === 'ACTIVE' && (
            <Button
              color="warning"
              variant="outlined"
              disabled={alertActionLoading}
              onClick={() => handleAlertAction(selectedAlert.public_id, 'acknowledge')}
            >
              Acknowledge
            </Button>
          )}
          {selectedAlert?.public_id && selectedAlert?.status && selectedAlert?.status !== 'RESOLVED' && (
            <Button
              color="success"
              variant="contained"
              disabled={alertActionLoading}
              onClick={() => handleAlertAction(selectedAlert.public_id, 'resolve')}
            >
              Resolve
            </Button>
          )}
          <Button onClick={() => setSelectedAlert(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};
