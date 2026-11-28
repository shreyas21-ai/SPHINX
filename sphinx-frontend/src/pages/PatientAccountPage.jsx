import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, Grid, TextField, Button,
  Avatar, Divider, Alert, CircularProgress, IconButton, InputAdornment
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import LockResetIcon from '@mui/icons-material/LockReset';
import KeyIcon from '@mui/icons-material/Key';
import EditIcon from '@mui/icons-material/Edit';
import SaveIcon from '@mui/icons-material/Save';
import CancelIcon from '@mui/icons-material/Cancel';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import { useAuth } from '../contexts/AuthContext';
import api from '../services/api';

export const PatientAccountPage = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [loadingProfile, setLoadingProfile] = useState(true);
  const [profileData, setProfileData] = useState(null);

  const [isEditingContact, setIsEditingContact] = useState(false);
  const [phone, setPhone] = useState('');
  const [address, setAddress] = useState('');
  const [contactSaving, setContactSaving] = useState(false);
  const [contactMessage, setContactMessage] = useState({ type: '', text: '' });

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [passwordLoading, setPasswordLoading] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState({ type: '', text: '' });

  const fetchMyProfile = async () => {
    try {
      setLoadingProfile(true);
      const res = await api.get('/auth/me');
      if (res.data?.status === 'success') {
        const data = res.data.data;
        setProfileData(data);
        const p = data.patient_profile;
        if (p) {
          setPhone(p.phone || '');
          setAddress(p.address || '');
        }
      }
    } catch (err) {
      setContactMessage({
        type: 'error',
        text: err.response?.data?.message || 'Unable to retrieve your patient profile.'
      });
    } finally {
      setLoadingProfile(false);
    }
  };

  useEffect(() => {
    fetchMyProfile();
  }, []);

  const handleSaveContact = async (e) => {
    e.preventDefault();
    setContactMessage({ type: '', text: '' });

    const trimmedPhone = phone.trim();
    const trimmedAddress = address.trim();
    if (!trimmedPhone) {
      setContactMessage({ type: 'error', text: 'Please enter a valid phone number.' });
      return;
    }

    setContactSaving(true);
    try {
      const res = await api.put('/auth/my-profile', {
        phone: trimmedPhone,
        address: trimmedAddress,
      });
      if (res.data?.status === 'success') {
        setContactMessage({ type: 'success', text: 'Contact information updated successfully.' });
        setIsEditingContact(false);
        fetchMyProfile();
      }
    } catch (err) {
      setContactMessage({
        type: 'error',
        text: err.response?.data?.message || 'Failed to update contact information.'
      });
    } finally {
      setContactSaving(false);
    }
  };

  const handleCancelContact = () => {
    setIsEditingContact(false);
    if (profileData?.patient_profile) {
      setPhone(profileData.patient_profile.phone || '');
      setAddress(profileData.patient_profile.address || '');
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPasswordMessage({ type: '', text: '' });

    if (newPassword !== confirmPassword) {
      setPasswordMessage({ type: 'error', text: 'New passwords do not match.' });
      return;
    }

    if (newPassword.length < 8) {
      setPasswordMessage({ type: 'error', text: 'New password must be at least 8 characters long.' });
      return;
    }

    setPasswordLoading(true);
    try {
      const res = await api.post('/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      if (res.data?.status === 'success') {
        setPasswordMessage({ type: 'success', text: res.data.message || 'Password updated successfully.' });
        setCurrentPassword('');
        setNewPassword('');
        setConfirmPassword('');
      }
    } catch (err) {
      setPasswordMessage({
        type: 'error',
        text: err.response?.data?.message || 'Password update failed. Please check your current password.'
      });
    } finally {
      setPasswordLoading(false);
    }
  };

  const patientDemographics = profileData?.patient_profile;

  return (
    <Box sx={{ maxWidth: 1000, mx: 'auto', py: 2 }}>
      {/* Navigation & Header */}
      <Box sx={{ mb: 3 }}>
        <Button
          startIcon={<ArrowBackIcon />}
          onClick={() => navigate('/patient-portal')}
          variant="text"
          size="small"
          sx={{ mb: 1, textTransform: 'none', fontWeight: 600 }}
        >
          Back to Patient Dashboard
        </Button>
        <Typography variant="h4" fontWeight="700" color="text.primary" gutterBottom>
          My Account
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Review your personal details, update contact information, and manage your password.
        </Typography>
      </Box>

      {loadingProfile ? (
        <Box display="flex" justifyContent="center" py={6}>
          <CircularProgress />
        </Box>
      ) : (
        <Grid container spacing={3}>
          {/* Patient Summary Card */}
          <Grid item xs={12} md={4}>
            <Card variant="outlined" sx={{ p: 3, textAlign: 'center', mb: 3 }}>
              <Avatar
                sx={{
                  width: 72,
                  height: 72,
                  bgcolor: 'primary.main',
                  fontSize: 28,
                  fontWeight: 700,
                  mx: 'auto',
                  mb: 2,
                }}
              >
                {user?.first_name ? user.first_name[0] : 'P'}
              </Avatar>
              <Typography variant="h6" fontWeight="700">
                {user?.first_name} {user?.last_name}
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                {user?.email}
              </Typography>

              <Divider sx={{ my: 2 }} />

              <Box sx={{ textAlign: 'left' }}>
                <Typography variant="caption" color="text.secondary" display="block">
                  ATTENDING DOCTOR
                </Typography>
                <Typography variant="body2" fontWeight="600" color={patientDemographics?.assigned_doctor_name ? 'primary.main' : 'text.secondary'}>
                  {patientDemographics?.assigned_doctor_name || 'No doctor assigned yet'}
                </Typography>
              </Box>
            </Card>
          </Grid>

          {/* Demographic Records & Password Management */}
          <Grid item xs={12} md={8}>
            <Card variant="outlined" sx={{ mb: 3 }}>
              <CardContent sx={{ p: 3 }}>
                <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
                  <Box display="flex" alignItems="center" gap={1}>
                    <PersonOutlineIcon color="primary" />
                    <Typography variant="h6" fontWeight="700">
                      Personal Information
                    </Typography>
                  </Box>
                  {!isEditingContact && patientDemographics && (
                    <Button
                      size="small"
                      startIcon={<EditIcon />}
                      onClick={() => setIsEditingContact(true)}
                      variant="outlined"
                    >
                      Update Contact
                    </Button>
                  )}
                </Box>
                <Divider sx={{ mb: 2.5 }} />

                {contactMessage.text && (
                  <Alert severity={contactMessage.type} sx={{ mb: 2 }} onClose={() => setContactMessage({ type: '', text: '' })}>
                    {contactMessage.text}
                  </Alert>
                )}

                <Grid container spacing={2}>
                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary">
                      FULL NAME
                    </Typography>
                    <Typography variant="body1" fontWeight="600">
                      {user?.first_name} {user?.last_name}
                    </Typography>
                  </Grid>

                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary">
                      EMAIL ADDRESS
                    </Typography>
                    <Typography variant="body1" fontWeight="600">
                      {user?.email}
                    </Typography>
                  </Grid>

                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary">
                      DATE OF BIRTH
                    </Typography>
                    <Typography variant="body1" fontWeight="600">
                      {patientDemographics?.dob || 'Not specified'}
                    </Typography>
                  </Grid>

                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary">
                      GENDER
                    </Typography>
                    <Typography variant="body1" fontWeight="600">
                      {patientDemographics?.gender || 'Not specified'}
                    </Typography>
                  </Grid>

                  {isEditingContact ? (
                    <Grid item xs={12} component="form" onSubmit={handleSaveContact}>
                      <Divider sx={{ my: 1.5 }} />
                      <Typography variant="subtitle2" fontWeight="700" color="primary" sx={{ mb: 1.5 }}>
                        Update Contact Information
                      </Typography>
                      <TextField
                        label="Phone Number"
                        fullWidth
                        required
                        size="small"
                        margin="dense"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="Enter your phone number"
                      />
                      <TextField
                        label="Residential Address"
                        fullWidth
                        size="small"
                        margin="dense"
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        placeholder="Enter your residential address"
                        sx={{ mt: 1.5 }}
                      />
                      <Box display="flex" gap={1.5} sx={{ mt: 2 }}>
                        <Button
                          type="submit"
                          variant="contained"
                          color="primary"
                          size="small"
                          disabled={contactSaving}
                          startIcon={contactSaving ? <CircularProgress size={16} color="inherit" /> : <SaveIcon />}
                        >
                          {contactSaving ? 'Saving...' : 'Save Changes'}
                        </Button>
                        <Button
                          type="button"
                          variant="outlined"
                          size="small"
                          disabled={contactSaving}
                          onClick={handleCancelContact}
                          startIcon={<CancelIcon />}
                        >
                          Cancel
                        </Button>
                      </Box>
                    </Grid>
                  ) : (
                    <>
                      <Grid item xs={12} sm={6}>
                        <Typography variant="caption" color="text.secondary">
                          PHONE NUMBER
                        </Typography>
                        <Typography variant="body1" fontWeight="600">
                          {patientDemographics?.phone || 'Not specified'}
                        </Typography>
                      </Grid>

                      <Grid item xs={12} sm={6}>
                        <Typography variant="caption" color="text.secondary">
                          RESIDENTIAL ADDRESS
                        </Typography>
                        <Typography variant="body1" fontWeight="600">
                          {patientDemographics?.address || 'Not specified'}
                        </Typography>
                      </Grid>
                    </>
                  )}

                  {patientDemographics?.blood_group && (
                    <Grid item xs={12} sm={4}>
                      <Typography variant="caption" color="text.secondary">
                        BLOOD GROUP
                      </Typography>
                      <Typography variant="body1" fontWeight="600">
                        {patientDemographics.blood_group}
                      </Typography>
                    </Grid>
                  )}

                  {patientDemographics?.insurance_provider && (
                    <Grid item xs={12} sm={4}>
                      <Typography variant="caption" color="text.secondary">
                        INSURANCE PROVIDER
                      </Typography>
                      <Typography variant="body1" fontWeight="600">
                        {patientDemographics.insurance_provider}
                      </Typography>
                    </Grid>
                  )}

                  {patientDemographics?.policy_number && (
                    <Grid item xs={12} sm={4}>
                      <Typography variant="caption" color="text.secondary">
                        POLICY NUMBER
                      </Typography>
                      <Typography variant="body1" fontWeight="600">
                        {patientDemographics.policy_number}
                      </Typography>
                    </Grid>
                  )}
                </Grid>
              </CardContent>
            </Card>

            {/* Change Password Card */}
            <Card variant="outlined">
              <CardContent sx={{ p: 3 }}>
                <Box display="flex" alignItems="center" gap={1} mb={2}>
                  <LockResetIcon color="primary" />
                  <Typography variant="h6" fontWeight="700">
                    Change Password
                  </Typography>
                </Box>
                <Divider sx={{ mb: 2 }} />

                {passwordMessage.text && (
                  <Alert severity={passwordMessage.type} sx={{ mb: 2 }} onClose={() => setPasswordMessage({ type: '', text: '' })}>
                    {passwordMessage.text}
                  </Alert>
                )}

                <Box component="form" onSubmit={handleChangePassword}>
                  <TextField
                    label="Current Password"
                    type={showCurrentPassword ? 'text' : 'password'}
                    fullWidth
                    required
                    size="small"
                    margin="normal"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    InputProps={{
                      endAdornment: (
                        <InputAdornment position="end">
                          <IconButton
                            onClick={() => setShowCurrentPassword((prev) => !prev)}
                            edge="end"
                            size="small"
                          >
                            {showCurrentPassword ? <VisibilityOff /> : <Visibility />}
                          </IconButton>
                        </InputAdornment>
                      ),
                    }}
                  />

                  <TextField
                    label="New Password"
                    type={showNewPassword ? 'text' : 'password'}
                    fullWidth
                    required
                    size="small"
                    margin="normal"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    helperText="Minimum 8 characters"
                    InputProps={{
                      endAdornment: (
                        <InputAdornment position="end">
                          <IconButton
                            onClick={() => setShowNewPassword((prev) => !prev)}
                            edge="end"
                            size="small"
                          >
                            {showNewPassword ? <VisibilityOff /> : <Visibility />}
                          </IconButton>
                        </InputAdornment>
                      ),
                    }}
                  />

                  <TextField
                    label="Confirm New Password"
                    type="password"
                    fullWidth
                    required
                    size="small"
                    margin="normal"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />

                  <Button
                    type="submit"
                    variant="contained"
                    color="primary"
                    disabled={passwordLoading}
                    startIcon={passwordLoading ? <CircularProgress size={18} color="inherit" /> : <KeyIcon />}
                    sx={{ mt: 2 }}
                  >
                    {passwordLoading ? 'Updating Password...' : 'Update Password'}
                  </Button>
                </Box>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}
    </Box>
  );
};
