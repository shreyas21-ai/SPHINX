import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, Typography, Grid, Chip, CircularProgress,
  Alert, Button, Tabs, Tab, Avatar, IconButton, Tooltip
} from '@mui/material';
import NotificationsIcon from '@mui/icons-material/Notifications';
import EventIcon from '@mui/icons-material/Event';
import DescriptionIcon from '@mui/icons-material/Description';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import RefreshIcon from '@mui/icons-material/Refresh';
import DoneAllIcon from '@mui/icons-material/DoneAll';
import api from '../services/api';

const formatIstTimestamp = (isoStr) => {
  if (!isoStr) return 'Recent';
  try {
    return `${new Date(isoStr).toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      dateStyle: 'medium',
      timeStyle: 'short',
    })} IST`;
  } catch {
    return 'Recent';
  }
};

export const PatientNotificationsPage = () => {
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState(0); // 0: All, 1: Appointments, 2: Health Records

  const fetchNotifications = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/auth/my-notifications');
      if (res.data?.status === 'success') {
        setNotifications(res.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Unable to load notifications.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications();
  }, []);

  const markAllAsRead = async () => {
    const unreadIds = notifications.filter((n) => !n.is_read).map((n) => n.id);
    if (unreadIds.length === 0) return;

    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    try {
      await api.post('/auth/my-notifications/read', { notification_ids: unreadIds });
    } catch {
      setError('Failed to update notification read status.');
      fetchNotifications();
    }
  };

  const toggleRead = async (notif) => {
    const nextRead = !notif.is_read;
    setNotifications((prev) =>
      prev.map((n) => (n.id === notif.id ? { ...n, is_read: nextRead } : n))
    );
    try {
      if (nextRead) {
        await api.post('/auth/my-notifications/read', { notification_id: notif.id });
      } else {
        await api.post('/auth/my-notifications/unread', { notification_id: notif.id });
      }
    } catch {
      setError('Failed to update notification status.');
      fetchNotifications();
    }
  };

  const filteredNotifications = notifications.filter((notif) => {
    if (activeTab === 1) return notif.category === 'APPOINTMENT';
    if (activeTab === 2) return notif.category === 'CLINICAL';
    return true;
  });

  const getCategoryLabel = (category) => {
    switch (category) {
      case 'APPOINTMENT':
        return 'Appointments';
      case 'CLINICAL':
        return 'Health Records';
      default:
        return 'Updates';
    }
  };

  const getCategoryIcon = (category) => {
    switch (category) {
      case 'APPOINTMENT':
        return <EventIcon />;
      case 'CLINICAL':
        return <DescriptionIcon />;
      default:
        return <NotificationsIcon />;
    }
  };

  const getCategoryColor = (category) => {
    switch (category) {
      case 'APPOINTMENT':
        return 'secondary.main';
      case 'CLINICAL':
        return 'primary.main';
      default:
        return 'primary.main';
    }
  };

  const hasUnread = notifications.some((n) => !n.is_read);

  return (
    <Box sx={{ maxWidth: 1000, mx: 'auto', py: 2 }}>
      {/* Header */}
      <Box sx={{ mb: 3, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
        <Box>
          <Box display="flex" alignItems="center" gap={1.5}>
            <NotificationsIcon color="primary" sx={{ fontSize: 32 }} />
            <Typography variant="h4" fontWeight="700" color="text.primary">
              Notifications
            </Typography>
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            Recent updates about your appointments and health records.
          </Typography>
        </Box>

        <Box display="flex" gap={1}>
          {hasUnread && (
            <Button
              variant="outlined"
              size="small"
              startIcon={<DoneAllIcon />}
              onClick={markAllAsRead}
              sx={{ textTransform: 'none', fontWeight: 600 }}
            >
              Mark all as read
            </Button>
          )}
          <Button
            variant="outlined"
            size="small"
            startIcon={<RefreshIcon />}
            onClick={fetchNotifications}
            disabled={loading}
            sx={{ textTransform: 'none', fontWeight: 600 }}
          >
            Refresh
          </Button>
        </Box>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3, borderRadius: 2 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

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
          <Tab label={`All (${notifications.length})`} sx={{ textTransform: 'none', fontWeight: 600 }} />
          <Tab
            label={`Appointments (${notifications.filter((n) => n.category === 'APPOINTMENT').length})`}
            sx={{ textTransform: 'none', fontWeight: 600 }}
          />
          <Tab
            label={`Health Records (${notifications.filter((n) => n.category === 'CLINICAL').length})`}
            sx={{ textTransform: 'none', fontWeight: 600 }}
          />
        </Tabs>
      </Box>

      {loading ? (
        <Box display="flex" flexDirection="column" alignItems="center" justifyContent="center" py={8}>
          <CircularProgress color="primary" sx={{ mb: 2 }} />
          <Typography variant="body2" color="text.secondary">
            Loading your notifications...
          </Typography>
        </Box>
      ) : filteredNotifications.length === 0 ? (
        <Card variant="outlined" sx={{ p: 6, textAlign: 'center', borderRadius: 3 }}>
          <NotificationsIcon sx={{ fontSize: 56, color: 'text.secondary', opacity: 0.5, mb: 1.5 }} />
          <Typography variant="h6" fontWeight="700" color="text.primary" gutterBottom>
            No notifications
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 460, mx: 'auto' }}>
            Updates regarding your appointments and health records will appear here.
          </Typography>
        </Card>
      ) : (
        <Grid container spacing={2}>
          {filteredNotifications.map((notif) => {
            const isRead = Boolean(notif.is_read);
            return (
              <Grid item xs={12} key={notif.id}>
                <Card
                  variant="outlined"
                  sx={{
                    borderRadius: 2.5,
                    p: 2.5,
                    opacity: isRead ? 0.75 : 1,
                    borderLeft: isRead ? '1px solid' : '4px solid',
                    borderLeftColor: isRead ? 'divider' : 'primary.main',
                  }}
                >
                  <Box display="flex" justifyContent="space-between" alignItems="flex-start" gap={2} flexWrap="wrap">
                    <Box display="flex" alignItems="flex-start" gap={2} sx={{ flex: 1 }}>
                      <Avatar sx={{ bgcolor: getCategoryColor(notif.category), width: 42, height: 42, mt: 0.5 }}>
                        {getCategoryIcon(notif.category)}
                      </Avatar>
                      <Box>
                        <Box display="flex" alignItems="center" gap={1} flexWrap="wrap" mb={0.5}>
                          <Typography variant="subtitle1" fontWeight={isRead ? 600 : 700} color="text.primary">
                            {notif.title}
                          </Typography>
                          <Chip
                            label={getCategoryLabel(notif.category)}
                            size="small"
                            variant="outlined"
                            sx={{ fontWeight: 600, fontSize: '0.7rem' }}
                          />
                          {!isRead && (
                            <Chip
                              label="Unread"
                              size="small"
                              color="primary"
                              sx={{ fontWeight: 700, height: 20, fontSize: '0.65rem' }}
                            />
                          )}
                        </Box>
                        <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.6 }}>
                          {notif.message}
                        </Typography>
                        <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 1 }}>
                          {formatIstTimestamp(notif.timestamp)}
                        </Typography>
                      </Box>
                    </Box>

                    <Box display="flex" alignItems="center" gap={1}>
                      {notif.link && (
                        <Button
                          variant="text"
                          size="small"
                          endIcon={<ArrowForwardIcon />}
                          onClick={() => navigate(notif.link)}
                          sx={{ textTransform: 'none', fontWeight: 600, whiteSpace: 'nowrap' }}
                        >
                          View
                        </Button>
                      )}
                      <Tooltip title={isRead ? 'Mark as unread' : 'Mark as read'}>
                        <IconButton size="small" onClick={() => toggleRead(notif)}>
                          <CheckCircleOutlineIcon color={isRead ? 'action' : 'primary'} fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </Box>
                  </Box>
                </Card>
              </Grid>
            );
          })}
        </Grid>
      )}
    </Box>
  );
};
