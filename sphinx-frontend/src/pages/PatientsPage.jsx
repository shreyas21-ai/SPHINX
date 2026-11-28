import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, Button, TextField, MenuItem, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, TablePagination, TableSortLabel,
  IconButton, Chip, Dialog, DialogTitle, DialogContent, DialogActions,
  Grid, CircularProgress, Alert, Tooltip, InputAdornment
} from '@mui/material';
import PersonAddIcon from '@mui/icons-material/PersonAdd';
import VisibilityIcon from '@mui/icons-material/Visibility';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import SearchIcon from '@mui/icons-material/Search';
import ShieldIcon from '@mui/icons-material/Shield';
import LocalHospitalIcon from '@mui/icons-material/LocalHospital';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import SwapVertIcon from '@mui/icons-material/SwapVert';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';

export const PatientsPage = () => {
  const navigate = useNavigate();
  const { role } = useAuth();

  const [patients, setPatients] = useState([]);
  const [doctorsList, setDoctorsList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  // Filtering State
  const [filterText, setFilterText] = useState('');
  const [genderFilter, setGenderFilter] = useState('ALL');
  const [bloodGroupFilter, setBloodGroupFilter] = useState('ALL');
  const [doctorFilter, setDoctorFilter] = useState('ALL');

  // Sorting State
  const [sortBy, setSortBy] = useState('created_at');
  const [sortDirection, setSortDirection] = useState('desc');

  // Pagination
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);

  // Add Patient Modal State
  const [openAddModal, setOpenAddModal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [newPatient, setNewPatient] = useState({
    first_name: '', last_name: '', dob: '', gender: 'Male',
    phone: '', email: '', address: '', insurance_provider: '',
    policy_number: '', blood_group: 'O+', assigned_doctor_public_id: ''
  });

  // Edit Patient Modal State (ADMIN and RECEPTIONIST)
  const [openEditModal, setOpenEditModal] = useState(false);
  const [editPatient, setEditPatient] = useState({
    public_id: '', first_name: '', last_name: '', dob: '', gender: 'Male',
    phone: '', email: '', address: '', insurance_provider: '',
    policy_number: '', blood_group: 'O+', assigned_doctor_public_id: ''
  });
  const [updating, setUpdating] = useState(false);

  // Assign Doctor Modal State (ADMIN and RECEPTIONIST)
  const [openAssignModal, setOpenAssignModal] = useState(false);
  const [assignTargetPatient, setAssignTargetPatient] = useState(null);
  const [selectedDoctorPublicId, setSelectedDoctorPublicId] = useState('');
  const [assigningDoctor, setAssigningDoctor] = useState(false);

  // Delete Patient Modal State (ADMIN only)
  const [openDeleteModal, setOpenDeleteModal] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const fetchPatients = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/patients?per_page=500');
      if (response.data?.status === 'success') {
        setPatients(response.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to fetch patients.');
    } finally {
      setLoading(false);
    }
  };

  const fetchDoctors = async () => {
    if (['ADMIN', 'RECEPTIONIST'].includes(role)) {
      try {
        const res = await api.get('/users/doctors');
        if (res.data?.status === 'success') {
          setDoctorsList(res.data.data || []);
        }
      } catch {
        // Non-fatal if doctors list cannot be retrieved
      }
    }
  };

  useEffect(() => {
    fetchPatients();
    fetchDoctors();
  }, [role]);

  const handleViewPatient = (public_id) => {
    navigate(`/patients/${public_id}`);
  };

  const handleCreatePatient = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setActionSuccess('');
    try {
      const payload = { ...newPatient };
      if (!payload.assigned_doctor_public_id) {
        delete payload.assigned_doctor_public_id;
      }
      const response = await api.post('/patients', payload);
      if (response.data?.status === 'success') {
        setOpenAddModal(false);
        setNewPatient({
          first_name: '', last_name: '', dob: '', gender: 'Male',
          phone: '', email: '', address: '', insurance_provider: '',
          policy_number: '', blood_group: 'O+', assigned_doctor_public_id: ''
        });
        setActionSuccess('Patient record created and encrypted successfully.');
        fetchPatients();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to create patient record.');
    } finally {
      setSaving(false);
    }
  };

  const handleOpenEdit = (patient) => {
    setEditPatient({
      public_id: patient.public_id,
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
    setUpdating(true);
    setError('');
    setActionSuccess('');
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
        assigned_doctor_public_id: editPatient.assigned_doctor_public_id || null
      };
      if (editPatient.email && editPatient.email.trim()) {
        payload.email = editPatient.email.trim();
      }
      Object.keys(payload).forEach(
        (key) => payload[key] === undefined && delete payload[key]
      );

      const response = await api.put(`/patients/${editPatient.public_id}`, payload);
      if (response.data?.status === 'success') {
        setOpenEditModal(false);
        setActionSuccess('Patient record updated successfully.');
        fetchPatients();
      }
    } catch (err) {
      const serverMsg = err.response?.data?.message;
      const errorDetails = err.response?.data?.errors;
      const firstFieldErr = errorDetails && typeof errorDetails === 'object'
        ? Object.values(errorDetails).flat()[0]
        : null;
      setError(firstFieldErr || serverMsg || 'Failed to update patient record.');
    } finally {
      setUpdating(false);
    }
  };

  const handleOpenAssignModal = (patient) => {
    setAssignTargetPatient(patient);
    setSelectedDoctorPublicId(patient.assigned_doctor_public_id || '');
    setOpenAssignModal(true);
  };

  const handleSaveDoctorAssignment = async () => {
    if (!assignTargetPatient) return;
    setAssigningDoctor(true);
    setError('');
    setActionSuccess('');
    try {
      const res = await api.patch(`/patients/${assignTargetPatient.public_id}/assign-doctor`, {
        doctor_public_id: selectedDoctorPublicId || null
      });
      if (res.data?.status === 'success') {
        const updatedPatient = res.data.data;
        setPatients((prev) => prev.map((p) => (p.public_id === updatedPatient.public_id ? updatedPatient : p)));
        setOpenAssignModal(false);
        const assignedName = updatedPatient?.assigned_doctor_name || 'Unassigned';
        setActionSuccess(`Doctor assignment updated to ${assignedName} successfully.`);
        fetchPatients();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to update doctor assignment.');
    } finally {
      setAssigningDoctor(false);
    }
  };

  const handleOpenDelete = (patient) => {
    setSelectedPatient(patient);
    setOpenDeleteModal(true);
  };

  const handleDeletePatient = async () => {
    if (!selectedPatient) return;
    setDeleting(true);
    setError('');
    setActionSuccess('');
    try {
      const response = await api.delete(`/patients/${selectedPatient.public_id}`);
      if (response.data?.status === 'success') {
        setOpenDeleteModal(false);
        setSelectedPatient(null);
        setActionSuccess('Patient record and associated indices deleted.');
        fetchPatients();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to delete patient record.');
    } finally {
      setDeleting(false);
    }
  };

  const handleResetFilters = () => {
    setFilterText('');
    setGenderFilter('ALL');
    setBloodGroupFilter('ALL');
    setDoctorFilter('ALL');
    setSortBy('created_at');
    setSortDirection('desc');
    setPage(0);
  };

  const handleSort = (property) => {
    const isAsc = sortBy === property && sortDirection === 'asc';
    setSortDirection(isAsc ? 'desc' : 'asc');
    setSortBy(property);
    setPage(0);
  };

  // Filter & Sort Logic
  const filteredPatients = patients
    .filter((p) => {
      // 1. Text filter
      const term = filterText.toLowerCase();
      const matchText = !filterText || (
        (p.first_name || '').toLowerCase().includes(term) ||
        (p.last_name || '').toLowerCase().includes(term) ||
        (p.phone || '').toLowerCase().includes(term) ||
        (p.email || '').toLowerCase().includes(term) ||
        (p.blood_group || '').toLowerCase().includes(term) ||
        (p.assigned_doctor_name || '').toLowerCase().includes(term)
      );

      // 2. Gender filter
      const matchGender = genderFilter === 'ALL' || (p.gender || '').toLowerCase() === genderFilter.toLowerCase();

      // 3. Blood group filter
      const matchBlood = bloodGroupFilter === 'ALL' || p.blood_group === bloodGroupFilter;

      // 4. Doctor filter
      let matchDoctor = true;
      if (doctorFilter === 'UNASSIGNED') {
        matchDoctor = !p.assigned_doctor_public_id;
      } else if (doctorFilter !== 'ALL') {
        matchDoctor = p.assigned_doctor_public_id === doctorFilter;
      }

      return matchText && matchGender && matchBlood && matchDoctor;
    })
    .sort((a, b) => {
      let valA = a[sortBy] || '';
      let valB = b[sortBy] || '';

      if (sortBy === 'name') {
        valA = `${a.first_name || ''} ${a.last_name || ''}`.trim().toLowerCase();
        valB = `${b.first_name || ''} ${b.last_name || ''}`.trim().toLowerCase();
      } else if (sortBy === 'doctor') {
        valA = (a.assigned_doctor_name || '').toLowerCase();
        valB = (b.assigned_doctor_name || '').toLowerCase();
      } else if (sortBy === 'created_at') {
        valA = new Date(a.created_at || 0).getTime();
        valB = new Date(b.created_at || 0).getTime();
      }

      if (valA < valB) return sortDirection === 'asc' ? -1 : 1;
      if (valA > valB) return sortDirection === 'asc' ? 1 : -1;
      return 0;
    });

  const hasActiveFilters = filterText || genderFilter !== 'ALL' || bloodGroupFilter !== 'ALL' || doctorFilter !== 'ALL';

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3} flexWrap="wrap" gap={2}>
        <Box>
          <Typography variant="h4" fontWeight="700">
            {role === 'DOCTOR' ? 'My Patients Directory' : 'Patient Directory & Master Index'}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Demographic fields encrypted with AES-256 • Role-Aware Privacy Masking ({role})
          </Typography>
        </Box>
        {['ADMIN', 'RECEPTIONIST'].includes(role) && (
          <Button
            variant="contained"
            color="primary"
            startIcon={<PersonAddIcon />}
            onClick={() => setOpenAddModal(true)}
            sx={{ fontWeight: 700 }}
          >
            Add New Patient
          </Button>
        )}
      </Box>

      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>{error}</Alert>}
      {actionSuccess && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setActionSuccess('')}>{actionSuccess}</Alert>}

      {/* Advanced Filter & Sorting Toolbar */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ py: 2, '&:last-child': { pb: 2 } }}>
          <Grid container spacing={2} alignItems="center">
            {/* Search Input */}
            <Grid item xs={12} sm={4}>
              <TextField
                size="small"
                fullWidth
                placeholder="Search by name, phone, email, or doctor..."
                value={filterText}
                onChange={(e) => { setFilterText(e.target.value); setPage(0); }}
                InputProps={{
                  startAdornment: <InputAdornment position="start"><SearchIcon color="action" /></InputAdornment>
                }}
              />
            </Grid>

            {/* Gender Filter */}
            <Grid item xs={6} sm={2}>
              <TextField
                select
                size="small"
                label="Gender"
                fullWidth
                value={genderFilter}
                onChange={(e) => { setGenderFilter(e.target.value); setPage(0); }}
              >
                <MenuItem value="ALL">All Genders</MenuItem>
                <MenuItem value="Male">Male</MenuItem>
                <MenuItem value="Female">Female</MenuItem>
                <MenuItem value="Other">Other</MenuItem>
              </TextField>
            </Grid>

            {/* Blood Group Filter */}
            <Grid item xs={6} sm={2}>
              <TextField
                select
                size="small"
                label="Blood Group"
                fullWidth
                value={bloodGroupFilter}
                onChange={(e) => { setBloodGroupFilter(e.target.value); setPage(0); }}
              >
                <MenuItem value="ALL">All Blood Groups</MenuItem>
                <MenuItem value="O+">O+</MenuItem>
                <MenuItem value="O-">O-</MenuItem>
                <MenuItem value="A+">A+</MenuItem>
                <MenuItem value="A-">A-</MenuItem>
                <MenuItem value="B+">B+</MenuItem>
                <MenuItem value="B-">B-</MenuItem>
                <MenuItem value="AB+">AB+</MenuItem>
                <MenuItem value="AB-">AB-</MenuItem>
              </TextField>
            </Grid>

            {/* Assigned Doctor Filter (Admin / Receptionist) */}
            {['ADMIN', 'RECEPTIONIST'].includes(role) && (
              <Grid item xs={12} sm={2.5}>
                <TextField
                  select
                  size="small"
                  label="Assigned Doctor"
                  fullWidth
                  value={doctorFilter}
                  onChange={(e) => { setDoctorFilter(e.target.value); setPage(0); }}
                >
                  <MenuItem value="ALL">All Doctors</MenuItem>
                  <MenuItem value="UNASSIGNED">Unassigned Only</MenuItem>
                  {doctorsList.map((doc) => (
                    <MenuItem key={doc.public_id} value={doc.public_id}>
                      Dr. {doc.first_name} {doc.last_name}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            )}

            {/* Clear Filters Button */}
            <Grid item xs={12} sm={role === 'DOCTOR' ? 4 : 1.5} display="flex" justifyContent="flex-end" gap={1}>
              {hasActiveFilters && (
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<FilterAltOffIcon />}
                  onClick={handleResetFilters}
                  sx={{ textTransform: 'none' }}
                >
                  Clear
                </Button>
              )}
              <Chip
                icon={<ShieldIcon fontSize="small" />}
                label={`${filteredPatients.length} shown`}
                color="secondary"
                variant="outlined"
                size="small"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Patients Table Container */}
      <TableContainer component={Card} variant="outlined">
        <Table>
          <TableHead sx={{ bgcolor: 'action.hover' }}>
            <TableRow>
              <TableCell fontWeight="700">Patient ID</TableCell>
              <TableCell fontWeight="700">
                <TableSortLabel
                  active={sortBy === 'name'}
                  direction={sortBy === 'name' ? sortDirection : 'asc'}
                  onClick={() => handleSort('name')}
                >
                  Full Name
                </TableSortLabel>
              </TableCell>
              <TableCell fontWeight="700">DOB & Gender</TableCell>
              <TableCell fontWeight="700">Contact</TableCell>
              <TableCell fontWeight="700">
                <TableSortLabel
                  active={sortBy === 'blood_group'}
                  direction={sortBy === 'blood_group' ? sortDirection : 'asc'}
                  onClick={() => handleSort('blood_group')}
                >
                  Blood Group
                </TableSortLabel>
              </TableCell>
              <TableCell fontWeight="700">
                <TableSortLabel
                  active={sortBy === 'doctor'}
                  direction={sortBy === 'doctor' ? sortDirection : 'asc'}
                  onClick={() => handleSort('doctor')}
                >
                  Attending Doctor
                </TableSortLabel>
              </TableCell>
              <TableCell fontWeight="700">
                <TableSortLabel
                  active={sortBy === 'created_at'}
                  direction={sortBy === 'created_at' ? sortDirection : 'asc'}
                  onClick={() => handleSort('created_at')}
                >
                  Registered
                </TableSortLabel>
              </TableCell>
              <TableCell align="right" fontWeight="700">Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={8} align="center" sx={{ py: 5 }}>
                  <CircularProgress size={32} />
                  <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                    Decrypting patient master records...
                  </Typography>
                </TableCell>
              </TableRow>
            ) : filteredPatients.length === 0 ? (
              <TableRow>
                <TableCell colSpan={8} align="center" sx={{ py: 6 }}>
                  <Box display="flex" flexDirection="column" alignItems="center" gap={1}>
                    <FilterAltOffIcon sx={{ fontSize: 48, color: 'text.secondary' }} />
                    <Typography variant="h6" fontWeight="600" color="text.secondary">
                      No matching patient records found
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {hasActiveFilters ? 'Try adjusting your search query or reset active filters.' : 'No patient records currently exist in this view.'}
                    </Typography>
                    {hasActiveFilters && (
                      <Button size="small" variant="text" onClick={handleResetFilters} sx={{ mt: 1 }}>
                        Reset All Filters
                      </Button>
                    )}
                  </Box>
                </TableCell>
              </TableRow>
            ) : (
              filteredPatients
                .slice(page * rowsPerPage, page * rowsPerPage + rowsPerPage)
                .map((patient) => (
                  <TableRow key={patient.public_id} hover>
                    <TableCell>
                      <Typography variant="caption" fontFamily="monospace" fontWeight="700">
                        #{patient.public_id?.substring(0, 8)}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography variant="body2" fontWeight="600">
                        {patient.first_name} {patient.last_name}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      {patient.dob === '[REDACTED_PRIVACY_POLICY]' ? (
                        <Chip label="Redacted" size="small" color="warning" variant="outlined" />
                      ) : (
                        <Typography variant="body2">{patient.dob || 'N/A'} ({patient.gender || 'N/A'})</Typography>
                      )}
                    </TableCell>
                    <TableCell>
                      <Typography variant="body2">{patient.phone || patient.email || 'N/A'}</Typography>
                    </TableCell>
                    <TableCell>
                      <Chip label={patient.blood_group || 'Unknown'} size="small" color="primary" variant="outlined" />
                    </TableCell>
                    <TableCell>
                      {patient.assigned_doctor_name && patient.assigned_doctor_name !== 'Unassigned' ? (
                        <Chip
                          icon={<LocalHospitalIcon fontSize="small" />}
                          label={patient.assigned_doctor_name}
                          size="small"
                          color="info"
                          variant="outlined"
                          sx={{ fontWeight: 600 }}
                        />
                      ) : (
                        <Chip
                          label="Unassigned"
                          size="small"
                          variant="outlined"
                          color="default"
                          sx={{ fontStyle: 'italic', color: 'text.secondary' }}
                        />
                      )}
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption" color="text.secondary">
                        {patient.created_at ? new Date(patient.created_at).toLocaleDateString() : 'N/A'}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Box display="flex" justifyContent="flex-end" gap={0.8}>
                        <Tooltip title="View Patient Details">
                          <Button
                            size="small"
                            variant="outlined"
                            startIcon={<VisibilityIcon />}
                            onClick={() => handleViewPatient(patient.public_id)}
                          >
                            View
                          </Button>
                        </Tooltip>

                        {/* Assign Doctor Button (Admin & Receptionist) */}
                        {['ADMIN', 'RECEPTIONIST'].includes(role) && (
                          <Tooltip title="Assign / Change Attending Doctor">
                            <IconButton
                              size="small"
                              color="secondary"
                              onClick={() => handleOpenAssignModal(patient)}
                              sx={{ border: '1px solid', borderColor: 'divider' }}
                            >
                              <LocalHospitalIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        )}

                        {role === 'ADMIN' && (
                          <>
                            <Tooltip title="Edit Demographics">
                              <IconButton size="small" color="primary" onClick={() => handleOpenEdit(patient)}>
                                <EditIcon fontSize="small" />
                              </IconButton>
                            </Tooltip>
                            <Tooltip title="Delete Patient Record">
                              <IconButton size="small" color="error" onClick={() => handleOpenDelete(patient)}>
                                <DeleteIcon fontSize="small" />
                              </IconButton>
                            </Tooltip>
                          </>
                        )}
                      </Box>
                    </TableCell>
                  </TableRow>
                ))
            )}
          </TableBody>
        </Table>

        <TablePagination
          rowsPerPageOptions={[5, 10, 25, 50]}
          component="div"
          count={filteredPatients.length}
          rowsPerPage={rowsPerPage}
          page={page}
          onPageChange={(e, newPage) => setPage(newPage)}
          onRowsPerPageChange={(e) => {
            setRowsPerPage(parseInt(e.target.value, 10));
            setPage(0);
          }}
        />
      </TableContainer>

      {/* Assign Attending Doctor Modal (Receptionist & Admin) */}
      <Dialog open={openAssignModal} onClose={() => setOpenAssignModal(false)} maxWidth="xs" fullWidth>
        <DialogTitle fontWeight="700">Assign Attending Physician</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" sx={{ mb: 2 }}>
            Assign a primary attending doctor for{' '}
            <strong>{assignTargetPatient?.first_name} {assignTargetPatient?.last_name}</strong>.
            The assigned doctor will gain authorized clinical access and see this patient in their My Patients portal and dashboard statistics.
          </Typography>
          <TextField
            select
            label="Attending Doctor"
            fullWidth
            value={selectedDoctorPublicId}
            onChange={(e) => setSelectedDoctorPublicId(e.target.value)}
            helperText="Select a registered active doctor or leave unassigned"
          >
            <MenuItem value=""><em>-- Unassigned / Clear Assignment --</em></MenuItem>
            {doctorsList.map((doc) => (
              <MenuItem key={doc.public_id} value={doc.public_id}>
                Dr. {doc.first_name} {doc.last_name} ({doc.email})
              </MenuItem>
            ))}
          </TextField>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setOpenAssignModal(false)} color="inherit">Cancel</Button>
          <Button
            variant="contained"
            color="primary"
            onClick={handleSaveDoctorAssignment}
            disabled={assigningDoctor}
          >
            {assigningDoctor ? 'Saving Assignment...' : 'Save Assignment'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Add Patient Modal Dialog */}
      <Dialog open={openAddModal} onClose={() => setOpenAddModal(false)} maxWidth="sm" fullWidth>
        <DialogTitle fontWeight="700">Add New Encrypted Patient Record</DialogTitle>
        <Box component="form" onSubmit={handleCreatePatient}>
          <DialogContent dividers>
            <Grid container spacing={2}>
              <Grid item xs={6}>
                <TextField label="First Name" fullWidth required value={newPatient.first_name} onChange={(e) => setNewPatient({ ...newPatient, first_name: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Last Name" fullWidth required value={newPatient.last_name} onChange={(e) => setNewPatient({ ...newPatient, last_name: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Date of Birth" type="date" fullWidth InputLabelProps={{ shrink: true }} value={newPatient.dob} onChange={(e) => setNewPatient({ ...newPatient, dob: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField select label="Gender" fullWidth value={newPatient.gender} onChange={(e) => setNewPatient({ ...newPatient, gender: e.target.value })}>
                  <MenuItem value="Male">Male</MenuItem>
                  <MenuItem value="Female">Female</MenuItem>
                  <MenuItem value="Other">Other</MenuItem>
                </TextField>
              </Grid>
              <Grid item xs={6}>
                <TextField label="Phone Number" fullWidth value={newPatient.phone} onChange={(e) => setNewPatient({ ...newPatient, phone: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Email Address" type="email" fullWidth value={newPatient.email} onChange={(e) => setNewPatient({ ...newPatient, email: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Home Address" fullWidth multiline rows={2} value={newPatient.address} onChange={(e) => setNewPatient({ ...newPatient, address: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Insurance Provider" fullWidth value={newPatient.insurance_provider} onChange={(e) => setNewPatient({ ...newPatient, insurance_provider: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Policy Number" fullWidth value={newPatient.policy_number} onChange={(e) => setNewPatient({ ...newPatient, policy_number: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField select label="Blood Group" fullWidth value={newPatient.blood_group} onChange={(e) => setNewPatient({ ...newPatient, blood_group: e.target.value })}>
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
              {/* Doctor Assignment in Add Patient */}
              <Grid item xs={6}>
                <TextField
                  select
                  label="Assigned Attending Doctor"
                  fullWidth
                  value={newPatient.assigned_doctor_public_id}
                  onChange={(e) => setNewPatient({ ...newPatient, assigned_doctor_public_id: e.target.value })}
                >
                  <MenuItem value=""><em>-- Unassigned --</em></MenuItem>
                  {doctorsList.map((doc) => (
                    <MenuItem key={doc.public_id} value={doc.public_id}>
                      Dr. {doc.first_name} {doc.last_name}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenAddModal(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" disabled={saving}>
              {saving ? 'Encrypting & Saving...' : 'Save & Encrypt Record'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* Edit Patient Modal Dialog */}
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
              {['ADMIN', 'RECEPTIONIST'].includes(role) && (
                <Grid item xs={6}>
                  <TextField
                    select
                    label="Assigned Doctor"
                    fullWidth
                    value={editPatient.assigned_doctor_public_id}
                    onChange={(e) => setEditPatient({ ...editPatient, assigned_doctor_public_id: e.target.value })}
                  >
                    <MenuItem value=""><em>-- Unassigned --</em></MenuItem>
                    {doctorsList.map((doc) => (
                      <MenuItem key={doc.public_id} value={doc.public_id}>
                        Dr. {doc.first_name} {doc.last_name}
                      </MenuItem>
                    ))}
                  </TextField>
                </Grid>
              )}
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenEditModal(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" disabled={updating}>
              {updating ? 'Re-encrypting & Updating...' : 'Update & Re-encrypt'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* Delete Patient Confirmation Dialog */}
      <Dialog open={openDeleteModal} onClose={() => setOpenDeleteModal(false)} maxWidth="xs" fullWidth>
        <DialogTitle fontWeight="700">Delete Patient Record</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2">
            Are you sure you want to delete patient <strong>{selectedPatient?.first_name} {selectedPatient?.last_name}</strong>?
          </Typography>
          <Typography variant="caption" color="error" display="block" sx={{ mt: 1 }}>
            This action will remove all associated cryptographic search indices from the master index.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setOpenDeleteModal(false)} color="inherit">Cancel</Button>
          <Button onClick={handleDeletePatient} color="error" variant="contained" disabled={deleting}>
            {deleting ? 'Deleting...' : 'Delete Record'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};
