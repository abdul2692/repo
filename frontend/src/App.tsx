import { Analytics } from "@vercel/analytics/react";
import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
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

const SITE_ORIGIN = "https://repo-six-gamma-77.vercel.app";

function CanonicalTag() {
  const { pathname } = useLocation();

  useEffect(() => {
    const href = pathname === "/" ? `${SITE_ORIGIN}/` : `${SITE_ORIGIN}${pathname}`;
    let link = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) {
      link = document.createElement("link");
      link.rel = "canonical";
      document.head.appendChild(link);
    }
    link.href = href;
  }, [pathname]);

  return null;
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <CanonicalTag />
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
          </div>
        </BrowserRouter>
        <Analytics />
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
