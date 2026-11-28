import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, Grid, Button, Chip,
  Divider, CircularProgress, Alert, Dialog, DialogTitle,
  DialogContent, DialogActions, TextField, Paper, MenuItem
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import NoteAddIcon from '@mui/icons-material/NoteAdd';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import ShieldIcon from '@mui/icons-material/Shield';
import PersonIcon from '@mui/icons-material/Person';
import HealingIcon from '@mui/icons-material/Healing';
import ReceiptLongIcon from '@mui/icons-material/ReceiptLong';
import AssignmentIndIcon from '@mui/icons-material/AssignmentInd';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { PrivacyAwareRecordView } from '../components/PrivacyAwareRecordView';

export const PatientDetailPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { role } = useAuth();

  const [patient, setPatient] = useState(null);
  const [medicalRecords, setMedicalRecords] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [forbiddenError, setForbiddenError] = useState(false);
  const [emergencyStatus, setEmergencyStatus] = useState(null);
  const [activatingEmergency, setActivatingEmergency] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');

  // Assign Doctor Modal State
  const [openAssignModal, setOpenAssignModal] = useState(false);
  const [selectedDoctorId, setSelectedDoctorId] = useState('');
  const [assigningDoctor, setAssigningDoctor] = useState(false);

  // Edit Patient Modal State
  const [openEditModal, setOpenEditModal] = useState(false);
  const [editPatient, setEditPatient] = useState({
    first_name: '', last_name: '', dob: '', gender: 'Male',
    phone: '', email: '', address: '', insurance_provider: '',
    policy_number: '', blood_group: 'O+', assigned_doctor_public_id: ''
  });
  const [updatingPatient, setUpdatingPatient] = useState(false);

  // Delete Patient Modal State (ADMIN only)
  const [openDeleteModal, setOpenDeleteModal] = useState(false);
  const [deletingPatient, setDeletingPatient] = useState(false);

  // Add Medical Record Modal State
  const [openRecordModal, setOpenRecordModal] = useState(false);
  const [newRecord, setNewRecord] = useState({
    disease: '', diagnosis: '', medical_history: '', prescription: '',
    lab_reports: '', doctor_notes: '', insurance_details: '',
    treatment_plan: '', allergies: '', vitals: ''
  });
  const [savingRecord, setSavingRecord] = useState(false);

  const fetchPatientData = async () => {
    setLoading(true);
    setError('');
    setForbiddenError(false);
    try {
      if (role === 'DOCTOR' || role === 'NURSE') {
        try {
          const emgRes = await api.get(`/emergency-access/status/${id}`);
          if (emgRes.data?.status === 'success') {
            setEmergencyStatus(emgRes.data.data);
          }
        } catch {
          setEmergencyStatus(null);
        }
      }

      const patientRes = await api.get(`/patients/${id}`);
      if (patientRes.data?.status === 'success') {
        const pData = patientRes.data.data;
        setPatient(pData);
        setSelectedDoctorId(pData.assigned_doctor_public_id || '');
        if (pData.emergency_access) {
          setEmergencyStatus({ ...pData.emergency_access, eligible: true });
        }
      }

      if (role === 'DOCTOR' || role === 'NURSE') {
        const recordsRes = await api.get(`/medical-records/patient/${id}`);
        if (recordsRes.data?.status === 'success') {
          setMedicalRecords(recordsRes.data.data);
        }
      }

      if (role === 'ADMIN' || role === 'RECEPTIONIST') {
        try {
          const docRes = await api.get('/users/doctors');
          if (docRes.data?.status === 'success') {
            setDoctors(docRes.data.data);
          }
        } catch {
          // Non-critical if doctors fetch fails
        }
      }
    } catch (err) {
      if (err.response?.status === 403) {
        setForbiddenError(true);
      }
      setError(err.response?.data?.message || 'Failed to load patient details.');
    } finally {
      setLoading(false);
    }
  };

  const handleActivateEmergencyAccess = async () => {
    setActivatingEmergency(true);
    setError('');
    try {
      const res = await api.post('/emergency-access/activate', { patient_public_id: id });
      if (res.data?.status === 'success') {
        setEmergencyStatus({ ...res.data.data, eligible: true });
        setForbiddenError(false);
        setSuccessMsg('Emergency Break-Glass Access activated. Automatic expiry enforced.');
        await fetchPatientData();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to activate Emergency Break-Glass Access.');
    } finally {
      setActivatingEmergency(false);
    }
  };

  useEffect(() => {
    fetchPatientData();
  }, [id, role]);

  const handleOpenEdit = () => {
    if (!patient) return;
    setEditPatient({
      first_name: patient.first_name || '',
      last_name: patient.last_name || '',
      dob: patient.dob === '[REDACTED_PRIVACY_POLICY]' ? '' : (patient.dob || ''),
      gender: patient.gender || 'Male',
      phone: patient.phone || '',
      email: patient.email || '',
      address: patient.address || '',
      insurance_provider: patient.insurance_provider || '',
      policy_number: patient.policy_number || '',
      blood_group: patient.blood_group || 'O+',
      assigned_doctor_public_id: patient.assigned_doctor_public_id || ''
    });
    setOpenEditModal(true);
  };

  const handleUpdatePatient = async (e) => {
    e.preventDefault();
    setUpdatingPatient(true);
    try {
      const payload = {
        first_name: editPatient.first_name?.trim() || undefined,
        last_name: editPatient.last_name?.trim() || undefined,
        dob: editPatient.dob || undefined,
        gender: editPatient.gender || undefined,
        phone: editPatient.phone?.trim() || undefined,
        address: editPatient.address?.trim() || undefined,
        insurance_provider: editPatient.insurance_provider?.trim() || undefined,
        policy_number: editPatient.policy_number?.trim() || undefined,
        blood_group: editPatient.blood_group || undefined,
        assigned_doctor_public_id: editPatient.assigned_doctor_public_id || null,
      };
      if (editPatient.email && editPatient.email.trim()) {
        payload.email = editPatient.email.trim();
      }
      Object.keys(payload).forEach(
        (key) => payload[key] === undefined && delete payload[key]
      );

      const response = await api.put(`/patients/${id}`, payload);
      if (response.data?.status === 'success') {
        setOpenEditModal(false);
        setSuccessMsg('Patient record updated successfully.');
        fetchPatientData();
      }
    } catch (err) {
      const serverMsg = err.response?.data?.message;
      const errorDetails = err.response?.data?.errors;
      const firstFieldErr = errorDetails && typeof errorDetails === 'object'
        ? Object.values(errorDetails).flat()[0]
        : null;
      setError(firstFieldErr || serverMsg || 'Failed to update patient record.');
    } finally {
      setUpdatingPatient(false);
    }
  };

  const handleAssignDoctor = async (e) => {
    e.preventDefault();
    setAssigningDoctor(true);
    setError('');
    try {
      const response = await api.patch(`/patients/${id}/assign-doctor`, {
        doctor_public_id: selectedDoctorId || null,
      });
      if (response.data?.status === 'success') {
        setOpenAssignModal(false);
        setSuccessMsg('Attending doctor updated successfully.');
        fetchPatientData();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to assign doctor.');
    } finally {
      setAssigningDoctor(false);
    }
  };

  const handleDeletePatient = async () => {
    setDeletingPatient(true);
    try {
      const response = await api.delete(`/patients/${id}`);
      if (response.data?.status === 'success') {
        navigate('/patients');
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to delete patient record.');
      setDeletingPatient(false);
    }
  };

  const handleCreateMedicalRecord = async (e) => {
    e.preventDefault();
    setSavingRecord(true);
    try {
      const payload = {
        patient_public_id: id,
        ...newRecord
      };
      const response = await api.post('/medical-records', payload);
      if (response.data?.status === 'success') {
        setOpenRecordModal(false);
        setNewRecord({
          disease: '', diagnosis: '', medical_history: '', prescription: '',
          lab_reports: '', doctor_notes: '', insurance_details: '',
          treatment_plan: '', allergies: '', vitals: ''
        });
        setSuccessMsg('Encrypted medical record added successfully.');
        fetchPatientData();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to create medical record.');
    } finally {
      setSavingRecord(false);
    }
  };

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" alignItems="center" minHeight="50vh">
        <CircularProgress color="primary" />
      </Box>
    );
  }

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Button startIcon={<ArrowBackIcon />} onClick={() => navigate('/patients')} color="inherit">
          Back to Directory
        </Button>
        <Box display="flex" gap={1} alignItems="center">
          <Chip icon={<ShieldIcon />} label={`Role Mask: ${role}`} color="secondary" />
          {(role === 'DOCTOR' || role === 'NURSE') && emergencyStatus?.active && (
            <Chip
              icon={<WarningAmberIcon />}
              label="EMERGENCY BREAK-GLASS ACTIVE"
              color="error"
              variant="filled"
              sx={{ fontWeight: 700 }}
            />
          )}
          {role === 'NURSE' && patient && !emergencyStatus?.active && (
            <Button
              variant="outlined"
              color="error"
              size="small"
              startIcon={<WarningAmberIcon />}
              onClick={handleActivateEmergencyAccess}
              disabled={activatingEmergency}
            >
              {activatingEmergency ? 'Activating...' : 'Emergency Break-Glass'}
            </Button>
          )}
        </Box>
      </Box>

      {emergencyStatus?.active && (
        <Alert severity="warning" icon={<WarningAmberIcon />} sx={{ mb: 3 }}>
          <Typography variant="subtitle2" fontWeight="700">
            Emergency Break-Glass Access Active
          </Typography>
          <Typography variant="body2">
            Temporary emergency clinical access is active for this patient and expires automatically at{' '}
            <strong>{new Date(emergencyStatus.expires_at).toLocaleTimeString()}</strong>{' '}
            ({Math.max(1, Math.ceil((emergencyStatus.remaining_seconds || 0) / 60))} min remaining).
            Only emergency clinical information is exposed; this event is immutably logged.
          </Typography>
        </Alert>
      )}

      {forbiddenError && (role === 'DOCTOR' || role === 'NURSE') && !emergencyStatus?.active && (
        <Card variant="outlined" sx={{ mb: 3, borderColor: 'error.main', bgcolor: 'error.lighter' }}>
          <CardContent>
            <Box display="flex" alignItems="flex-start" gap={2}>
              <WarningAmberIcon color="error" sx={{ fontSize: 36, mt: 0.5 }} />
              <Box flex={1}>
                <Typography variant="h6" fontWeight="700" color="error.main" gutterBottom>
                  Patient Outside Normal Assignment Scope
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                  You are not assigned to this patient. If immediate emergency clinical information is required, you can activate Emergency Break-Glass Access. No justification form is required; access is time-limited, scoped strictly to emergency clinical data for this patient, and automatically audited.
                </Typography>
                <Button
                  variant="contained"
                  color="error"
                  startIcon={<WarningAmberIcon />}
                  onClick={handleActivateEmergencyAccess}
                  disabled={activatingEmergency}
                >
                  {activatingEmergency ? 'Activating Emergency Access...' : 'Activate Emergency Break-Glass Access'}
                </Button>
              </Box>
            </Box>
          </CardContent>
        </Card>
      )}

      {error && !forbiddenError && <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError('')}>{error}</Alert>}
      {successMsg && <Alert severity="success" sx={{ mb: 3 }} onClose={() => setSuccessMsg('')}>{successMsg}</Alert>}

      {/* Patient Master Demographics Banner */}
      {patient && (
        <Card variant="outlined" sx={{ mb: 3 }}>
          <CardContent>
            <Grid container spacing={2} alignItems="center">
              <Grid item xs={12} md={7}>
                <Box display="flex" alignItems="center" gap={2}>
                  <PersonIcon color="primary" sx={{ fontSize: 48 }} />
                  <Box>
                    <Typography variant="h5" fontWeight="700">
                      {patient.first_name} {patient.last_name}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Patient ID: #{patient.public_id} • Registered {new Date(patient.created_at).toLocaleDateString()}
                    </Typography>
                  </Box>
                </Box>
              </Grid>
              <Grid item xs={12} md={5} display="flex" justifyContent={{ xs: 'flex-start', md: 'flex-end' }} gap={1} flexWrap="wrap">
                {(role === 'ADMIN' || role === 'RECEPTIONIST') && (
                  <>
                    <Button
                      variant="outlined"
                      color="secondary"
                      startIcon={<AssignmentIndIcon />}
                      onClick={() => setOpenAssignModal(true)}
                    >
                      Assign Doctor
                    </Button>
                    <Button
                      variant="outlined"
                      color="primary"
                      startIcon={<EditIcon />}
                      onClick={handleOpenEdit}
                    >
                      Edit Demographics
                    </Button>
                  </>
                )}
                {role === 'ADMIN' && (
                  <Button
                    variant="outlined"
                    color="error"
                    startIcon={<DeleteIcon />}
                    onClick={() => setOpenDeleteModal(true)}
                  >
                    Delete
                  </Button>
                )}
                {role === 'DOCTOR' && (
                  <Button
                    variant="contained"
                    color="primary"
                    startIcon={<NoteAddIcon />}
                    onClick={() => setOpenRecordModal(true)}
                  >
                    Add Medical Record
                  </Button>
                )}
              </Grid>
            </Grid>

            <Divider sx={{ my: 2 }} />

            <Grid container spacing={2}>
              <Grid item xs={6} sm={2.4}>
                <Typography variant="caption" color="text.secondary" fontWeight="700">DATE OF BIRTH</Typography>
                <Typography variant="body2">{patient.dob || 'N/A'}</Typography>
              </Grid>
              <Grid item xs={6} sm={2.4}>
                <Typography variant="caption" color="text.secondary" fontWeight="700">GENDER</Typography>
                <Typography variant="body2">{patient.gender || 'N/A'}</Typography>
              </Grid>
              <Grid item xs={6} sm={2.4}>
                <Typography variant="caption" color="text.secondary" fontWeight="700">PHONE CONTACT</Typography>
                <Typography variant="body2">{patient.phone || 'N/A'}</Typography>
              </Grid>
              <Grid item xs={6} sm={2.4}>
                <Typography variant="caption" color="text.secondary" fontWeight="700">BLOOD GROUP</Typography>
                <Box mt={0.5}>
                  <Chip label={patient.blood_group || 'N/A'} size="small" color="primary" variant="outlined" />
                </Box>
              </Grid>
              <Grid item xs={12} sm={2.4}>
                <Typography variant="caption" color="text.secondary" fontWeight="700">ATTENDING DOCTOR</Typography>
                <Box mt={0.5}>
                  {patient.assigned_doctor_name ? (
                    <Chip
                      icon={<AssignmentIndIcon />}
                      label={patient.assigned_doctor_name}
                      size="small"
                      color="secondary"
                    />
                  ) : (
                    <Chip label="Unassigned" size="small" variant="outlined" />
                  )}
                </Box>
              </Grid>
            </Grid>
          </CardContent>
        </Card>
      )}

      {/* Clinical Medical History Timeline (Clinical roles only) */}
      {(role === 'DOCTOR' || role === 'NURSE') && (
        <Box mt={4}>
          <Box display="flex" alignItems="center" gap={1} mb={2}>
            <HealingIcon color="primary" />
            <Typography variant="h6" fontWeight="700">
              Encrypted Clinical Medical Records Timeline ({medicalRecords.length})
            </Typography>
          </Box>

          {medicalRecords.length === 0 ? (
            <Alert severity="info">No medical records on file for this patient.</Alert>
          ) : (
            medicalRecords.map((record) => (
              <PrivacyAwareRecordView key={record.public_id} record={record} />
            ))
          )}
        </Box>
      )}

      {/* Assign Doctor Modal Dialog (ADMIN & RECEPTIONIST) */}
      <Dialog open={openAssignModal} onClose={() => setOpenAssignModal(false)} maxWidth="xs" fullWidth>
        <DialogTitle fontWeight="700">Assign Attending Doctor</DialogTitle>
        <Box component="form" onSubmit={handleAssignDoctor}>
          <DialogContent dividers>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              Assign a licensed physician to manage and oversee clinical care for <strong>{patient?.first_name} {patient?.last_name}</strong>.
            </Typography>
            <TextField
              select
              label="Select Doctor"
              fullWidth
              value={selectedDoctorId}
              onChange={(e) => setSelectedDoctorId(e.target.value)}
              helperText="The selected doctor will gain authorized access to this patient."
            >
              <MenuItem value="">
                <em>None (Unassigned)</em>
              </MenuItem>
              {doctors.map((doc) => (
                <MenuItem key={doc.public_id} value={doc.public_id}>
                  Dr. {doc.first_name} {doc.last_name} ({doc.department || doc.email})
                </MenuItem>
              ))}
            </TextField>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenAssignModal(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" color="secondary" disabled={assigningDoctor}>
              {assigningDoctor ? 'Saving...' : 'Save Assignment'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* Edit Patient Modal Dialog (ADMIN & RECEPTIONIST) */}
      <Dialog open={openEditModal} onClose={() => setOpenEditModal(false)} maxWidth="sm" fullWidth>
        <DialogTitle fontWeight="700">Edit Encrypted Patient Record</DialogTitle>
        <Box component="form" onSubmit={handleUpdatePatient}>
          <DialogContent dividers>
            <Grid container spacing={2}>
              <Grid item xs={6}>
                <TextField label="First Name" fullWidth required value={editPatient.first_name} onChange={(e) => setEditPatient({ ...editPatient, first_name: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Last Name" fullWidth required value={editPatient.last_name} onChange={(e) => setEditPatient({ ...editPatient, last_name: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Date of Birth" type="date" fullWidth InputLabelProps={{ shrink: true }} value={editPatient.dob} onChange={(e) => setEditPatient({ ...editPatient, dob: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField select label="Gender" fullWidth value={editPatient.gender} onChange={(e) => setEditPatient({ ...editPatient, gender: e.target.value })}>
                  <MenuItem value="Male">Male</MenuItem>
                  <MenuItem value="Female">Female</MenuItem>
                  <MenuItem value="Other">Other</MenuItem>
                </TextField>
              </Grid>
              <Grid item xs={6}>
                <TextField label="Phone Number" fullWidth value={editPatient.phone} onChange={(e) => setEditPatient({ ...editPatient, phone: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Email Address" type="email" fullWidth value={editPatient.email} onChange={(e) => setEditPatient({ ...editPatient, email: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Home Address" fullWidth multiline rows={2} value={editPatient.address} onChange={(e) => setEditPatient({ ...editPatient, address: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Insurance Provider" fullWidth value={editPatient.insurance_provider} onChange={(e) => setEditPatient({ ...editPatient, insurance_provider: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Policy Number" fullWidth value={editPatient.policy_number} onChange={(e) => setEditPatient({ ...editPatient, policy_number: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField select label="Blood Group" fullWidth value={editPatient.blood_group} onChange={(e) => setEditPatient({ ...editPatient, blood_group: e.target.value })}>
                  <MenuItem value="A+">A+</MenuItem>
                  <MenuItem value="A-">A-</MenuItem>
                  <MenuItem value="B+">B+</MenuItem>
                  <MenuItem value="B-">B-</MenuItem>
                  <MenuItem value="O+">O+</MenuItem>
                  <MenuItem value="O-">O-</MenuItem>
                  <MenuItem value="AB+">AB+</MenuItem>
                  <MenuItem value="AB-">AB-</MenuItem>
                </TextField>
              </Grid>
              <Grid item xs={6}>
                <TextField
                  select
                  label="Attending Doctor"
                  fullWidth
                  value={editPatient.assigned_doctor_public_id}
                  onChange={(e) => setEditPatient({ ...editPatient, assigned_doctor_public_id: e.target.value })}
                >
                  <MenuItem value="">
                    <em>Unassigned</em>
                  </MenuItem>
                  {doctors.map((doc) => (
                    <MenuItem key={doc.public_id} value={doc.public_id}>
                      Dr. {doc.first_name} {doc.last_name}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenEditModal(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" disabled={updatingPatient}>
              {updatingPatient ? 'Re-encrypting & Updating...' : 'Update Record'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* Delete Patient Confirmation Dialog (ADMIN only) */}
      <Dialog open={openDeleteModal} onClose={() => setOpenDeleteModal(false)} maxWidth="xs" fullWidth>
        <DialogTitle fontWeight="700">Delete Patient Record</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2">
            Are you sure you want to delete patient <strong>{patient?.first_name} {patient?.last_name}</strong>?
          </Typography>
          <Typography variant="caption" color="error" display="block" sx={{ mt: 1 }}>
            This action will remove all associated cryptographic search indices from the master index.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setOpenDeleteModal(false)} color="inherit">Cancel</Button>
          <Button onClick={handleDeletePatient} color="error" variant="contained" disabled={deletingPatient}>
            {deletingPatient ? 'Deleting...' : 'Delete Record'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Add Record Modal Dialog */}
      <Dialog open={openRecordModal} onClose={() => setOpenRecordModal(false)} maxWidth="md" fullWidth>
        <DialogTitle fontWeight="700">Create Encrypted Medical Record (AES-256)</DialogTitle>
        <Box component="form" onSubmit={handleCreateMedicalRecord}>
          <DialogContent dividers>
            <Grid container spacing={2}>
              <Grid item xs={6}>
                <TextField label="Disease / Condition Name" fullWidth required value={newRecord.disease} onChange={(e) => setNewRecord({ ...newRecord, disease: e.target.value })} placeholder="e.g. Type 2 Diabetes Mellitus" />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Blood Pressure / Vitals" fullWidth value={newRecord.vitals} onChange={(e) => setNewRecord({ ...newRecord, vitals: e.target.value })} placeholder="e.g. BP 120/80 mmHg, HR 72 bpm" />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Clinical Diagnosis" fullWidth multiline rows={2} value={newRecord.diagnosis} onChange={(e) => setNewRecord({ ...newRecord, diagnosis: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Prescribed Medications" fullWidth multiline rows={2} value={newRecord.prescription} onChange={(e) => setNewRecord({ ...newRecord, prescription: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Allergies" fullWidth value={newRecord.allergies} onChange={(e) => setNewRecord({ ...newRecord, allergies: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Treatment Plan" fullWidth multiline rows={2} value={newRecord.treatment_plan} onChange={(e) => setNewRecord({ ...newRecord, treatment_plan: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Doctor Confidential Notes" fullWidth multiline rows={2} value={newRecord.doctor_notes} onChange={(e) => setNewRecord({ ...newRecord, doctor_notes: e.target.value })} />
              </Grid>
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenRecordModal(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" disabled={savingRecord}>
              {savingRecord ? 'Encrypting & Indexing...' : 'Save & Encrypt Record'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>
    </Box>
  );
};

