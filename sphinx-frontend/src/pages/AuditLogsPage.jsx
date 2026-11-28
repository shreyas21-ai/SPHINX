import React, { useState, useEffect } from 'react';
import {
  Box, Card, CardContent, Typography, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, TablePagination, TextField,
  MenuItem, Button, Chip, CircularProgress, Alert, Grid,
  InputAdornment, IconButton, TableSortLabel
} from '@mui/material';
import SecurityIcon from '@mui/icons-material/Security';
import DownloadIcon from '@mui/icons-material/Download';
import FilterListIcon from '@mui/icons-material/FilterList';
import SearchIcon from '@mui/icons-material/Search';
import ClearIcon from '@mui/icons-material/Clear';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import api from '../services/api';

export const AuditLogsPage = () => {
  const [logs, setLogs] = useState([]);
  const [totalLogs, setTotalLogs] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Filters & Sorting
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [accessTypeFilter, setAccessTypeFilter] = useState('ALL');
  const [actionSearch, setActionSearch] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [sortOrder, setSortOrder] = useState('desc'); // 'desc' or 'asc'
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);

  const fetchAuditLogs = async () => {
    setLoading(true);
    setError('');
    try {
      const params = {
        page: page + 1,
        per_page: rowsPerPage,
        sort_order: sortOrder,
      };
      if (roleFilter !== 'ALL') {
        params.user_role = roleFilter;
      }
      if (accessTypeFilter !== 'ALL') {
        params.access_type = accessTypeFilter;
      }
      if (actionSearch.trim()) {
        params.action = actionSearch.trim();
      }
      if (startDate) {
        params.start_date = startDate;
      }
      if (endDate) {
        params.end_date = endDate;
      }

      const response = await api.get('/audit/logs', { params });
      if (response.data?.status === 'success') {
        setLogs(response.data.data || []);
        setTotalLogs(response.data.total ?? 0);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load audit logs.');
      setLogs([]);
      setTotalLogs(0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAuditLogs();
  }, [page, rowsPerPage, roleFilter, accessTypeFilter, actionSearch, startDate, endDate, sortOrder]);

  const handleClearFilters = () => {
    setRoleFilter('ALL');
    setAccessTypeFilter('ALL');
    setActionSearch('');
    setStartDate('');
    setEndDate('');
    setSortOrder('desc');
    setPage(0);
  };

  const handleToggleSort = () => {
    setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'));
    setPage(0);
  };

  const exportToCSV = () => {
    if (logs.length === 0) return;
    const headers = ["ID", "Timestamp", "User / Performed By", "User Role", "Action", "Access Type", "Patient ID", "IP Address", "User Agent"];
    const rows = logs.map(l => [
      l.id, l.timestamp, `"${l.user_name || ''}"`, l.user_role, l.action, `"${l.access_type_label || 'Historical / Unclassified'}"`, l.patient_public_id || l.patient_id || 'N/A', l.ip_address, `"${l.user_agent || ''}"`
    ]);
    const csvContent = "data:text/csv;charset=utf-8," + [headers.join(","), ...rows.map(e => e.join(","))].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `SPHINX_Audit_Trail_Page${page + 1}_${new Date().toISOString().substring(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const hasActiveFilters = roleFilter !== 'ALL' || accessTypeFilter !== 'ALL' || actionSearch.trim() !== '' || startDate !== '' || endDate !== '' || sortOrder !== 'desc';

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Box display="flex" alignItems="center" gap={1.5}>
          <SecurityIcon color="warning" sx={{ fontSize: 36 }} />
          <Box>
            <Typography variant="h4" fontWeight="700">
              System Audit Trail
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Immutable record of system access, authentication, and emergency break-glass events
            </Typography>
          </Box>
        </Box>
        <Button
          variant="contained"
          color="secondary"
          startIcon={<DownloadIcon />}
          onClick={exportToCSV}
          disabled={logs.length === 0 || loading}
        >
          Export Current Page ({logs.length})
        </Button>
      </Box>

      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>{error}</Alert>}

      {/* Filter Card */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ py: 2, '&:last-child': { pb: 2 } }}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={6} md={3}>
              <TextField
                size="small"
                fullWidth
                label="Search Action / Keyword"
                placeholder="e.g. READ, ASSIGN, SEARCH..."
                value={actionSearch}
                onChange={(e) => {
                  setActionSearch(e.target.value);
                  setPage(0);
                }}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon fontSize="small" />
                    </InputAdornment>
                  ),
                  endAdornment: actionSearch ? (
                    <InputAdornment position="end">
                      <IconButton size="small" onClick={() => setActionSearch('')}>
                        <ClearIcon fontSize="small" />
                      </IconButton>
                    </InputAdornment>
                  ) : null,
                }}
              />
            </Grid>

            <Grid item xs={6} sm={3} md={2}>
              <TextField
                select
                size="small"
                label="Filter by Role"
                fullWidth
                value={roleFilter}
                onChange={(e) => {
                  setRoleFilter(e.target.value);
                  setPage(0);
                }}
              >
                <MenuItem value="ALL">All Roles</MenuItem>
                <MenuItem value="ADMIN">ADMIN</MenuItem>
                <MenuItem value="DOCTOR">DOCTOR</MenuItem>
                <MenuItem value="NURSE">NURSE</MenuItem>
                <MenuItem value="RECEPTIONIST">RECEPTIONIST</MenuItem>
                <MenuItem value="PATIENT">PATIENT</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={6} sm={3} md={2}>
              <TextField
                select
                size="small"
                label="Filter by Access Type"
                fullWidth
                value={accessTypeFilter}
                onChange={(e) => {
                  setAccessTypeFilter(e.target.value);
                  setPage(0);
                }}
              >
                <MenuItem value="ALL">All Access Events</MenuItem>
                <MenuItem value="NORMAL_ACCESS">Normal Access</MenuItem>
                <MenuItem value="EMERGENCY_ACCESS">Emergency Access (Break-Glass)</MenuItem>
                <MenuItem value="PATIENT_RECORDS">Patient Records</MenuItem>
                <MenuItem value="PATIENT_INFORMATION">Patient Information</MenuItem>
                <MenuItem value="APPOINTMENTS">Appointments</MenuItem>
                <MenuItem value="BILLING">Billing</MenuItem>
                <MenuItem value="AUTHENTICATION">Authentication</MenuItem>
                <MenuItem value="USER_MANAGEMENT">User Management</MenuItem>
                <MenuItem value="SECURITY_EVENTS">Security Events</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={6} sm={3} md={1.75}>
              <TextField
                type="date"
                size="small"
                label="From Date"
                fullWidth
                InputLabelProps={{ shrink: true }}
                value={startDate}
                onChange={(e) => {
                  setStartDate(e.target.value);
                  setPage(0);
                }}
              />
            </Grid>

            <Grid item xs={6} sm={3} md={1.75}>
              <TextField
                type="date"
                size="small"
                label="To Date"
                fullWidth
                InputLabelProps={{ shrink: true }}
                value={endDate}
                onChange={(e) => {
                  setEndDate(e.target.value);
                  setPage(0);
                }}
              />
            </Grid>

            <Grid item xs={12} md={1.5} display="flex" justifyContent="flex-end" alignItems="center" gap={1}>
              {hasActiveFilters && (
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<FilterAltOffIcon />}
                  onClick={handleClearFilters}
                >
                  Reset
                </Button>
              )}
              <Chip
                icon={<FilterListIcon />}
                label={`${totalLogs} Logs`}
                color="primary"
                variant="outlined"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Audit Log Table */}
      <TableContainer component={Card} variant="outlined">
        <Table>
          <TableHead sx={{ bgcolor: 'action.hover' }}>
            <TableRow>
              <TableCell fontWeight="700">Log ID</TableCell>
              <TableCell fontWeight="700">
                <TableSortLabel
                  active
                  direction={sortOrder}
                  onClick={handleToggleSort}
                >
                  Timestamp
                </TableSortLabel>
              </TableCell>
              <TableCell fontWeight="700">User / Performed By</TableCell>
              <TableCell fontWeight="700">Caller Role</TableCell>
              <TableCell fontWeight="700">Operation Action</TableCell>
              <TableCell fontWeight="700">Access Type</TableCell>
              <TableCell fontWeight="700">IP Address</TableCell>
              <TableCell fontWeight="700">Target Patient</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={8} align="center" sx={{ py: 5 }}>
                  <CircularProgress size={32} />
                </TableCell>
              </TableRow>
            ) : logs.length === 0 ? (
              <TableRow>
                <TableCell colSpan={8} align="center" sx={{ py: 5 }}>
                  <Typography variant="h6" color="text.secondary" gutterBottom>
                    No audit log records found.
                  </Typography>
                  <Typography variant="body2" color="text.secondary" mb={2}>
                    No logs match your current search and date range filters.
                  </Typography>
                  {hasActiveFilters && (
                    <Button variant="outlined" startIcon={<FilterAltOffIcon />} onClick={handleClearFilters}>
                      Clear All Filters
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ) : (
              logs.map((log) => (
                <TableRow key={log.id} hover>
                  <TableCell fontFamily="monospace" fontWeight="700">#{log.id}</TableCell>
                  <TableCell>{new Date(log.timestamp).toLocaleString()}</TableCell>
                  <TableCell fontWeight="600">{log.user_name || (log.user_id ? `User #${log.user_id}` : 'System')}</TableCell>
                  <TableCell>
                    <Chip label={log.user_role} size="small" color="primary" variant="outlined" />
                  </TableCell>
                  <TableCell fontWeight="600">{log.action}</TableCell>
                  <TableCell>
                    <Chip
                      label={log.access_type_label || 'Historical / Unclassified'}
                      size="small"
                      color={
                        log.access_type === 'EMERGENCY_ACCESS' || log.access_type === 'SECURITY_EVENTS'
                          ? 'error'
                          : log.access_type === 'BILLING'
                            ? 'secondary'
                            : log.access_type === 'PATIENT_RECORDS' || log.access_type === 'PATIENT_INFORMATION'
                              ? 'primary'
                              : log.access_type === 'HISTORICAL_UNCLASSIFIED'
                                ? 'default'
                                : 'info'
                      }
                      variant={log.access_type === 'HISTORICAL_UNCLASSIFIED' ? 'outlined' : 'filled'}
                    />
                  </TableCell>
                  <TableCell fontFamily="monospace">{log.ip_address || '127.0.0.1'}</TableCell>
                  <TableCell>{log.patient_public_id ? `#${log.patient_public_id.substring(0, 8)}` : (log.patient_id ? `#PAT-${log.patient_id}` : 'System / N/A')}</TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>

        <TablePagination
          rowsPerPageOptions={[10, 25, 50]}
          component="div"
          count={totalLogs}
          rowsPerPage={rowsPerPage}
          page={page}
          onPageChange={(_, newPage) => setPage(newPage)}
          onRowsPerPageChange={(e) => {
            setRowsPerPage(parseInt(e.target.value, 10));
            setPage(0);
          }}
        />
      </TableContainer>
    </Box>
  );
};
