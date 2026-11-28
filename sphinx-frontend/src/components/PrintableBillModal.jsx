import React from 'react';
import {
  Dialog, DialogTitle, DialogContent, DialogActions, Button, Box, Typography,
  Divider, Table, TableBody, TableCell, TableHead, TableRow, Grid, Chip
} from '@mui/material';
import PrintIcon from '@mui/icons-material/Print';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import api from '../services/api';

const formatINR = (val) => `₹${Number(val || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const PrintableBillModal = ({ bill, open, onClose }) => {
  if (!bill) return null;

  const handlePrint = async () => {
    try {
      await api.post(`/billing/${bill.public_id}/print-audit`);
    } catch {
      // Do not block printing if audit call has transient error
    }
    window.print();
  };

  return (
    <>
      <style>{`
        @media print {
          body * {
            visibility: hidden !important;
          }
          #sphinx-printable-invoice, #sphinx-printable-invoice * {
            visibility: visible !important;
          }
          #sphinx-printable-invoice {
            position: fixed !important;
            left: 0 !important;
            top: 0 !important;
            width: 210mm !important;
            min-height: 297mm !important;
            padding: 14mm !important;
            background: #ffffff !important;
            color: #111827 !important;
            box-shadow: none !important;
          }
          @page {
            size: A4;
            margin: 10mm;
          }
        }
      `}</style>

      <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
        <DialogTitle sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>Hospital Invoice — {bill.bill_number}</span>
          <Chip
            label={`Payment: ${bill.payment_status || 'PENDING'}`}
            size="small"
            color={bill.payment_status === 'PAID' ? 'success' : bill.payment_status === 'PARTIAL' ? 'warning' : 'default'}
          />
        </DialogTitle>
        <DialogContent dividers>
          <Box
            id="sphinx-printable-invoice"
            sx={{
              p: 3,
              bgcolor: '#ffffff',
              color: '#111827',
              borderRadius: 1,
              border: '1px solid #e5e7eb',
            }}
          >
            {/* Hospital Header */}
            <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
              <Box>
                <Typography variant="h5" fontWeight="800" color="#0f172a">
                  SPHINX Healthcare System
                </Typography>
                <Typography variant="body2" color="#475569">
                  Hospital Billing &amp; Cashless Insurance Invoice
                </Typography>
              </Box>
              <Box textAlign="right">
                <Typography variant="subtitle2" fontWeight="700" color="#0f172a">
                  BILL NO: {bill.bill_number}
                </Typography>
                <Typography variant="caption" display="block" color="#475569">
                  Bill Date: {bill.created_at ? new Date(bill.created_at).toLocaleString() : '—'}
                </Typography>
              </Box>
            </Box>

            <Divider sx={{ my: 2, borderColor: '#cbd5e1' }} />

            {/* Patient & Insurance Context */}
            <Grid container spacing={2} mb={2.5}>
              <Grid item xs={6}>
                <Typography variant="caption" fontWeight="700" color="#64748b">PATIENT DETAILS</Typography>
                <Typography variant="body2" fontWeight="700" color="#0f172a">{bill.patient_name}</Typography>
                <Typography variant="caption" display="block" color="#475569">
                  Patient ID: {bill.patient_public_id}
                </Typography>
                {bill.doctor_name && (
                  <Typography variant="caption" display="block" color="#475569">
                    Doctor: {bill.doctor_name}
                  </Typography>
                )}
              </Grid>
              <Grid item xs={6}>
                <Typography variant="caption" fontWeight="700" color="#64748b">PAYMENT &amp; INSURANCE</Typography>
                <Typography variant="body2" fontWeight="600" color="#0f172a">
                  Method: {bill.payment_method || 'CASH'} • Status: {bill.payment_status || 'PENDING'}
                </Typography>
                {bill.transaction_ref && (
                  <Typography variant="caption" display="block" color="#475569">
                    Transaction Ref: {bill.transaction_ref}
                  </Typography>
                )}
                {bill.has_insurance && (
                  <>
                    <Typography variant="caption" display="block" color="#475569">
                      Insurance: {bill.insurance_provider || 'N/A'} {bill.policy_number ? `(Policy: ${bill.policy_number})` : ''}
                    </Typography>
                    {bill.claim_reference && (
                      <Typography variant="caption" display="block" color="#475569">
                        Claim Ref: {bill.claim_reference}
                      </Typography>
                    )}
                  </>
                )}
              </Grid>
            </Grid>

            {/* Itemized Charges Table */}
            <Table size="small" sx={{ mb: 2.5, border: '1px solid #cbd5e1' }}>
              <TableHead sx={{ bgcolor: '#f1f5f9' }}>
                <TableRow>
                  <TableCell sx={{ color: '#0f172a', fontWeight: 700 }}>#</TableCell>
                  <TableCell sx={{ color: '#0f172a', fontWeight: 700 }}>Category</TableCell>
                  <TableCell sx={{ color: '#0f172a', fontWeight: 700 }}>Description</TableCell>
                  <TableCell align="right" sx={{ color: '#0f172a', fontWeight: 700 }}>Qty</TableCell>
                  <TableCell align="right" sx={{ color: '#0f172a', fontWeight: 700 }}>Rate</TableCell>
                  <TableCell align="right" sx={{ color: '#0f172a', fontWeight: 700 }}>Amount</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {(bill.items || []).map((item, idx) => (
                  <TableRow key={idx}>
                    <TableCell sx={{ color: '#1e293b' }}>{idx + 1}</TableCell>
                    <TableCell sx={{ color: '#475569' }}>{item.category || 'General'}</TableCell>
                    <TableCell sx={{ color: '#0f172a', fontWeight: 500 }}>{item.item_name}</TableCell>
                    <TableCell align="right" sx={{ color: '#1e293b' }}>{item.quantity}</TableCell>
                    <TableCell align="right" sx={{ color: '#1e293b' }}>{formatINR(item.unit_price)}</TableCell>
                    <TableCell align="right" sx={{ color: '#0f172a', fontWeight: 600 }}>{formatINR(item.amount)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>

            {/* Totals Breakdown */}
            <Grid container spacing={2} mb={3} justifyContent="flex-end">
              <Grid item xs={12} sm={6}>
                <Box sx={{ p: 1.5, border: '1px solid #cbd5e1', borderRadius: 1, bgcolor: '#f8fafc' }}>
                  <Box display="flex" justifyContent="space-between" mb={0.5}>
                    <Typography variant="body2" color="#475569">Total Bill Amount:</Typography>
                    <Typography variant="body2" fontWeight="700" color="#0f172a">{formatINR(bill.total_bill)}</Typography>
                  </Box>
                  {bill.approved_amount > 0 && (
                    <Box display="flex" justifyContent="space-between" mb={0.5}>
                      <Typography variant="body2" color="#475569">Insurance Contribution:</Typography>
                      <Typography variant="body2" fontWeight="700" color="#15803d">- {formatINR(bill.approved_amount)}</Typography>
                    </Box>
                  )}
                  <Divider sx={{ my: 1, borderColor: '#cbd5e1' }} />
                  <Box display="flex" justifyContent="space-between">
                    <Typography variant="subtitle2" fontWeight="800" color="#0f172a">Patient Payable:</Typography>
                    <Typography variant="subtitle2" fontWeight="800" color="#0369a1">{formatINR(bill.patient_payable)}</Typography>
                  </Box>
                </Box>
              </Grid>
            </Grid>

            <Divider sx={{ my: 2, borderColor: '#cbd5e1' }} />

            <Box display="flex" justifyContent="space-between" alignItems="flex-end" mt={4}>
              <Typography variant="caption" color="#64748b">
                SPHINX Healthcare System • Computer-generated hospital invoice.
              </Typography>
              <Box textAlign="center" minWidth={200}>
                <Box sx={{ borderBottom: '1px solid #64748b', height: 28, mb: 0.5 }} />
                <Typography variant="caption" fontWeight="700" color="#0f172a">
                  Authorized Hospital Signature
                </Typography>
              </Box>
            </Box>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} color="inherit">Close</Button>
          <Button variant="outlined" startIcon={<PictureAsPdfIcon />} onClick={handlePrint}>
            Save as PDF
          </Button>
          <Button variant="contained" startIcon={<PrintIcon />} onClick={handlePrint}>
            Print Bill
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
};
