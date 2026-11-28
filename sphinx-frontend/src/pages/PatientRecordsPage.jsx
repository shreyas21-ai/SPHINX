import React, { useState, useEffect, useMemo } from 'react';
import {
  Box, Card, CardContent, Typography, Grid, Chip, Divider,
  CircularProgress, Alert, Button, TextField, InputAdornment,
  Dialog, DialogTitle, DialogContent, DialogActions, Paper, MenuItem,
  IconButton
} from '@mui/material';
import HealthAndSafetyIcon from '@mui/icons-material/HealthAndSafety';
import SearchIcon from '@mui/icons-material/Search';
import EventNoteIcon from '@mui/icons-material/EventNote';
import MedicationIcon from '@mui/icons-material/Medication';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import MonitorHeartIcon from '@mui/icons-material/MonitorHeart';
import RefreshIcon from '@mui/icons-material/Refresh';
import CloseIcon from '@mui/icons-material/Close';
import DescriptionIcon from '@mui/icons-material/Description';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import ClearIcon from '@mui/icons-material/Clear';
import api from '../services/api';

const formatIstDate = (isoStr) => {
  if (!isoStr) return 'N/A';
  try {
    return new Date(isoStr).toLocaleDateString('en-IN', {
      timeZone: 'Asia/Kolkata',
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return 'N/A';
  }
};

export const PatientRecordsPage = () => {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [searchTerm, setSearchTerm] = useState('');
  const [conditionFilter, setConditionFilter] = useState('ALL');
  const [sortOption, setSortOption] = useState('date_desc');
  const [selectedRecord, setSelectedRecord] = useState(null);

  const fetchRecords = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/medical-records/my-records');
      if (res.data?.status === 'success') {
        setRecords(res.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Unable to retrieve your health records. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRecords();
  }, []);

  const uniqueConditions = useMemo(() => {
    const set = new Set();
    records.forEach((r) => {
      if (r.disease && r.disease.trim()) set.add(r.disease.trim());
    });
    return Array.from(set).sort();
  }, [records]);

  const handleResetFilters = () => {
    setSearchTerm('');
    setConditionFilter('ALL');
    setSortOption('date_desc');
  };

  const filteredRecords = useMemo(() => {
    return records.filter((rec) => {
      if (conditionFilter !== 'ALL' && rec.disease !== conditionFilter) {
        return false;
      }
      if (searchTerm.trim()) {
        const term = searchTerm.toLowerCase();
        const disease = (rec.disease || '').toLowerCase();
        const diagnosis = (rec.diagnosis || '').toLowerCase();
        const doc = (rec.doctor_name || '').toLowerCase();
        const prescription = (rec.prescription || '').toLowerCase();
        if (!disease.includes(term) && !diagnosis.includes(term) && !doc.includes(term) && !prescription.includes(term)) {
          return false;
        }
      }
      return true;
    }).sort((a, b) => {
      if (sortOption === 'date_desc') {
        return (new Date(b.created_at).getTime() || 0) - (new Date(a.created_at).getTime() || 0);
      }
      if (sortOption === 'date_asc') {
        return (new Date(a.created_at).getTime() || 0) - (new Date(b.created_at).getTime() || 0);
      }
      if (sortOption === 'disease_asc') {
        return (a.disease || '').localeCompare(b.disease || '');
      }
      if (sortOption === 'disease_desc') {
        return (b.disease || '').localeCompare(a.disease || '');
      }
      return 0;
    });
  }, [records, conditionFilter, searchTerm, sortOption]);

  const hasActiveFilters = searchTerm.trim() !== '' || conditionFilter !== 'ALL' || sortOption !== 'date_desc';

  return (
    <Box sx={{ maxWidth: 1050, mx: 'auto', py: 2 }}>
      {/* Page Header */}
      <Box sx={{ mb: 3, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
        <Box>
          <Box display="flex" alignItems="center" gap={1.5}>
            <HealthAndSafetyIcon color="primary" sx={{ fontSize: 32 }} />
            <Typography variant="h4" fontWeight="700" color="text.primary">
              My Health Records
            </Typography>
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            View your diagnoses, prescriptions, lab reports, and care instructions.
          </Typography>
        </Box>
        <Button
          variant="outlined"
          size="small"
          startIcon={<RefreshIcon />}
          onClick={fetchRecords}
          disabled={loading}
          sx={{ textTransform: 'none', fontWeight: 600 }}
        >
          Refresh
        </Button>
      </Box>

      {/* Search & Filter Toolbar */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ pb: '16px !important' }}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={5}>
              <TextField
                fullWidth
                size="small"
                placeholder="Search condition, diagnosis, doctor, or medication..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon color="action" fontSize="small" />
                    </InputAdornment>
                  ),
                  endAdornment: searchTerm ? (
                    <InputAdornment position="end">
                      <IconButton size="small" onClick={() => setSearchTerm('')}>
                        <ClearIcon fontSize="small" />
                      </IconButton>
                    </InputAdornment>
                  ) : null,
                }}
              />
            </Grid>

            {uniqueConditions.length > 0 && (
              <Grid item xs={6} sm={3}>
                <TextField
                  select
                  fullWidth
                  size="small"
                  label="Condition"
                  value={conditionFilter}
                  onChange={(e) => setConditionFilter(e.target.value)}
                >
                  <MenuItem value="ALL">All Conditions</MenuItem>
                  {uniqueConditions.map((cond) => (
                    <MenuItem key={cond} value={cond}>
                      {cond}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            )}

            <Grid item xs={6} sm={uniqueConditions.length > 0 ? 2.5 : 4}>
              <TextField
                select
                fullWidth
                size="small"
                label="Sort By"
                value={sortOption}
                onChange={(e) => setSortOption(e.target.value)}
              >
                <MenuItem value="date_desc">Newest First</MenuItem>
                <MenuItem value="date_asc">Oldest First</MenuItem>
                <MenuItem value="disease_asc">Condition (A-Z)</MenuItem>
                <MenuItem value="disease_desc">Condition (Z-A)</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={12} sm={uniqueConditions.length > 0 ? 1.5 : 3} display="flex" justifyContent="flex-end" alignItems="center" gap={1}>
              {hasActiveFilters && (
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<FilterAltOffIcon />}
                  onClick={handleResetFilters}
                >
                  Reset
                </Button>
              )}
              <Chip
                label={`${filteredRecords.length} Records`}
                size="medium"
                color="primary"
                variant="outlined"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {error && (
        <Alert severity="error" sx={{ mb: 3, borderRadius: 2 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      {loading ? (
        <Box display="flex" flexDirection="column" alignItems="center" justifyContent="center" py={8}>
          <CircularProgress color="primary" sx={{ mb: 2 }} />
          <Typography variant="body2" color="text.secondary">
            Loading your health records...
          </Typography>
        </Box>
      ) : records.length === 0 ? (
        <Card variant="outlined" sx={{ p: 6, textAlign: 'center', borderRadius: 3 }}>
          <DescriptionIcon sx={{ fontSize: 56, color: 'text.secondary', opacity: 0.6, mb: 1.5 }} />
          <Typography variant="h6" fontWeight="700" color="text.primary" gutterBottom>
            No health records on file
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 480, mx: 'auto' }}>
            Clinical notes, diagnoses, and lab reports recorded during your hospital visits will appear here.
          </Typography>
        </Card>
      ) : filteredRecords.length === 0 ? (
        <Card variant="outlined" sx={{ p: 6, textAlign: 'center', borderRadius: 3 }}>
          <DescriptionIcon sx={{ fontSize: 56, color: 'text.secondary', opacity: 0.6, mb: 1.5 }} />
          <Typography variant="h6" fontWeight="700" color="text.primary" gutterBottom>
            No matching health records found
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 480, mx: 'auto', mb: 2 }}>
            Try adjusting your search or condition filter.
          </Typography>
          <Button variant="outlined" startIcon={<FilterAltOffIcon />} onClick={handleResetFilters}>
            Reset Filters
          </Button>
        </Card>
      ) : (
        <Grid container spacing={2.5}>
          {filteredRecords.map((rec) => {
            const shortDiagnosis = rec.diagnosis && rec.diagnosis.length > 140
              ? `${rec.diagnosis.slice(0, 140)}...`
              : rec.diagnosis;
            return (
              <Grid item xs={12} key={rec.public_id}>
                <Card variant="outlined" sx={{ borderRadius: 2.5 }}>
                  <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
                    <Box display="flex" justifyContent="space-between" alignItems="flex-start" flexWrap="wrap" gap={1.5} mb={1.5}>
                      <Box sx={{ maxWidth: { xs: '100%', sm: '75%' } }}>
                        <Typography variant="h6" fontWeight="700" color="primary">
                          {rec.disease || 'Clinical Record'}
                        </Typography>
                        {shortDiagnosis && (
                          <Typography variant="body2" color="text.primary" sx={{ mt: 0.5 }}>
                            {shortDiagnosis}
                          </Typography>
                        )}
                        <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 0.75 }}>
                          Clinician: {rec.doctor_name || 'Attending Clinician'} • Recorded: {formatIstDate(rec.created_at)}
                        </Typography>
                      </Box>
                      <Button
                        variant="outlined"
                        size="small"
                        onClick={() => setSelectedRecord(rec)}
                        sx={{ textTransform: 'none', fontWeight: 600, borderRadius: 2 }}
                      >
                        View Details
                      </Button>
                    </Box>

                    {(rec.prescription || rec.treatment_plan || rec.vitals || rec.allergies) && (
                      <>
                        <Divider sx={{ my: 1.5 }} />
                        <Grid container spacing={2}>
                          {rec.prescription && (
                            <Grid item xs={12} md={6}>
                              <Box display="flex" alignItems="flex-start" gap={1}>
                                <MedicationIcon color="secondary" sx={{ mt: 0.3 }} />
                                <Box>
                                  <Typography variant="caption" fontWeight="700" color="text.secondary" display="block">
                                    PRESCRIPTIONS
                                  </Typography>
                                  <Typography variant="body2">{rec.prescription}</Typography>
                                </Box>
                              </Box>
                            </Grid>
                          )}
                          {rec.treatment_plan && (
                            <Grid item xs={12} md={6}>
                              <Box display="flex" alignItems="flex-start" gap={1}>
                                <EventNoteIcon color="primary" sx={{ mt: 0.3 }} />
                                <Box>
                                  <Typography variant="caption" fontWeight="700" color="text.secondary" display="block">
                                    TREATMENT PLAN
                                  </Typography>
                                  <Typography variant="body2">{rec.treatment_plan}</Typography>
                                </Box>
                              </Box>
                            </Grid>
                          )}
                          {rec.vitals && (
                            <Grid item xs={12} sm={6}>
                              <Box display="flex" alignItems="flex-start" gap={1}>
                                <MonitorHeartIcon color="info" sx={{ mt: 0.3 }} />
                                <Box>
                                  <Typography variant="caption" fontWeight="700" color="text.secondary" display="block">
                                    VITALS
                                  </Typography>
                                  <Typography variant="body2">{rec.vitals}</Typography>
                                </Box>
                              </Box>
                            </Grid>
                          )}
                          {rec.allergies && (
                            <Grid item xs={12} sm={6}>
                              <Box display="flex" alignItems="flex-start" gap={1}>
                                <WarningAmberIcon color="warning" sx={{ mt: 0.3 }} />
                                <Box>
                                  <Typography variant="caption" fontWeight="700" color="text.secondary" display="block">
                                    ALLERGIES
                                  </Typography>
                                  <Typography variant="body2" color="warning.main" fontWeight="600">
                                    {rec.allergies}
                                  </Typography>
                                </Box>
                              </Box>
                            </Grid>
                          )}
                        </Grid>
                      </>
                    )}
                  </CardContent>
                </Card>
              </Grid>
            );
          })}
        </Grid>
      )}

      {/* Full Record Details Modal — only displays sections that contain data */}
      <Dialog
        open={Boolean(selectedRecord)}
        onClose={() => setSelectedRecord(null)}
        maxWidth="md"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        {selectedRecord && (
          <>
            <DialogTitle sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Box>
                <Typography variant="h6" fontWeight="700">
                  {selectedRecord.disease || 'Health Record Details'}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {selectedRecord.doctor_name || 'Attending Clinician'} • {formatIstDate(selectedRecord.created_at)}
                </Typography>
              </Box>
              <IconButton size="small" onClick={() => setSelectedRecord(null)}>
                <CloseIcon />
              </IconButton>
            </DialogTitle>
            <Divider />
            <DialogContent sx={{ p: 3 }}>
              <Grid container spacing={2.5}>
                {selectedRecord.diagnosis && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      DIAGNOSIS &amp; CLINICAL OBSERVATIONS
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.diagnosis}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.medical_history && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      MEDICAL HISTORY
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.medical_history}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.prescription && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      PRESCRIPTIONS &amp; MEDICATIONS
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.prescription}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.treatment_plan && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      TREATMENT PLAN
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.treatment_plan}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.lab_reports && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      LABORATORY REPORTS
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.lab_reports}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.doctor_notes && (
                  <Grid item xs={12}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      DOCTOR&apos;S NOTES
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, mt: 0.5, bgcolor: 'action.hover' }}>
                      <Typography variant="body2">{selectedRecord.doctor_notes}</Typography>
                    </Paper>
                  </Grid>
                )}

                {selectedRecord.vitals && (
                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      RECORDED VITALS
                    </Typography>
                    <Typography variant="body2" sx={{ mt: 0.5 }}>
                      {selectedRecord.vitals}
                    </Typography>
                  </Grid>
                )}

                {selectedRecord.allergies && (
                  <Grid item xs={12} sm={6}>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">
                      ALLERGIES
                    </Typography>
                    <Typography variant="body2" color="warning.main" fontWeight="600" sx={{ mt: 0.5 }}>
                      {selectedRecord.allergies}
                    </Typography>
                  </Grid>
                )}
              </Grid>
            </DialogContent>
            <Divider />
            <DialogActions sx={{ px: 3, py: 2 }}>
              <Button onClick={() => setSelectedRecord(null)} variant="outlined">
                Close
              </Button>
            </DialogActions>
          </>
        )}
      </Dialog>
    </Box>
  );
};
