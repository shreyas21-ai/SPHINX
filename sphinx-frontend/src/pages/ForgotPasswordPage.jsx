import React, { useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  TextField, Button, Alert, Box, Typography, CircularProgress,
  Link, Paper
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import MailOutlineIcon from '@mui/icons-material/MailOutline';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import api from '../services/api';

export const ForgotPasswordPage = () => {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError('');
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setError('Please enter your registered email address.');
      return;
    }

    setLoading(true);

    try {
      await api.post('/auth/forgot-password', { email: trimmedEmail });
      setSubmitted(true);
    } catch (err) {
      if (err.response?.status === 429) {
        setError(err.response.data?.message || 'Too many password reset requests. Please wait a few minutes.');
      } else if (!err.response) {
        setError('Network error. Unable to contact healthcare server.');
      } else if (err.response?.status >= 500) {
        setError(err.response.data?.message || 'Failed to deliver password reset email. Please contact support or try again later.');
      } else {
        setError(err.response.data?.message || 'Unable to process password reset request.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box sx={{ width: '100%' }}>
      {/* Page Heading */}
      <Box sx={{ mb: 3, textAlign: 'center' }}>
        <Typography variant="h5" fontWeight="700" color="text.primary" gutterBottom>
          Reset your password
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Enter your registered email address and we will dispatch a secure, single-use password recovery link.
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2, borderRadius: 2 }} role="alert">
          {error}
        </Alert>
      )}

      {submitted ? (
        <Paper
          variant="outlined"
          sx={{
            p: 3,
            borderRadius: 2,
            textAlign: 'center',
            borderColor: 'primary.light',
            bgcolor: 'action.hover',
          }}
        >
          <CheckCircleOutlineIcon color="primary" sx={{ fontSize: 48, mb: 1.5 }} />
          <Typography variant="subtitle1" fontWeight="700" gutterBottom>
            Recovery Link Dispatched
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2, lineHeight: 1.6 }}>
            If an account is associated with <strong>{email}</strong>, a secure reset link valid for 20 minutes has been sent. Please check your inbox and spam folder.
          </Typography>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 3, fontStyle: 'italic' }}>
            Note: In local development mode without an external SMTP gateway, outgoing reset tokens are spooled securely to <code>instance/dev_emails.log</code>.
          </Typography>
          <Button
            component={RouterLink}
            to="/login"
            variant="contained"
            fullWidth
            startIcon={<ArrowBackIcon />}
            sx={{ py: 1.2, textTransform: 'none', fontWeight: 600, borderRadius: 2 }}
          >
            Return to sign in
          </Button>
        </Paper>
      ) : (
        <Box component="form" onSubmit={handleSubmit} noValidate sx={{ width: '100%' }}>
          <TextField
            id="recovery-email"
            label="Registered Email Address"
            type="email"
            fullWidth
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            margin="normal"
            autoComplete="email"
            disabled={loading}
            inputProps={{
              'aria-label': 'Registered email address for password recovery',
            }}
            sx={{ mb: 2.5 }}
          />

          <Button
            type="submit"
            fullWidth
            variant="contained"
            size="large"
            disabled={loading}
            startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <MailOutlineIcon />}
            sx={{
              py: 1.4,
              fontWeight: 700,
              textTransform: 'none',
              fontSize: '1rem',
              borderRadius: 2,
              boxShadow: '0 4px 14px rgba(2, 132, 199, 0.35)',
              mb: 2.5,
            }}
          >
            {loading ? 'Dispatching link...' : 'Send reset instructions'}
          </Button>

          <Box textAlign="center">
            <Link
              component={RouterLink}
              to="/login"
              variant="body2"
              color="primary"
              underline="hover"
              sx={{ fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: 0.5 }}
            >
              <ArrowBackIcon sx={{ fontSize: 16 }} />
              Back to sign in
            </Link>
          </Box>
        </Box>
      )}
    </Box>
  );
};
