import { Component, Suspense, lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import DeviceGuard from "./components/DeviceGuard";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";

const KnowledgePage = lazy(() => import("./pages/KnowledgePage"));
const AccountSecurityPage = lazy(() => import("./pages/AccountSecurityPage"));
const AdminDashboardPage = lazy(() => import("./pages/AdminDashboardPage"));
const CasesPage = lazy(() => import("./pages/CasesPage"));
const CaseWorkspacePage = lazy(() => import("./pages/CaseWorkspacePage"));
const ConsultationsPage = lazy(() => import("./pages/ConsultationsPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const FirmTeamPage = lazy(() => import("./pages/FirmTeamPage"));
const HomePage = lazy(() => import("./pages/HomePage"));
const LawyerDiscoveryPage = lazy(() => import("./pages/LawyerDiscoveryPage"));
const LawyerVerificationPage = lazy(() => import("./pages/LawyerVerificationPage"));
const LoginPage = lazy(() => import("./pages/LoginPage"));
const MultilingualPage = lazy(() => import("./pages/MultilingualPage"));
const OnboardingPage = lazy(() => import("./pages/OnboardingPage"));
const RegisterPage = lazy(() => import("./pages/RegisterPage"));
const VerifiedLawyersPage = lazy(() => import("./pages/VerifiedLawyersPage"));

function PageLoader() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="mx-auto max-w-4xl px-4 py-12 text-center text-sm text-slate-500"
    >
      Loading workspace...
    </div>
  );
}

class PageErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }
  static getDerivedStateFromError(err) {
    return { hasError: true, message: err?.message || "Unexpected rendering error." };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="mx-auto mt-12 max-w-lg rounded-xl border border-red-200 bg-red-50 p-6 text-center">
          <h2 className="text-lg font-semibold text-red-800">Something went wrong rendering this page</h2>
          <p className="mt-2 text-sm text-red-700">{this.state.message}</p>
          <button
            type="button"
            onClick={() => {
              this.setState({ hasError: false, message: "" });
              window.location.reload();
            }}
            className="mt-4 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
          >
            Reload Page
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter><DeviceGuard><a className="nv-skip" href="#main-content">Skip to content</a>
        <div className="min-h-screen bg-slate-50">
          <Navbar />
          <main id="main-content" tabIndex={-1}>
            <PageErrorBoundary>
              <Suspense fallback={<PageLoader />}>
              <Routes>
                <Route path="/knowledge" element={<ProtectedRoute allowedRoles={["advocate","senior","junior"]}><KnowledgePage /></ProtectedRoute>} />
                <Route path="/" element={<HomePage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/discover" element={<LawyerDiscoveryPage />} />
                <Route path="/lawyers/verified" element={<VerifiedLawyersPage />} />

                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/consultations"
                  element={
                    <ProtectedRoute>
                      <ConsultationsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/cases"
                  element={
                    <ProtectedRoute allowedRoles={["advocate", "senior", "junior", "admin"]}>
                      <CasesPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/cases/:caseId"
                  element={
                    <ProtectedRoute allowedRoles={["advocate", "senior", "junior", "admin"]}>
                      <CaseWorkspacePage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/firms"
                  element={
                    <ProtectedRoute allowedRoles={["advocate", "senior", "junior", "admin"]}>
                      <FirmTeamPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/multilingual"
                  element={
                    <ProtectedRoute>
                      <MultilingualPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/onboarding"
                  element={
                    <ProtectedRoute allowedRoles={["advocate", "senior", "junior", "admin"]}>
                      <OnboardingPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/account"
                  element={
                    <ProtectedRoute>
                      <AccountSecurityPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/lawyer/verification"
                  element={
                    <ProtectedRoute allowedRoles={["advocate", "senior", "junior"]}>
                      <LawyerVerificationPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={["admin"]}>
                      <AdminDashboardPage />
                    </ProtectedRoute>
                  }
                />
              </Routes>
              </Suspense>
            </PageErrorBoundary>
          </main>
        </div>
      </DeviceGuard></BrowserRouter>
    </AuthProvider>
  );
}
