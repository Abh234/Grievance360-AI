import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { ProtectedRoute } from './components/ProtectedRoute'

import { HomePage } from './pages/public/HomePage'
import { LoginPage } from './pages/public/LoginPage'
import { RegisterPage } from './pages/public/RegisterPage'
import { VerifyOtpPage } from './pages/public/VerifyOtpPage'
import { TrackPublicPage } from './pages/public/TrackPublicPage'
import { AboutPage, ContactPage, ServicesPage } from './pages/public/StaticInfoPages'

import { CitizenDashboard } from './pages/citizen/CitizenDashboard'
import { CitizenSubmitPage } from './pages/citizen/CitizenSubmitPage'
import { CitizenChatPage } from './pages/citizen/CitizenChatPage'
import {
  CitizenComplaintsPage,
  CitizenFeedbackPage,
  CitizenNotificationsPage,
  CitizenProfilePage,
  CitizenTrackPage,
} from './pages/citizen/CitizenPages'

import { OfficerDashboard } from './pages/officer/OfficerDashboard'
import {
  OfficerCaseDetailPage,
  OfficerComplaintsPage,
  OfficerEscalationsPage,
  OfficerIncidentsPage,
  OfficerProfilePage,
  OfficerReviewQueuePage,
} from './pages/officer/OfficerPages'

import { AdminDashboard } from './pages/admin/AdminDashboard'
import { IntegrityCommandCenterPage } from './pages/shared/IntegrityCommandCenterPage'
import { WhatsAppBotPage } from './pages/citizen/WhatsAppBotPage'
import {
  AdminAgentsPage,
  AdminAuditPage,
  AdminCategoriesPage,
  AdminDepartmentsPage,
  AdminPoliciesPage,
  AdminSettingsPage,
  AdminSlaPage,
  AdminUsersPage,
} from './pages/admin/AdminPages'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Portal */}
          <Route path="/" element={<HomePage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/services" element={<ServicesPage />} />
          <Route path="/contact" element={<ContactPage />} />
          <Route path="/track" element={<TrackPublicPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify-otp" element={<VerifyOtpPage />} />

          {/* Citizen Portal */}
          <Route path="/citizen/dashboard" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenDashboard /></ProtectedRoute>} />
          <Route path="/citizen/submit" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenSubmitPage /></ProtectedRoute>} />
          <Route path="/citizen/chat" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenChatPage /></ProtectedRoute>} />
          <Route path="/citizen/complaints" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenComplaintsPage /></ProtectedRoute>} />
          <Route path="/citizen/track/:reference" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenTrackPage /></ProtectedRoute>} />
          <Route path="/citizen/notifications" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenNotificationsPage /></ProtectedRoute>} />
          <Route path="/citizen/feedback" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenFeedbackPage /></ProtectedRoute>} />
          <Route path="/citizen/profile" element={<ProtectedRoute allowedRoles={['CITIZEN']}><CitizenProfilePage /></ProtectedRoute>} />

          {/* Officer Portal */}
          <Route path="/officer/dashboard" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerDashboard /></ProtectedRoute>} />
          <Route path="/officer/complaints" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerComplaintsPage /></ProtectedRoute>} />
          <Route path="/officer/complaints/:id" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerCaseDetailPage /></ProtectedRoute>} />
          <Route path="/officer/review" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerReviewQueuePage /></ProtectedRoute>} />
          <Route path="/officer/incidents" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerIncidentsPage /></ProtectedRoute>} />
          <Route path="/officer/escalations" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerEscalationsPage /></ProtectedRoute>} />
          <Route path="/officer/reports" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerDashboard /></ProtectedRoute>} />
          <Route path="/officer/profile" element={<ProtectedRoute allowedRoles={['OFFICER', 'ADMIN']}><OfficerProfilePage /></ProtectedRoute>} />

          {/* Admin Portal */}
          <Route path="/admin/dashboard" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminDashboard /></ProtectedRoute>} />
          <Route path="/admin/users" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminUsersPage /></ProtectedRoute>} />
          <Route path="/admin/departments" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminDepartmentsPage /></ProtectedRoute>} />
          <Route path="/admin/categories" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminCategoriesPage /></ProtectedRoute>} />
          <Route path="/admin/policies" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminPoliciesPage /></ProtectedRoute>} />
          <Route path="/admin/slas" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminSlaPage /></ProtectedRoute>} />
          <Route path="/admin/agents" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminAgentsPage /></ProtectedRoute>} />
          <Route path="/admin/analytics" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminDashboard /></ProtectedRoute>} />
          <Route path="/admin/audit" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminAuditPage /></ProtectedRoute>} />
          <Route path="/admin/settings" element={<ProtectedRoute allowedRoles={['ADMIN']}><AdminSettingsPage /></ProtectedRoute>} />

          {/* HackFusion 4.0 Extensions Command Center (All 7 Extensions) */}
          <Route path="/extensions" element={<ProtectedRoute allowedRoles={['CITIZEN', 'OFFICER', 'ADMIN']}><IntegrityCommandCenterPage /></ProtectedRoute>} />
          <Route path="/whatsapp" element={<ProtectedRoute allowedRoles={['CITIZEN', 'OFFICER', 'ADMIN']}><WhatsAppBotPage /></ProtectedRoute>} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
