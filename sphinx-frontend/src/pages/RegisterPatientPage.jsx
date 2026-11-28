import React, { useState } from 'react';
import { Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  TextField, Button, Alert, Box, Typography, CircularProgress,
  IconButton, InputAdornment, Link, Paper, Grid, MenuItem, Checkbox,
  FormControlLabel
} from '@mui/material';
import PersonAddIcon from '@mui/icons-material/PersonAdd';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import api from '../services/api';

const GENDER_OPTIONS = ['Male', 'Female', 'Other', 'Prefer not to say'];

export const RegisterPatientPage = () => {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    firstName: '',
    lastName: '',
    email: '',
    password: '',
    confirmPassword: '',
    dob: '',
    gender: '',
    phone: '',
    address: '',
    termsAgreed: false,
  });

  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState('');

  const handleChange = (field) => (e) => {
    const value = field === 'termsAgreed' ? e.target.checked : e.target.value;
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError('');

    // Validation
    if (!formData.firstName.trim() || !formData.lastName.trim()) {
      setError('Please provide your first and last name.');
      return;
    }

    if (!formData.email.trim()) {
      setError('Please provide a valid email address.');
      return;
    }

    if (formData.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    if (formData.password !== formData.confirmPassword) {
      setError('Passwords do not match. Please verify and try again.');
      return;
    }

    if (!formData.termsAgreed) {
      setError('Please acknowledge the healthcare data encryption notice before proceeding.');
      return;
    }

    setLoading(true);

    try {
      const payload = {
        first_name: formData.firstName.trim(),
        last_name: formData.lastName.trim(),
        email: formData.email.trim().toLowerCase(),
        password: formData.password,
        dob: formData.dob || null,
        gender: formData.gender || null,
        phone: formData.phone.trim() || null,
        address: formData.address.trim() || null,
      };

      const res = await api.post('/auth/register-patient', payload);
      if (res.data?.status === 'success') {
        setSuccess(true);
      } else {
        setError(res.data?.message || 'Patient registration could not be completed.');
      }
    } catch (err) {
      if (err.response?.status === 429) {
        setError(err.response.data?.message || 'Too many registration requests. Please wait a few moments.');
      } else if (err.response?.status === 400) {
        setError(err.response.data?.message || 'Invalid registration details provided.');
      } else if (!err.response) {
        setError('Network error. Unable to connect to healthcare server.');
      } else {
        setError(err.response.data?.message || 'Registration failed. An account with this email may already exist.');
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
          Create Patient Account
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Register for secure access to your clinical coordination records.
        </Typography>
      </Box>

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
            borderColor: 'primary.light',
            bgcolor: 'action.hover',
          }}
        >
          <CheckCircleOutlineIcon color="primary" sx={{ fontSize: 48, mb: 1.5 }} />
          <Typography variant="subtitle1" fontWeight="700" gutterBottom>
            Registration Completed Successfully
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3, lineHeight: 1.6 }}>
            Your patient account has been created with end-to-end cryptographic protection. You may now sign in using your registered credentials.
          </Typography>
          <Button
            component={RouterLink}
            to="/login"
            variant="contained"
            fullWidth
            sx={{ py: 1.3, textTransform: 'none', fontWeight: 700, borderRadius: 2 }}
          >
            Proceed to sign in
          </Button>
        </Paper>
      ) : (
        <Box component="form" onSubmit={handleSubmit} noValidate sx={{ width: '100%' }}>
          <Grid container spacing={1.5}>
            <Grid item xs={12} sm={6}>
              <TextField
                id="first-name"
                label="First Name"
                fullWidth
                required
                value={formData.firstName}
                onChange={handleChange('firstName')}
                disabled={loading}
                inputProps={{ 'aria-label': 'First Name' }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                id="last-name"
                label="Last Name"
                fullWidth
                required
                value={formData.lastName}
                onChange={handleChange('lastName')}
                disabled={loading}
                inputProps={{ 'aria-label': 'Last Name' }}
              />
            </Grid>

            <Grid item xs={12}>
              <TextField
                id="patient-email"
                label="Email Address"
                type="email"
                fullWidth
                required
                value={formData.email}
                onChange={handleChange('email')}
                disabled={loading}
                autoComplete="email"
                inputProps={{ 'aria-label': 'Email Address' }}
              />
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                id="patient-password"
                label="Password"
                type={showPassword ? 'text' : 'password'}
                fullWidth
                required
                value={formData.password}
                onChange={handleChange('password')}
                disabled={loading}
                helperText="Minimum 8 characters"
                InputProps={{
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton
                        aria-label={showPassword ? 'Hide password' : 'Show password'}
                        onClick={() => setShowPassword((p) => !p)}
                        edge="end"
                        size="small"
                      >
                        {showPassword ? <VisibilityOff /> : <Visibility />}
                      </IconButton>
                    </InputAdornment>
                  ),
                }}
                inputProps={{ 'aria-label': 'Password' }}
              />
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                id="confirm-password"
                label="Confirm Password"
                type={showPassword ? 'text' : 'password'}
                fullWidth
                required
                value={formData.confirmPassword}
                onChange={handleChange('confirmPassword')}
                disabled={loading}
                inputProps={{ 'aria-label': 'Confirm Password' }}
              />
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                id="dob"
                label="Date of Birth"
                type="date"
                fullWidth
                value={formData.dob}
                onChange={handleChange('dob')}
                disabled={loading}
                InputLabelProps={{ shrink: true }}
                inputProps={{ 'aria-label': 'Date of Birth' }}
              />
            </Grid>

            <Grid item xs={12} sm={6}>
              <TextField
                id="gender"
                select
                label="Gender"
                fullWidth
                value={formData.gender}
                onChange={handleChange('gender')}
                disabled={loading}
                inputProps={{ 'aria-label': 'Gender' }}
              >
                {GENDER_OPTIONS.map((g) => (
                  <MenuItem key={g} value={g}>
                    {g}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>

            <Grid item xs={12}>
              <TextField
                id="phone"
                label="Phone Number"
                fullWidth
                value={formData.phone}
                onChange={handleChange('phone')}
                disabled={loading}
                inputProps={{ 'aria-label': 'Phone Number' }}
              />
            </Grid>

            <Grid item xs={12}>
              <TextField
                id="address"
                label="Residential Address"
                fullWidth
                multiline
                rows={2}
                value={formData.address}
                onChange={handleChange('address')}
                disabled={loading}
                inputProps={{ 'aria-label': 'Residential Address' }}
              />
            </Grid>

            <Grid item xs={12}>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={formData.termsAgreed}
                    onChange={handleChange('termsAgreed')}
                    color="primary"
                    disabled={loading}
                  />
                }
                label={
                  <Typography variant="caption" color="text.secondary">
                    I acknowledge that this healthcare platform stores encrypted demographic records for clinical coordination.
                  </Typography>
                }
              />
            </Grid>
          </Grid>

          <Button
            type="submit"
            fullWidth
            variant="contained"
            size="large"
            disabled={loading}
            startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <PersonAddIcon />}
            sx={{
              mt: 2.5,
              mb: 2.5,
              py: 1.4,
              fontWeight: 700,
              textTransform: 'none',
              fontSize: '1rem',
              borderRadius: 2,
              boxShadow: '0 4px 14px rgba(2, 132, 199, 0.35)',
            }}
          >
            {loading ? 'Creating account...' : 'Create patient account'}
          </Button>

          <Box textAlign="center">
            <Typography variant="body2" color="text.secondary" sx={{ display: 'inline', mr: 0.5 }}>
              Already registered?
            </Typography>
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
