import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, TextField, Button, MenuItem,
  Grid, Chip, Alert, CircularProgress, Divider, Paper,
  Accordion, AccordionSummary, AccordionDetails, InputAdornment,
  Tooltip
} from '@mui/material';
import LockSearchIcon from '@mui/icons-material/ManageSearch';
import KeyIcon from '@mui/icons-material/Key';
import HistoryIcon from '@mui/icons-material/History';
import ShieldIcon from '@mui/icons-material/Shield';
import PersonIcon from '@mui/icons-material/Person';
import TuneIcon from '@mui/icons-material/Tune';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import api from '../services/api';
import { PrivacyAwareRecordView } from '../components/PrivacyAwareRecordView';

export const SecureSearchPage = () => {
  const navigate = useNavigate();

  // Search parameters
  const [query, setQuery] = useState('');
  const [searchMode, setSearchMode] = useState('SMART'); // 'SMART' or 'ADVANCED'
  const [fieldName, setFieldName] = useState('all');
  const [searchType, setSearchType] = useState('SMART');
  const [bloodGroup, setBloodGroup] = useState('');
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState('');

  const [searchHistory, setSearchHistory] = useState([
    { query: 'Diab', label: 'Diab', mode: 'SMART', field: 'all', type: 'SMART' },
    { query: 'Diabetes', label: 'Diabetes', mode: 'SMART', field: 'all', type: 'SMART' },
    { query: 'Rav', label: 'Rav', mode: 'SMART', field: 'all', type: 'SMART' },
    { query: 'O+', label: 'O+', mode: 'SMART', field: 'all', type: 'SMART' },
    { query: 'Hypertension', label: 'Hypertension', mode: 'SMART', field: 'all', type: 'SMART' },
  ]);

  const executeSearch = async (overrideParams = {}) => {
    setError('');
    setLoading(true);

    const activeQuery = overrideParams.query !== undefined ? overrideParams.query : query;
    const activeSearchType = overrideParams.searchType || (searchMode === 'SMART' ? 'SMART' : searchType);
    const activeFieldName = overrideParams.fieldName || (searchMode === 'SMART' ? 'all' : fieldName);
    const activeBloodGroup = overrideParams.bloodGroup !== undefined ? overrideParams.bloodGroup : bloodGroup;

    try {
      const payload = {
        query: activeQuery.trim(),
        field_name: activeFieldName,
        search_type: activeSearchType,
        blood_group: activeBloodGroup
      };

      const response = await api.post('/search', payload);
      if (response.data?.status === 'success') {
        setResults(response.data.data);

        // Add to search history
        if (activeQuery.trim()) {
          const newHistoryItem = {
            query: activeQuery.trim(),
            label: `${activeQuery.trim()} (${activeSearchType})`,
            mode: searchMode,
            field: activeFieldName,
            type: activeSearchType,
          };
          setSearchHistory((prev) => [
            newHistoryItem,
            ...prev.filter(h => h.query.toLowerCase() !== activeQuery.trim().toLowerCase()).slice(0, 5)
          ]);
        }
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Cryptographic search failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSearchSubmit = (e) => {
    e?.preventDefault();
    if (!query.trim()) {
      setError('Please enter a search query term.');
      return;
    }
    executeSearch();
  };

  const handleViewPatient = (public_id) => {
    navigate(`/patients/${public_id}`);
  };

  const applyHistoryItem = (item) => {
    setQuery(item.query);
    if (item.mode === 'ADVANCED') {
      setSearchMode('ADVANCED');
      setFieldName(item.field);
      setSearchType(item.type);
      setAdvancedOpen(true);
    } else {
      setSearchMode('SMART');
      setFieldName('all');
      setSearchType('SMART');
    }
    executeSearch({
      query: item.query,
      searchType: item.type,
      fieldName: item.field
    });
  };

  const handleResetSearch = () => {
    setQuery('');
    setSearchMode('SMART');
    setFieldName('all');
    setSearchType('SMART');
    setBloodGroup('');
    setResults(null);
    setError('');
  };

  return (
    <Box>
      <Box display="flex" alignItems="center" gap={1.5} mb={3}>
        <LockSearchIcon color="primary" sx={{ fontSize: 38 }} />
        <Box>
          <Typography variant="h4" fontWeight="700">
            Cryptographic Search
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Search authorized patient records securely.
          </Typography>
        </Box>
      </Box>

      {/* Main Search Bar Card */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ p: 3 }}>
          <Box component="form" onSubmit={handleSearchSubmit}>
            <Grid container spacing={2} alignItems="center">
              <Grid item xs={12} md={advancedOpen ? 12 : 9}>
                <TextField
                  fullWidth
                  variant="outlined"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Enter a condition, diagnosis, allergy, patient name, or blood group..."
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <LockSearchIcon color="primary" />
                      </InputAdornment>
                    ),
                  }}
                />
              </Grid>

              {!advancedOpen && (
                <Grid item xs={12} md={3} display="flex" gap={1}>
                  <Button
                    type="submit"
                    variant="contained"
                    size="large"
                    disabled={loading}
                    startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <LockSearchIcon />}
                    sx={{ flexGrow: 1, py: 1.8, fontWeight: 700 }}
                  >
                    {loading ? 'Searching...' : 'Search Records'}
                  </Button>
                  {query && (
                    <Button variant="outlined" color="inherit" onClick={handleResetSearch} sx={{ px: 2 }}>
                      Reset Filters
                    </Button>
                  )}
                </Grid>
              )}
            </Grid>

            {/* Collapsible Advanced Search Accordion */}
            <Accordion
              expanded={advancedOpen}
              onChange={(_, expanded) => {
                setAdvancedOpen(expanded);
                if (expanded) {
                  setSearchMode('ADVANCED');
                } else {
                  setSearchMode('SMART');
                  setSearchType('SMART');
                  setFieldName('all');
                }
              }}
              sx={{
                mt: 2,
                boxShadow: 'none',
                border: '1px solid',
                borderColor: advancedOpen ? 'primary.main' : 'divider',
                borderRadius: '8px !important',
                '&:before': { display: 'none' },
              }}
            >
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Box display="flex" alignItems="center" gap={1}>
                  <TuneIcon fontSize="small" color={advancedOpen ? 'primary' : 'inherit'} />
                  <Typography variant="subtitle2" fontWeight="700" color={advancedOpen ? 'primary' : 'text.primary'}>
                    Advanced Search Options
                  </Typography>
                </Box>
              </AccordionSummary>
              <AccordionDetails sx={{ pt: 1 }}>
                <Grid container spacing={2} alignItems="center">
                  <Grid item xs={12} sm={4}>
                    <TextField
                      select
                      label="Target Field"
                      fullWidth
                      value={fieldName}
                      onChange={(e) => setFieldName(e.target.value)}
                    >
                      <MenuItem value="all">All Authorized Fields</MenuItem>
                      <MenuItem value="disease">Disease / Condition Name</MenuItem>
                      <MenuItem value="diagnosis">Clinical Diagnosis</MenuItem>
                      <MenuItem value="allergies">Patient Allergies</MenuItem>
                      <MenuItem value="name">Patient Name</MenuItem>
                      <MenuItem value="blood_group">Blood Group</MenuItem>
                    </TextField>
                  </Grid>

                  <Grid item xs={12} sm={4}>
                    <TextField
                      select
                      label="Search Type (Exact / Substring)"
                      fullWidth
                      value={searchType}
                      onChange={(e) => setSearchType(e.target.value)}
                    >
                      <MenuItem value="SMART">Exact + Substring</MenuItem>
                      <MenuItem value="SUBSTRING">Substring</MenuItem>
                      <MenuItem value="EXACT">Exact Match</MenuItem>
                      <MenuItem value="MULTI_FIELD">Multi-Field Criteria</MenuItem>
                    </TextField>
                  </Grid>

                  <Grid item xs={12} sm={4}>
                    <TextField
                      label="Blood Group Filter (Optional)"
                      fullWidth
                      value={bloodGroup}
                      onChange={(e) => setBloodGroup(e.target.value)}
                      placeholder="e.g. O+, A-, B+"
                    />
                  </Grid>

                  <Grid item xs={12} display="flex" justifyContent="flex-end" gap={1} mt={1}>
                    <Button variant="outlined" color="inherit" onClick={handleResetSearch}>
                      Reset Filters
                    </Button>
                    <Button
                      type="submit"
                      variant="contained"
                      disabled={loading}
                      startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <LockSearchIcon />}
                    >
                      {loading ? 'Searching...' : 'Search Records'}
                    </Button>
                  </Grid>
                </Grid>
              </AccordionDetails>
            </Accordion>
          </Box>

          <Divider sx={{ my: 2 }} />

          {/* Recent Searches */}
          <Box display="flex" alignItems="center" gap={1} flexWrap="wrap">
            <Typography variant="caption" color="text.secondary" fontWeight="700" display="flex" alignItems="center" gap={0.5}>
              <HistoryIcon fontSize="small" /> Recent Searches:
            </Typography>
            {searchHistory.map((item, idx) => (
              <Chip
                key={idx}
                label={item.label || item.query}
                size="small"
                onClick={() => applyHistoryItem(item)}
                clickable
                variant="outlined"
                color="primary"
                sx={{ cursor: 'pointer' }}
              />
            ))}
          </Box>
        </CardContent>
      </Card>

      {error && <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError('')}>{error}</Alert>}

      {/* Results Section */}
      {results && (
        <Box>
          {/* Results Summary Bar */}
          <Paper variant="outlined" sx={{ p: 2, mb: 3, bgcolor: 'action.hover' }}>
            <Grid container spacing={2} alignItems="center">
              <Grid item xs={12} sm={6}>
                <Box display="flex" alignItems="center" gap={1}>
                  <KeyIcon color="primary" />
                  <Box>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">MATCHING RESULTS</Typography>
                    <Typography variant="subtitle2" fontWeight="700">
                      {results.total_matching_medical_records} Medical Records • {results.total_matching_patients} Patients
                    </Typography>
                  </Box>
                </Box>
              </Grid>

              <Grid item xs={12} sm={6}>
                <Box display="flex" alignItems="center" gap={1} justifyContent={{ xs: 'flex-start', sm: 'flex-end' }}>
                  <ShieldIcon color="secondary" />
                  <Box>
                    <Typography variant="caption" color="text.secondary" fontWeight="700">ACCESS CONTROL</Typography>
                    <Typography variant="subtitle2" fontWeight="700" color="secondary.main">
                      Role &amp; Patient Scoped
                    </Typography>
                  </Box>
                </Box>
              </Grid>
            </Grid>
          </Paper>

          {/* Results List */}
          {results.medical_records?.length === 0 && results.patients?.length === 0 ? (
            <Alert severity="warning">
              No authorized records matched the HMAC token query &quot;{query}&quot;. Verify the spelling or access permissions.
            </Alert>
          ) : (
            <Box display="flex" flexDirection="column" gap={3}>
              {/* Patient Matches */}
              {results.patients?.length > 0 && (
                <Box>
                  <Typography variant="h6" fontWeight="700" mb={2}>
                    Matching Patient Profiles ({results.patients.length})
                  </Typography>
                  <Grid container spacing={2}>
                    {results.patients.map((pat) => (
                      <Grid item xs={12} sm={6} key={pat.public_id}>
                        <Card variant="outlined" sx={{ p: 2, height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
                          <Box>
                            <Box display="flex" justifyContent="space-between" alignItems="center" mb={1}>
                              <Box display="flex" alignItems="center" gap={1}>
                                <PersonIcon color="primary" />
                                <Typography variant="subtitle1" fontWeight="700" color="primary.main">
                                  {pat.first_name} {pat.last_name}
                                </Typography>
                              </Box>
                              <Box display="flex" gap={1} alignItems="center">
                                {pat.relevance_score !== undefined && (
                                  <Chip
                                    label={`Relevance: ${pat.relevance_score.toFixed(1)}`}
                                    size="small"
                                    color={pat.relevance_score >= 2.0 ? 'success' : 'default'}
                                    variant="outlined"
                                  />
                                )}
                                <Chip label={pat.blood_group || 'Unknown'} size="small" color="primary" variant="outlined" />
                              </Box>
                            </Box>
                            <Typography variant="caption" color="text.secondary" fontFamily="monospace" display="block" mb={1}>
                              Public ID: #{pat.public_id?.substring(0, 8)}
                            </Typography>
                            <Typography variant="body2" color="text.secondary">
                              DOB & Gender: {pat.dob === '[REDACTED_PRIVACY_POLICY]' ? 'Redacted' : `${pat.dob} (${pat.gender})`}
                            </Typography>
                            <Typography variant="body2" color="text.secondary">
                              Phone: {pat.phone || 'N/A'}
                            </Typography>
                            <Typography variant="body2" color="text.secondary">
                              Attending Doctor: {pat.assigned_doctor_name || 'Unassigned'}
                            </Typography>
                            <Typography variant="body2" color="text.secondary">
                              Insurance: {pat.insurance_provider || 'None'}
                            </Typography>
                          </Box>
                          <Box mt={2}>
                            <Button
                              size="small"
                              variant="outlined"
                              fullWidth
                              onClick={() => handleViewPatient(pat.public_id)}
                            >
                              View Patient Profile
                            </Button>
                          </Box>
                        </Card>
                      </Grid>
                    ))}
                  </Grid>
                </Box>
              )}

              {/* Medical Record Matches */}
              {results.medical_records?.length > 0 && (
                <Box>
                  <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
                    <Typography variant="h6" fontWeight="700">
                      Medical Records ({results.medical_records.length})
                    </Typography>
                  </Box>
                  {results.medical_records.map((rec) => (
                    <Box key={rec.public_id} mb={2}>
                      {rec.relevance_score !== undefined && (
                        <Box display="flex" justifyContent="flex-end" mb={-1} pr={1} position="relative" zIndex={1}>
                          <Chip
                            label={`Relevance Score: ${rec.relevance_score.toFixed(1)} ${rec.relevance_score >= 2.0 ? '(Exact Match)' : '(Substring Match)'}`}
                            size="small"
                            color={rec.relevance_score >= 2.0 ? 'success' : 'primary'}
                            variant="filled"
                            sx={{ fontWeight: 600 }}
                          />
                        </Box>
                      )}
                      <PrivacyAwareRecordView record={rec} />
                    </Box>
                  ))}
                </Box>
              )}
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
};
