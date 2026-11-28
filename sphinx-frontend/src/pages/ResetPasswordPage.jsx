import React, { useState } from 'react';
import { useSearchParams, Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  TextField, Button, Alert, Box, Typography, CircularProgress,
  IconButton, InputAdornment, Link, Paper
} from '@mui/material';
import LockResetIcon from '@mui/icons-material/LockReset';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import api from '../services/api';

export const ResetPasswordPage = () => {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';
  const navigate = useNavigate();

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState('');

  const handleTogglePasswordVisibility = () => {
    setShowPassword((prev) => !prev);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError('');

    if (!token) {
      setError('Missing password reset token. Please open the link sent to your email.');
      return;
    }

    if (newPassword.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match. Please re-enter identical passwords.');
      return;
    }

    setLoading(true);

    try {
      const response = await api.post('/auth/reset-password', {
        token: token.trim(),
        new_password: newPassword,
      });

      if (response.data?.status === 'success') {
        setSuccess(true);
      } else {
        setError(response.data?.message || 'Password reset could not be completed.');
      }
    } catch (err) {
      if (!err.response) {
        setError('Network error. Unable to reach the healthcare server.');
      } else {
        setError(err.response.data?.message || 'Invalid or expired password reset token.');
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
          Create new password
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Choose a strong password with at least 8 characters for your SPHINX account.
        </Typography>
      </Box>

      {/* Missing token alert */}
      {!token && !success && (
        <Alert severity="warning" sx={{ mb: 2, borderRadius: 2 }}>
          No password reset token was detected in your link. If you requested a reset, please click the link in your email.
        </Alert>
      )}

      {error && (
        <Alert severity="error" sx={{ mb: 2, borderRadius: 2 }} role="alert">
          {error}
        </Alert>
      )}

      {success ? (
        <Paper
          variant="outlined"
          sx={{
            p: 3,
            borderRadius: 2,
            textAlign: 'center',
            borderColor: 'success.light',
            bgcolor: 'action.hover',
          }}
        >
          <CheckCircleOutlineIcon color="success" sx={{ fontSize: 48, mb: 1.5 }} />
          <Typography variant="subtitle1" fontWeight="700" gutterBottom>
            Password Reset Successful
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Your account password has been updated securely. You can now sign in using your new credentials.
          </Typography>
          <Button
            component={RouterLink}
            to="/login"
            variant="contained"
            fullWidth
            sx={{ py: 1.2, textTransform: 'none', fontWeight: 600, borderRadius: 2 }}
          >
            Sign in now
          </Button>
        </Paper>
      ) : (
        <Box component="form" onSubmit={handleSubmit} noValidate sx={{ width: '100%' }}>
          <TextField
            id="new-password"
            label="New Password"
            type={showPassword ? 'text' : 'password'}
            fullWidth
            required
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            margin="normal"
            autoComplete="new-password"
            disabled={loading || !token}
            helperText="Minimum 8 characters"
            InputProps={{
              endAdornment: (
                <InputAdornment position="end">
                  <IconButton
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={handleTogglePasswordVisibility}
                    edge="end"
                    size="small"
                  >
                    {showPassword ? <VisibilityOff /> : <Visibility />}
                  </IconButton>
                </InputAdornment>
              ),
            }}
            inputProps={{
              'aria-label': 'New password',
            }}
            sx={{ mb: 2 }}
          />

          <TextField
            id="confirm-password"
            label="Confirm New Password"
            type={showPassword ? 'text' : 'password'}
            fullWidth
            required
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            margin="normal"
            autoComplete="new-password"
            disabled={loading || !token}
            inputProps={{
              'aria-label': 'Confirm new password',
            }}
            sx={{ mb: 2.5 }}
          />

          <Button
            type="submit"
            fullWidth
            variant="contained"
            size="large"
            disabled={loading || !token}
            startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <LockResetIcon />}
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
            {loading ? 'Updating password...' : 'Update Password'}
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
