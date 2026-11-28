import React, { useState, useEffect } from 'react';
import {
  Box, Card, CardContent, Typography, Grid, Button, TextField,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  IconButton, Chip, Divider, Alert, Paper, MenuItem, Switch, FormControlLabel
} from '@mui/material';
import ReceiptLongIcon from '@mui/icons-material/ReceiptLong';
import AddCircleIcon from '@mui/icons-material/AddCircle';
import DeleteIcon from '@mui/icons-material/Delete';
import ShieldIcon from '@mui/icons-material/Shield';
import PrintIcon from '@mui/icons-material/Print';
import VisibilityIcon from '@mui/icons-material/Visibility';
import VisibilityOffIcon from '@mui/icons-material/VisibilityOff';
import api from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { PrintableBillModal } from '../components/PrintableBillModal';

const CHARGE_CATEGORIES = ['Consultation', 'Treatment', 'Medication', 'Laboratory', 'Other'];

const DEFAULT_ITEMS = [
  { category: 'Consultation', item_name: 'Consultation Charges', quantity: 1, unit_price: 500 },
  { category: 'Treatment', item_name: 'Treatment / Procedure', quantity: 1, unit_price: 2000 },
  { category: 'Medication', item_name: 'Medications', quantity: 1, unit_price: 500 },
  { category: 'Laboratory', item_name: 'Laboratory Tests', quantity: 1, unit_price: 800 },
];

