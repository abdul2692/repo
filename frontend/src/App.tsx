import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Analytics } from "@vercel/analytics/react";
import { Navbar } from "./components/Navbar";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AnalyzeProgressPage } from "./pages/AnalyzeProgressPage";
import { AuthPage } from "./pages/AuthPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LandingPage } from "./pages/LandingPage";
import { PricingPage } from "./pages/PricingPage";
import { QuestionsPage } from "./pages/QuestionsPage";
import { RepoOverviewPage } from "./pages/RepoOverviewPage";
import { SandboxPage } from "./pages/SandboxPage";

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
            <Navbar />
            <main>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/auth" element={<AuthPage />} />
                <Route path="/login" element={<Navigate to="/auth" replace />} />
                <Route path="/signup" element={<Navigate to="/auth?mode=signup" replace />} />
                <Route path="/pricing" element={<PricingPage />} />
                <Route path="/billing" element={<Navigate to="/pricing" replace />} />

                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/repos/:id/progress"
                  element={
                    <ProtectedRoute>
                      <AnalyzeProgressPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/repos/:id"
                  element={
                    <ProtectedRoute>
                      <RepoOverviewPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/repos/:id/questions"
                  element={
                    <ProtectedRoute>
                      <QuestionsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/exercises/:id"
                  element={
                    <ProtectedRoute>
                      <SandboxPage />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </main>
            <Analytics />
          </div>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
