import React, { useState, useEffect, useMemo } from 'react';
import {
  Box, Card, CardContent, Typography, Button, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, Chip, Alert, CircularProgress,
  Dialog, DialogTitle, DialogContent, DialogActions, TextField, MenuItem, Grid,
  TablePagination, TableSortLabel, InputAdornment, IconButton, Tooltip
} from '@mui/material';
import AdminPanelSettingsIcon from '@mui/icons-material/AdminPanelSettings';
import PersonAddIcon from '@mui/icons-material/PersonAdd';
import BlockIcon from '@mui/icons-material/Block';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import SearchIcon from '@mui/icons-material/Search';
import ClearIcon from '@mui/icons-material/Clear';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';

export const UserManagementPage = () => {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Filtering, Sorting, Pagination
  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [orderBy, setOrderBy] = useState('full_name');
  const [order, setOrder] = useState('asc');
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);

  // Register Modal State
  const [openRegister, setOpenRegister] = useState(false);
  const [newUser, setNewUser] = useState({
    email: '', password: '', first_name: '', last_name: '', role_name: 'DOCTOR'
  });
  const [registering, setRegistering] = useState(false);
  const [registerError, setRegisterError] = useState('');

  // Deactivate Confirmation Modal State
  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [deactivating, setDeactivating] = useState(false);

  const fetchUsers = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/users');
      if (response.data?.status === 'success') {
        setUsers(response.data.data || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load user list.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const handleRequestStatusChange = (targetUser) => {
    setError('');
    setSuccessMsg('');
    if (targetUser.is_active) {
      // Prevent deactivating own account in UI
      if (currentUser && targetUser.email?.toLowerCase() === currentUser.email?.toLowerCase()) {
        setError("You cannot deactivate your own administrator account.");
        return;
      }
      // Open confirmed deactivation dialog
      setDeactivateTarget(targetUser);
    } else {
      // Activating an inactive account does not require confirmation
      executeStatusUpdate(targetUser.public_id, true);
    }
  };

  const confirmDeactivation = async () => {
    if (!deactivateTarget) return;
    setDeactivating(true);
    await executeStatusUpdate(deactivateTarget.public_id, false);
    setDeactivating(false);
    setDeactivateTarget(null);
  };

  const executeStatusUpdate = async (public_id, newStatus) => {
    try {
      await api.patch(`/users/${public_id}/status`, { is_active: newStatus });
      setUsers((prev) =>
        prev.map((u) => (u.public_id === public_id ? { ...u, is_active: newStatus } : u))
      );
      setSuccessMsg(`User status updated to ${newStatus ? 'Active' : 'Inactive (Deactivated)'}.`);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to update user status.');
    }
  };

  const handleRegisterUser = async (e) => {
    e.preventDefault();
    setRegistering(true);
    setRegisterError('');
    try {
      const response = await api.post('/auth/register', newUser);
      if (response.data?.status === 'success') {
        setOpenRegister(false);
        setNewUser({ email: '', password: '', first_name: '', last_name: '', role_name: 'DOCTOR' });
        setSuccessMsg('New user created successfully.');
        fetchUsers();
      }
    } catch (err) {
      setRegisterError(err.response?.data?.message || 'Failed to register user.');
    } finally {
      setRegistering(false);
    }
  };

  const handleSort = (property) => {
    const isAsc = orderBy === property && order === 'asc';
    setOrder(isAsc ? 'desc' : 'asc');
    setOrderBy(property);
  };

  const handleResetFilters = () => {
    setSearchTerm('');
    setRoleFilter('ALL');
    setStatusFilter('ALL');
    setOrderBy('full_name');
    setOrder('asc');
    setPage(0);
  };

  const filteredUsers = useMemo(() => {
    return users.filter((u) => {
      const userRole = u.role || u.role_name || '';
      // Role filter
      if (roleFilter !== 'ALL' && userRole !== roleFilter) {
        return false;
      }
      // Status filter
      if (statusFilter !== 'ALL') {
        const isActive = statusFilter === 'ACTIVE';
        if (u.is_active !== isActive) return false;
      }
      // Search term
      if (searchTerm.trim()) {
        const term = searchTerm.toLowerCase();
        const fullName = `${u.first_name || ''} ${u.last_name || ''}`.toLowerCase();
        const email = (u.email || '').toLowerCase();
        const pubId = (u.public_id || '').toLowerCase();
        if (!fullName.includes(term) && !email.includes(term) && !pubId.includes(term)) {
          return false;
        }
      }
      return true;
    }).sort((a, b) => {
      let valA = '';
      let valB = '';

      if (orderBy === 'full_name') {
        valA = `${a.first_name || ''} ${a.last_name || ''}`.toLowerCase();
        valB = `${b.first_name || ''} ${b.last_name || ''}`.toLowerCase();
      } else if (orderBy === 'email') {
        valA = (a.email || '').toLowerCase();
        valB = (b.email || '').toLowerCase();
      } else if (orderBy === 'role_name') {
        valA = (a.role || a.role_name || '').toLowerCase();
        valB = (b.role || b.role_name || '').toLowerCase();
      } else if (orderBy === 'is_active') {
        valA = a.is_active ? 1 : 0;
        valB = b.is_active ? 1 : 0;
      }

      if (valA < valB) return order === 'asc' ? -1 : 1;
      if (valA > valB) return order === 'asc' ? 1 : -1;
      return 0;
    });
  }, [users, roleFilter, statusFilter, searchTerm, orderBy, order]);

  const paginatedUsers = useMemo(() => {
    const start = page * rowsPerPage;
    return filteredUsers.slice(start, start + rowsPerPage);
  }, [filteredUsers, page, rowsPerPage]);

  const hasActiveFilters = searchTerm.trim() !== '' || roleFilter !== 'ALL' || statusFilter !== 'ALL';

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Box display="flex" alignItems="center" gap={1.5}>
          <AdminPanelSettingsIcon color="primary" sx={{ fontSize: 36 }} />
          <Box>
            <Typography variant="h4" fontWeight="700">
              User & Role Management
            </Typography>
            <Typography variant="body2" color="text.secondary">
              System user account activation, role assignment, and access control
            </Typography>
          </Box>
        </Box>
        <Button
          variant="contained"
          color="primary"
          startIcon={<PersonAddIcon />}
          onClick={() => { setRegisterError(''); setOpenRegister(true); }}
        >
          Register Staff Account
        </Button>
      </Box>

      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>{error}</Alert>}
      {successMsg && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccessMsg('')}>{successMsg}</Alert>}

      {/* Filter Toolbar */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent sx={{ pb: '16px !important' }}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                size="small"
                label="Search staff accounts..."
                placeholder="Name, email, public ID..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setPage(0);
                }}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon fontSize="small" />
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

            <Grid item xs={6} sm={2.5}>
              <TextField
                select
                fullWidth
                size="small"
                label="Filter by Role"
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

            <Grid item xs={6} sm={2.5}>
              <TextField
                select
                fullWidth
                size="small"
                label="Account Status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(0);
                }}
              >
                <MenuItem value="ALL">All Statuses</MenuItem>
                <MenuItem value="ACTIVE">Active Only</MenuItem>
                <MenuItem value="INACTIVE">Deactivated Only</MenuItem>
              </TextField>
            </Grid>

            <Grid item xs={12} sm={3} display="flex" justifyContent="flex-end" alignItems="center" gap={1}>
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
                label={`${filteredUsers.length} of ${users.length} users`}
                size="medium"
                color="primary"
                variant="outlined"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      <TableContainer component={Card} variant="outlined">
        <Table>
          <TableHead sx={{ bgcolor: 'action.hover' }}>
            <TableRow>
              <TableCell fontWeight="700">Public User ID</TableCell>
              <TableCell>
                <TableSortLabel
                  active={orderBy === 'full_name'}
                  direction={orderBy === 'full_name' ? order : 'asc'}
                  onClick={() => handleSort('full_name')}
                >
                  Full Name
                </TableSortLabel>
              </TableCell>
              <TableCell>
                <TableSortLabel
                  active={orderBy === 'email'}
                  direction={orderBy === 'email' ? order : 'asc'}
                  onClick={() => handleSort('email')}
                >
                  Work Email
                </TableSortLabel>
              </TableCell>
              <TableCell>
                <TableSortLabel
                  active={orderBy === 'role_name'}
                  direction={orderBy === 'role_name' ? order : 'asc'}
                  onClick={() => handleSort('role_name')}
                >
                  Assigned Role
                </TableSortLabel>
              </TableCell>
              <TableCell>
                <TableSortLabel
                  active={orderBy === 'is_active'}
                  direction={orderBy === 'is_active' ? order : 'asc'}
                  onClick={() => handleSort('is_active')}
                >
                  Account Status
                </TableSortLabel>
              </TableCell>
              <TableCell align="right" fontWeight="700">Account Action</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={6} align="center" sx={{ py: 4 }}>
                  <CircularProgress size={32} />
                </TableCell>
              </TableRow>
            ) : filteredUsers.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} align="center" sx={{ py: 4 }}>
                  <Typography variant="h6" color="text.secondary" gutterBottom>
                    No user accounts found.
                  </Typography>
                  <Typography variant="body2" color="text.secondary" mb={2}>
                    No staff or patient accounts match your current filter criteria.
                  </Typography>
                  {hasActiveFilters && (
                    <Button variant="outlined" startIcon={<FilterAltOffIcon />} onClick={handleResetFilters}>
                      Clear All Filters
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ) : (
              paginatedUsers.map((u) => {
                const isSelf = currentUser && u.email?.toLowerCase() === currentUser.email?.toLowerCase();
                const userRole = u.role || u.role_name || 'UNKNOWN';
                return (
                  <TableRow key={u.public_id} hover>
                    <TableCell fontFamily="monospace" fontWeight="700">#{u.public_id?.substring(0, 8)}</TableCell>
                    <TableCell fontWeight="600">{u.first_name} {u.last_name} {isSelf && '(You)'}</TableCell>
                    <TableCell>{u.email}</TableCell>
                    <TableCell>
                      <Chip
                        label={userRole}
                        size="small"
                        color={
                          userRole === 'ADMIN' ? 'error' :
                            userRole === 'DOCTOR' ? 'primary' :
                              userRole === 'NURSE' ? 'info' :
                                userRole === 'PATIENT' ? 'default' : 'secondary'
                        }
                        variant="outlined"
                      />
                    </TableCell>
                    <TableCell>
                      <Chip
                        label={u.is_active ? 'ACTIVE' : 'INACTIVE'}
                        size="small"
                        color={u.is_active ? 'success' : 'default'}
                      />
                    </TableCell>
                    <TableCell align="right">
                      {isSelf ? (
                        <Typography variant="caption" color="text.secondary">Current Admin</Typography>
                      ) : u.is_active ? (
                        <Button
                          size="small"
                          color="error"
                          variant="outlined"
                          startIcon={<BlockIcon />}
                          onClick={() => handleRequestStatusChange(u)}
                        >
                          Deactivate
                        </Button>
                      ) : (
                        <Button
                          size="small"
                          color="success"
                          variant="outlined"
                          startIcon={<CheckCircleIcon />}
                          onClick={() => handleRequestStatusChange(u)}
                        >
                          Activate
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>

        <TablePagination
          rowsPerPageOptions={[10, 25, 50]}
          component="div"
          count={filteredUsers.length}
          rowsPerPage={rowsPerPage}
          page={page}
          onPageChange={(_, newPage) => setPage(newPage)}
          onRowsPerPageChange={(e) => {
            setRowsPerPage(parseInt(e.target.value, 10));
            setPage(0);
          }}
        />
      </TableContainer>

      {/* Register Staff Account Modal */}
      <Dialog open={openRegister} onClose={() => setOpenRegister(false)} maxWidth="sm" fullWidth>
        <DialogTitle fontWeight="700">Register New Staff Account</DialogTitle>
        <Box component="form" onSubmit={handleRegisterUser}>
          <DialogContent dividers>
            {registerError && <Alert severity="error" sx={{ mb: 2 }}>{registerError}</Alert>}
            <Grid container spacing={2}>
              <Grid item xs={6}>
                <TextField label="First Name" fullWidth required value={newUser.first_name} onChange={(e) => setNewUser({ ...newUser, first_name: e.target.value })} />
              </Grid>
              <Grid item xs={6}>
                <TextField label="Last Name" fullWidth required value={newUser.last_name} onChange={(e) => setNewUser({ ...newUser, last_name: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Work Email" type="email" fullWidth required value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} />
              </Grid>
              <Grid item xs={12}>
                <TextField label="Initial Password" type="password" fullWidth required value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} helperText="Minimum 8 characters with at least one letter and one number" />
              </Grid>
              <Grid item xs={12}>
                <TextField select label="Assigned Role" fullWidth required value={newUser.role_name} onChange={(e) => setNewUser({ ...newUser, role_name: e.target.value })}>
                  <MenuItem value="ADMIN">ADMIN (System Administrator)</MenuItem>
                  <MenuItem value="DOCTOR">DOCTOR (Physician)</MenuItem>
                  <MenuItem value="NURSE">NURSE (Clinical Nurse)</MenuItem>
                  <MenuItem value="RECEPTIONIST">RECEPTIONIST (Front Desk &amp; Billing)</MenuItem>
                </TextField>
              </Grid>
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, py: 2 }}>
            <Button onClick={() => setOpenRegister(false)} color="inherit">Cancel</Button>
            <Button type="submit" variant="contained" disabled={registering}>
              {registering ? 'Registering...' : 'Register Account'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* Deactivation Confirmation Modal */}
      <Dialog
        open={Boolean(deactivateTarget)}
        onClose={() => setDeactivateTarget(null)}
        maxWidth="xs"
        fullWidth
      >
        <DialogTitle fontWeight="700">Confirm Account Deactivation</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2">
            Are you sure you want to deactivate the account for <strong>{deactivateTarget?.first_name} {deactivateTarget?.last_name}</strong> ({deactivateTarget?.email})?
          </Typography>
          <Typography variant="caption" color="error" display="block" sx={{ mt: 1.5 }}>
            This will immediately invalidate their active sessions and revoke access to all protected clinical records.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setDeactivateTarget(null)} color="inherit">
            Cancel
          </Button>
          <Button
            onClick={confirmDeactivation}
            color="error"
            variant="contained"
            disabled={deactivating}
          >
            {deactivating ? 'Deactivating...' : 'Confirm Deactivation'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};
