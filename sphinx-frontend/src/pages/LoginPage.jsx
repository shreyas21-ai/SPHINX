import React, { useState } from 'react';
import { useNavigate, Link as RouterLink } from 'react-router-dom';
import {
  TextField, Button, Alert, Box, Typography, CircularProgress,
  IconButton, InputAdornment, Link, Paper
} from '@mui/material';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import SecurityIcon from '@mui/icons-material/Security';
import PersonAddOutlinedIcon from '@mui/icons-material/PersonAddOutlined';
import { useAuth } from '../contexts/AuthContext';

export const LoginPage = () => {
  const navigate = useNavigate();
  const { login } = useAuth();

  // Initial fields are intentionally empty per professional healthcare security standards
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleTogglePasswordVisibility = () => {
    setShowPassword((prev) => !prev);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError('');

    // Basic frontend format validation
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setError('Please enter your work or registered email address.');
      return;
    }
    if (!password) {
      setError('Please enter your password.');
      return;
    }

    setLoading(true);

    try {
      const userData = await login(trimmedEmail, password);
      // Navigate to permitted role-specific landing page
      const userRole = userData?.role;
      if (userRole === 'PATIENT') {
        navigate('/patient-portal');
      } else if (['ADMIN', 'DOCTOR', 'NURSE', 'RECEPTIONIST'].includes(userRole)) {
        navigate('/dashboard');
      } else {
        navigate('/dashboard');
      }
    } catch (err) {
      // Differentiate between network/server errors and invalid credentials
      if (!err.response) {
        setError('Unable to reach the healthcare server. Please check your network connection or try again shortly.');
      } else if (err.response.status === 429) {
        setError(err.response.data?.message || 'Too many login attempts. Please wait a few moments before trying again.');
      } else if (err.response.status === 401) {
        setError(err.response.data?.message || 'Invalid email or password.');
      } else {
        setError(err.response.data?.message || 'An unexpected error occurred during authentication. Please try again.');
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
          Welcome back
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Sign in to your secure healthcare account.
        </Typography>
      </Box>

      {/* Error Alert */}
      {error && (
        <Alert severity="error" sx={{ mb: 2, borderRadius: 2 }} role="alert">
          {error}
        </Alert>
      )}

      {/* Login Form */}
      <Box component="form" onSubmit={handleSubmit} noValidate sx={{ width: '100%' }}>
        <TextField
          id="work-email"
          label="Work or Registered Email"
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
            'aria-label': 'Work or registered email address',
          }}
          sx={{ mb: 2 }}
        />

        <TextField
          id="password"
          label="Password"
          type={showPassword ? 'text' : 'password'}
          fullWidth
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          margin="normal"
          autoComplete="current-password"
          disabled={loading}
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
            'aria-label': 'Password',
          }}
          sx={{ mb: 1 }}
        />

        {/* Forgot Password Link */}
        <Box display="flex" justifyContent="flex-end" sx={{ mb: 2 }}>
          <Link
            component={RouterLink}
            to="/forgot-password"
            variant="body2"
            color="primary"
            underline="hover"
            sx={{ fontWeight: 600 }}
          >
            Forgot password?
          </Link>
        </Box>

        {/* Primary Submit Button */}
        <Button
          type="submit"
          fullWidth
          variant="contained"
          size="large"
          disabled={loading}
          startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <LockOutlinedIcon />}
          sx={{
            py: 1.4,
            fontWeight: 700,
            letterSpacing: '0.3px',
            textTransform: 'none',
            fontSize: '1rem',
            borderRadius: 2,
            boxShadow: '0 4px 14px rgba(2, 132, 199, 0.35)',
            '&:hover': {
              boxShadow: '0 6px 20px rgba(2, 132, 199, 0.45)',
            },
          }}
        >
          {loading ? 'Signing in securely...' : 'Sign in securely'}
        </Button>

        {/* Discreet Authorized Personnel Notice */}
        <Box
          display="flex"
          alignItems="center"
          justifyContent="center"
          gap={0.8}
          sx={{ mt: 3, mb: 2, opacity: 0.85 }}
        >
          <SecurityIcon sx={{ fontSize: 16, color: 'text.secondary' }} />
          <Typography variant="caption" color="text.secondary" align="center">
            Protected access for authorized healthcare personnel.
          </Typography>
        </Box>

        {/* Public Patient Registration Link */}
        <Paper
          variant="outlined"
          sx={{
            p: 1.5,
            mt: 2,
            borderRadius: 2,
            textAlign: 'center',
            bgcolor: 'action.hover',
            borderColor: 'divider',
          }}
        >
          <Typography variant="body2" color="text.secondary" sx={{ display: 'inline', mr: 0.5 }}>
            New patient?
          </Typography>
          <Link
            component={RouterLink}
            to="/register-patient"
            variant="body2"
            color="primary"
            underline="hover"
            sx={{ fontWeight: 700, display: 'inline-flex', alignItems: 'center', gap: 0.5 }}
          >
            <PersonAddOutlinedIcon sx={{ fontSize: 16 }} />
            Create patient account
          </Link>
        </Paper>
      </Box>
    </Box>
  );
};