const newIdempotencyKey = () => (
  typeof crypto !== 'undefined' && crypto.randomUUID
    ? crypto.randomUUID()
    : `bill-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
);

const formatMoney = (val, masked) => (
  masked ? '₹****' : `₹${Number(val || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
);

export const BillingPage = () => {
  const { role } = useAuth();

  const [patients, setPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState('');
  const [patientDetails, setPatientDetails] = useState(null);
  const [patientAppointments, setPatientAppointments] = useState([]);
  const [billingHistory, setBillingHistory] = useState([]);
  const [loadingPatients, setLoadingPatients] = useState(true);

  // Section 1: Generate Bill State
  const [selectedAppointmentId, setSelectedAppointmentId] = useState('');
  const [items, setItems] = useState(DEFAULT_ITEMS);
  const [hasInsurance, setHasInsurance] = useState(false);
  const [insuranceProvider, setInsuranceProvider] = useState('');
  const [policyNumber, setPolicyNumber] = useState('');
  const [approvedAmount, setApprovedAmount] = useState(0);
  const [claimReference, setClaimReference] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('CASH');
  const [paymentStatus, setPaymentStatus] = useState('PAID');
  const [transactionRef, setTransactionRef] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey);
  const [savingBill, setSavingBill] = useState(false);
  const [lastGeneratedBill, setLastGeneratedBill] = useState(null);

  // Section 3: History & Print State
  const [maskFinancials, setMaskFinancials] = useState(false);
  const [printBill, setPrintBill] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchPatients = async () => {
    setLoadingPatients(true);
    try {
      const res = await api.get('/patients?per_page=500');
      if (res.data?.status === 'success') {
        const list = res.data.data || [];
        setPatients(list);
        if (list.length > 0 && !selectedPatientId) {
          setSelectedPatientId(list[0].public_id);
        }
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to fetch patients.');
    } finally {
      setLoadingPatients(false);
    }
  };

  const fetchPatientBillingData = async (patientPublicId) => {
    if (!patientPublicId) return;
    setError('');
    try {
      const [patRes, billRes, aptRes] = await Promise.allSettled([
        api.get(`/patients/${patientPublicId}`),
        api.get(`/billing/patient/${patientPublicId}`),
        api.get('/appointments'),
      ]);

      if (patRes.status === 'fulfilled' && patRes.value.data?.status === 'success') {
        const pat = patRes.value.data.data;
        setPatientDetails(pat);
        const hasPatIns = Boolean(pat.insurance_provider || pat.policy_number);
        setHasInsurance(hasPatIns);
        setInsuranceProvider(pat.insurance_provider || '');
        setPolicyNumber(pat.policy_number || '');
      }

      if (billRes.status === 'fulfilled' && billRes.value.data?.status === 'success') {
        setBillingHistory(billRes.value.data.data || []);
      }

      if (aptRes.status === 'fulfilled' && aptRes.value.data?.status === 'success') {
        const allApts = aptRes.value.data.data || [];
        setPatientAppointments(allApts.filter((a) => a.patient_public_id === patientPublicId));
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load patient billing data.');
    }
  };

  useEffect(() => {
    fetchPatients();
  }, []);

  useEffect(() => {
    if (selectedPatientId) {
      setSelectedAppointmentId('');
      setApprovedAmount(0);
      setClaimReference('');
      setTransactionRef('');
      setLastGeneratedBill(null);
      setIdempotencyKey(newIdempotencyKey());
      fetchPatientBillingData(selectedPatientId);
    }
  }, [selectedPatientId]);

  const handleItemChange = (index, field, value) => {
    const updated = [...items];
    updated[index][field] = (field === 'item_name' || field === 'category') ? value : Math.max(0, Number(value));
    setItems(updated);
  };

  const totalBill = items.reduce((sum, item) => sum + (Number(item.quantity || 0) * Number(item.unit_price || 0)), 0);
  const effectiveApproved = hasInsurance ? Math.min(totalBill, Math.max(0, Number(approvedAmount || 0))) : 0;
  const patientPayable = Math.max(0, totalBill - effectiveApproved);

  const handleGenerateBill = async (e) => {
    e.preventDefault();
    if (hasInsurance && Number(approvedAmount) > totalBill) {
      setError('Insurance-approved amount cannot exceed total bill amount.');
      return;
    }
    setSavingBill(true);
    setError('');
    setSuccess('');
    try {
      const payload = {
        patient_public_id: selectedPatientId,
        appointment_public_id: selectedAppointmentId || null,
        idempotency_key: idempotencyKey,
        items,
        has_insurance: hasInsurance,
        insurance_provider: hasInsurance ? (insuranceProvider || null) : null,
        policy_number: hasInsurance ? (policyNumber || null) : null,
        approved_amount: hasInsurance ? Number(approvedAmount || 0) : 0,
        claim_reference: hasInsurance ? (claimReference || null) : null,
        payment_method: paymentMethod,
        payment_status: paymentStatus,
        transaction_ref: transactionRef || null,
      };
      const res = await api.post('/billing', payload);
      if (res.data?.status === 'success') {
        const created = res.data.data;
        setLastGeneratedBill(created);
        setSuccess(`Bill ${created.bill_number} saved successfully.`);
        setIdempotencyKey(newIdempotencyKey());
        fetchPatientBillingData(selectedPatientId);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to save hospital bill.');
    } finally {
      setSavingBill(false);
    }
  };

  const handleUpdatePaymentStatus = async (billPublicId, newStatus) => {
    setError('');
    try {
      const res = await api.patch(`/billing/${billPublicId}/payment-status`, { payment_status: newStatus });
      if (res.data?.status === 'success') {
        setSuccess('Payment status updated.');
        fetchPatientBillingData(selectedPatientId);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to update payment status.');
    }
  };

  const latestInsuredBill = billingHistory.find((b) => b.has_insurance) || null;

  return (
    <Box>
      {/* Header */}
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3} flexWrap="wrap" gap={2}>
        <Box display="flex" alignItems="center" gap={1.5}>
          <ReceiptLongIcon color="primary" sx={{ fontSize: 36 }} />
          <Box>
            <Typography variant="h4" fontWeight="700">
              Insurance &amp; Hospital Billing
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Generate hospital bills with optional cashless insurance and print A4 invoices ({role})
            </Typography>
          </Box>
        </Box>
        <Box display="flex" gap={1} alignItems="center">
          <Button
            size="small"
            variant="outlined"
            startIcon={maskFinancials ? <VisibilityIcon /> : <VisibilityOffIcon />}
            onClick={() => setMaskFinancials((prev) => !prev)}
          >
            {maskFinancials ? 'Show Amounts' : 'Mask Amounts'}
          </Button>
          <Chip icon={<ShieldIcon />} label="AES-256-GCM Encrypted" color="secondary" size="small" />
        </Box>
      </Box>

      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>{error}</Alert>}
      {success && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccess('')}>{success}</Alert>}

      {/* SECTION 1: Generate Bill */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent component="form" onSubmit={handleGenerateBill}>
          <Typography variant="h6" fontWeight="700" gutterBottom>
            1. Generate Bill
          </Typography>
          <Divider sx={{ mb: 2 }} />

          <Grid container spacing={2} mb={2}>
            <Grid item xs={12} md={6}>
              <TextField
                select
                fullWidth
                size="small"
                label="Select Patient"
                value={selectedPatientId}
                onChange={(e) => setSelectedPatientId(e.target.value)}
                disabled={loadingPatients}
              >
                {patients.map((p) => (
                  <MenuItem key={p.public_id} value={p.public_id}>
                    {p.first_name} {p.last_name} (#{p.public_id.substring(0, 8)}) {p.insurance_provider ? `• ${p.insurance_provider}` : ''}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12} md={6}>
              <TextField
                select
                fullWidth
                size="small"
                label="Doctor / Appointment (Optional)"
                value={selectedAppointmentId}
                onChange={(e) => setSelectedAppointmentId(e.target.value)}
              >
                <MenuItem value="">Walk-in / General Bill</MenuItem>
                {patientAppointments.map((a) => (
                  <MenuItem key={a.public_id} value={a.public_id}>
                    {a.doctor_name} • {new Date(a.appointment_date).toLocaleDateString()} ({a.status})
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
          </Grid>

          {/* Itemized Charges */}
          <Box display="flex" justifyContent="space-between" alignItems="center" mb={1}>
            <Typography variant="subtitle2" fontWeight="700">Itemized Charges</Typography>
            <Button startIcon={<AddCircleIcon />} onClick={() => setItems([...items, { category: 'Other', item_name: '', quantity: 1, unit_price: 0 }])} size="small">
              Add Charge
            </Button>
          </Box>
          <TableContainer component={Paper} variant="outlined" sx={{ mb: 2 }}>
            <Table size="small">
              <TableHead sx={{ bgcolor: 'action.hover' }}>
                <TableRow>
                  <TableCell>Category</TableCell>
                  <TableCell>Description</TableCell>
                  <TableCell width="85">Qty</TableCell>
                  <TableCell width="120">Rate (₹)</TableCell>
                  <TableCell align="right" width="120">Amount (₹)</TableCell>
                  <TableCell width="50" />
                </TableRow>
              </TableHead>
              <TableBody>
                {items.map((item, index) => {
                  const itemAmount = Number(item.quantity || 0) * Number(item.unit_price || 0);
                  return (
                    <TableRow key={index}>
                      <TableCell>
                        <TextField
                          select
                          size="small"
                          fullWidth
                          value={item.category || 'Other'}
                          onChange={(e) => handleItemChange(index, 'category', e.target.value)}
                        >
                          {CHARGE_CATEGORIES.map((c) => <MenuItem key={c} value={c}>{c}</MenuItem>)}
                        </TextField>
                      </TableCell>
                      <TableCell>
                        <TextField
                          size="small"
                          fullWidth
                          required
                          value={item.item_name}
                          onChange={(e) => handleItemChange(index, 'item_name', e.target.value)}
                        />
                      </TableCell>
                      <TableCell>
                        <TextField
                          size="small"
                          type="number"
                          value={item.quantity}
                          onChange={(e) => handleItemChange(index, 'quantity', e.target.value)}
                          inputProps={{ min: 1 }}
                        />
                      </TableCell>
                      <TableCell>
                        <TextField
                          size="small"
                          type="number"
                          value={item.unit_price}
                          onChange={(e) => handleItemChange(index, 'unit_price', e.target.value)}
                          inputProps={{ min: 0, step: '0.01' }}
                        />
                      </TableCell>
                      <TableCell align="right">
                        <Typography variant="body2" fontWeight="700">₹{itemAmount.toLocaleString()}</Typography>
                      </TableCell>
                      <TableCell>
                        <IconButton size="small" color="error" onClick={() => setItems(items.filter((_, i) => i !== index))}>
                          <DeleteIcon fontSize="small" />
                        </IconButton>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>

          {/* Optional Cashless Insurance */}
          <FormControlLabel
            control={<Switch checked={hasInsurance} onChange={(e) => setHasInsurance(e.target.checked)} />}
            label="Apply Cashless Health Insurance (Optional)"
            sx={{ mb: 1.5 }}
          />
          {hasInsurance && (
            <Grid container spacing={2} mb={2}>
              <Grid item xs={12} sm={3}>
                <TextField
                  size="small"
                  fullWidth
                  label="Insurance Provider"
                  value={insuranceProvider}
                  onChange={(e) => setInsuranceProvider(e.target.value)}
                />
              </Grid>
              <Grid item xs={12} sm={3}>
                <TextField
                  size="small"
                  fullWidth
                  label="Policy Number"
                  value={policyNumber}
                  onChange={(e) => setPolicyNumber(e.target.value)}
                />
              </Grid>
              <Grid item xs={12} sm={3}>
                <TextField
                  size="small"
                  fullWidth
                  type="number"
                  label="Insurance-Approved Amount (₹)"
                  value={approvedAmount}
                  onChange={(e) => setApprovedAmount(Math.max(0, Number(e.target.value)))}
                  inputProps={{ min: 0, max: totalBill, step: '0.01' }}
                />
              </Grid>
              <Grid item xs={12} sm={3}>
                <TextField
                  size="small"
                  fullWidth
                  label="Claim Reference (Optional)"
                  value={claimReference}
                  onChange={(e) => setClaimReference(e.target.value)}
                />
              </Grid>
            </Grid>
          )}

          {/* Payment Information & Totals */}
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} sm={3}>
              <TextField
                select
                size="small"
                fullWidth
                label="Payment Method"
                value={paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value)}
              >
                <MenuItem value="CASH">Cash</MenuItem>
                <MenuItem value="UPI">UPI</MenuItem>
                <MenuItem value="CARD">Card</MenuItem>
                {hasInsurance && <MenuItem value="INSURANCE">Cashless Insurance</MenuItem>}
              </TextField>
            </Grid>
            <Grid item xs={12} sm={3}>
              <TextField
                select
                size="small"
                fullWidth
                label="Payment Status"
                value={paymentStatus}
                onChange={(e) => setPaymentStatus(e.target.value)}
              >
                <MenuItem value="PAID">PAID</MenuItem>
                <MenuItem value="PARTIAL">PARTIAL</MenuItem>
                <MenuItem value="PENDING">PENDING</MenuItem>
              </TextField>
            </Grid>
            <Grid item xs={12} sm={3}>
              <TextField
                size="small"
                fullWidth
                label="Transaction Ref (Optional)"
                value={transactionRef}
                onChange={(e) => setTransactionRef(e.target.value)}
              />
            </Grid>
            <Grid item xs={12} sm={3}>
              <Paper variant="outlined" sx={{ p: 1.5, borderColor: 'primary.main' }}>
                <Typography variant="caption" color="text.secondary" display="block">
                  Total: <strong>₹{totalBill.toLocaleString()}</strong> {hasInsurance ? `• Insurer: ₹${effectiveApproved.toLocaleString()}` : ''}
                </Typography>
                <Typography variant="subtitle1" fontWeight="800" color="primary">
                  Patient Payable: ₹{patientPayable.toLocaleString()}
                </Typography>
              </Paper>
            </Grid>
          </Grid>

          <Box display="flex" gap={1.5} justifyContent="flex-end" mt={2.5}>
            {lastGeneratedBill && (
              <Button variant="outlined" startIcon={<PrintIcon />} onClick={() => setPrintBill(lastGeneratedBill)}>
                Print Bill ({lastGeneratedBill.bill_number})
              </Button>
            )}
            <Button type="submit" variant="contained" disabled={savingBill || items.length === 0}>
              {savingBill ? 'Saving Bill...' : 'Save Bill'}
            </Button>
          </Box>
        </CardContent>
      </Card>

      {/* SECTION 2: Insurance Details */}
      <Card variant="outlined" sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" fontWeight="700" gutterBottom>
            2. Insurance Details
          </Typography>
          <Divider sx={{ mb: 2 }} />
          <Grid container spacing={2}>
            <Grid item xs={6} sm={3}>
              <Typography variant="caption" color="text.secondary">PATIENT</Typography>
              <Typography variant="body2" fontWeight="700">
                {patientDetails ? `${patientDetails.first_name} ${patientDetails.last_name}` : '—'}
              </Typography>
            </Grid>
            <Grid item xs={6} sm={3}>
              <Typography variant="caption" color="text.secondary">INSURANCE PROVIDER</Typography>
              <Typography variant="body2">
                {latestInsuredBill?.insurance_provider || patientDetails?.insurance_provider || 'No Insurance Recorded'}
              </Typography>
            </Grid>
            <Grid item xs={6} sm={3}>
              <Typography variant="caption" color="text.secondary">POLICY NUMBER</Typography>
              <Typography variant="body2">
                {maskFinancials ? '****' : (latestInsuredBill?.policy_number || patientDetails?.policy_number || '—')}
              </Typography>
            </Grid>
            <Grid item xs={6} sm={3}>
              <Typography variant="caption" color="text.secondary">LATEST CLAIM / PAYMENT STATUS</Typography>
              <Typography variant="body2" fontWeight="600">
                {latestInsuredBill ? `${latestInsuredBill.claim_status} • ${latestInsuredBill.payment_status}` : 'N/A'}
              </Typography>
            </Grid>
            {latestInsuredBill && (
              <>
                <Grid item xs={4}>
                  <Typography variant="caption" color="text.secondary">APPROVED AMOUNT</Typography>
                  <Typography variant="body2" fontWeight="700" color="success.main">
                    {formatMoney(latestInsuredBill.approved_amount, maskFinancials)}
                  </Typography>
                </Grid>
                <Grid item xs={4}>
                  <Typography variant="caption" color="text.secondary">PATIENT PAYABLE</Typography>
                  <Typography variant="body2" fontWeight="700" color="primary.main">
                    {formatMoney(latestInsuredBill.patient_payable, maskFinancials)}
                  </Typography>
                </Grid>
                <Grid item xs={4}>
                  <Typography variant="caption" color="text.secondary">CLAIM REFERENCE</Typography>
                  <Typography variant="body2">{latestInsuredBill.claim_reference || '—'}</Typography>
                </Grid>
              </>
            )}
          </Grid>
        </CardContent>
      </Card>

      {/* SECTION 3: Bill History */}
      <Card variant="outlined">
        <CardContent>
          <Typography variant="h6" fontWeight="700" gutterBottom>
            3. Bill History ({billingHistory.length})
          </Typography>
          <Divider sx={{ mb: 2 }} />
          {billingHistory.length === 0 ? (
            <Alert severity="info">No bills generated yet for this patient.</Alert>
          ) : (
            <TableContainer>
              <Table size="small">
                <TableHead sx={{ bgcolor: 'action.hover' }}>
                  <TableRow>
                    <TableCell><strong>Bill Number</strong></TableCell>
                    <TableCell><strong>Patient</strong></TableCell>
                    <TableCell><strong>Bill Date</strong></TableCell>
                    <TableCell align="right"><strong>Total</strong></TableCell>
                    <TableCell align="right"><strong>Insurance</strong></TableCell>
                    <TableCell align="right"><strong>Patient Payable</strong></TableCell>
                    <TableCell><strong>Payment Status</strong></TableCell>
                    <TableCell align="right"><strong>Actions</strong></TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {billingHistory.map((st) => (
                    <TableRow key={st.public_id} hover>
                      <TableCell sx={{ fontFamily: 'monospace', fontWeight: 700 }}>{st.bill_number}</TableCell>
                      <TableCell>{st.patient_name}</TableCell>
                      <TableCell>{st.created_at ? new Date(st.created_at).toLocaleDateString() : '—'}</TableCell>
                      <TableCell align="right">{formatMoney(st.total_bill, maskFinancials)}</TableCell>
                      <TableCell align="right">{formatMoney(st.approved_amount, maskFinancials)}</TableCell>
                      <TableCell align="right" sx={{ fontWeight: 700 }}>{formatMoney(st.patient_payable, maskFinancials)}</TableCell>
                      <TableCell>
                        <TextField
                          select
                          size="small"
                          value={st.payment_status || 'PENDING'}
                          onChange={(e) => handleUpdatePaymentStatus(st.public_id, e.target.value)}
                          sx={{ minWidth: 110 }}
                        >
                          <MenuItem value="PAID">PAID</MenuItem>
                          <MenuItem value="PARTIAL">PARTIAL</MenuItem>
                          <MenuItem value="PENDING">PENDING</MenuItem>
                        </TextField>
                      </TableCell>
                      <TableCell align="right">
                        <Box display="flex" gap={1} justifyContent="flex-end">
                          <Button size="small" variant="outlined" onClick={() => setPrintBill(st)}>
                            View Bill
                          </Button>
                          <Button size="small" variant="contained" startIcon={<PrintIcon />} onClick={() => setPrintBill(st)}>
                            Print Bill
                          </Button>
                        </Box>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </CardContent>
      </Card>

      <PrintableBillModal bill={printBill} open={Boolean(printBill)} onClose={() => setPrintBill(null)} />
    </Box>
  );
};
