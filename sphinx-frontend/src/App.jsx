import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeContextProvider } from './contexts/ThemeContext';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { MainLayout } from './layouts/MainLayout';
import { AuthLayout } from './layouts/AuthLayout';

import { LoginPage } from './pages/LoginPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { RegisterPatientPage } from './pages/RegisterPatientPage';
import { PatientPortalLandingPage } from './pages/PatientPortalLandingPage';
import { DashboardPage } from './pages/DashboardPage';
import { SecureSearchPage } from './pages/SecureSearchPage';
import { PatientsPage } from './pages/PatientsPage';
import { PatientDetailPage } from './pages/PatientDetailPage';
import { MedicalRecordsPage } from './pages/MedicalRecordsPage';
import { AppointmentsPage } from './pages/AppointmentsPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { UserManagementPage } from './pages/UserManagementPage';
import { ProfilePage } from './pages/ProfilePage';
import { PatientAccountPage } from './pages/PatientAccountPage';
import { PatientRecordsPage } from './pages/PatientRecordsPage';
import { PatientAppointmentsPage } from './pages/PatientAppointmentsPage';
import { PatientNotificationsPage } from './pages/PatientNotificationsPage';
import { BillingPage } from './pages/BillingPage';
import { NotFoundPage } from './pages/ErrorPages';

// Dynamic role-aware landing redirect
const RootRedirect = () => {
  const { role } = useAuth();
  if (role === 'PATIENT') {
    return <Navigate to="/patient-portal" replace />;
  }
  return <Navigate to="/dashboard" replace />;
};

// Safe profile route ensuring Patients reach their account page and staff reach their profile
const ProfileRoute = () => {
  const { role } = useAuth();
  if (role === 'PATIENT') {
    return <Navigate to="/patient-portal/account" replace />;
  }
  return <ProfilePage />;
};

export const App = () => {
  return (
    <ThemeContextProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
              {/* Public Auth Routes */}
              <Route element={<AuthLayout />}>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                <Route path="/reset-password" element={<ResetPasswordPage />} />
                <Route path="/register-patient" element={<RegisterPatientPage />} />
              </Route>

              {/* General Root Entrypoint for Authenticated Users */}
              <Route element={<ProtectedRoute />}>
                <Route path="/" element={<RootRedirect />} />
              </Route>

              {/* Patient Portal (Role PATIENT only — isolated from staff routes) */}
              <Route element={<ProtectedRoute allowedRoles={['PATIENT']} />}>
                <Route element={<MainLayout />}>
                  <Route path="/patient-portal" element={<PatientPortalLandingPage />} />
                  <Route path="/patient-portal/records" element={<PatientRecordsPage />} />
                  <Route path="/patient-portal/appointments" element={<PatientAppointmentsPage />} />
                  <Route path="/patient-portal/notifications" element={<PatientNotificationsPage />} />
                  <Route path="/patient-portal/account" element={<PatientAccountPage />} />
                  <Route path="/patient-profile" element={<Navigate to="/patient-portal/account" replace />} />
                </Route>
              </Route>

              {/* Shared Authenticated Account / Profile Routing */}
              <Route element={<ProtectedRoute />}>
                <Route element={<MainLayout />}>
                  <Route path="/profile" element={<ProfileRoute />} />
                </Route>
              </Route>

              {/* Protected Staff Application Routes (4 clinical & administrative staff roles) */}
              <Route element={<ProtectedRoute allowedRoles={['ADMIN', 'DOCTOR', 'NURSE', 'RECEPTIONIST']} />}>
                <Route element={<MainLayout />}>
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/patients" element={<PatientsPage />} />
                  <Route path="/patients/:id" element={<PatientDetailPage />} />
                  <Route path="/appointments" element={<AppointmentsPage />} />

                  {/* Cryptographic Search (Doctor & Nurse only) */}
                  <Route element={<ProtectedRoute allowedRoles={['DOCTOR', 'NURSE']} />}>
                    <Route path="/search" element={<SecureSearchPage />} />
                  </Route>

                  {/* Medical Records (Doctor & Nurse) */}
                  <Route element={<ProtectedRoute allowedRoles={['DOCTOR', 'NURSE']} />}>
                    <Route path="/medical-records" element={<MedicalRecordsPage />} />
                  </Route>

                  {/* Receptionist Integrated Insurance & Billing Workflow */}
                  <Route element={<ProtectedRoute allowedRoles={['RECEPTIONIST']} />}>
                    <Route path="/billing" element={<BillingPage />} />
                  </Route>

                  {/* Admin Only Routes */}
                  <Route element={<ProtectedRoute allowedRoles={['ADMIN']} />}>
                    <Route path="/audit-logs" element={<AuditLogsPage />} />
                    <Route path="/users" element={<UserManagementPage />} />
                  </Route>
                </Route>
              </Route>

              {/* Catch-all 404 Route */}
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </BrowserRouter>
      </AuthProvider>
    </ThemeContextProvider>
  );
};

export default App;
