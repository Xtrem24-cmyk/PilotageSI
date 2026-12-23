import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/auth/AuthContext";
import { SisProvider } from "@/hooks/useSis";
import ErrorBoundary from "@/components/ErrorBoundary";
import Layout from "@/components/Layout";
import Login from "@/pages/Login";
import { Spinner } from "@/components/ui";

// Code-splitting : chaque page est chargée à la demande (React.lazy), ce qui
// divise le poids du bundle initial et supprime l'avertissement Vite sur les
// chunks. Le login reste en chargement immédiat (première page vue).
const DashboardGlobal = lazy(() => import("@/pages/DashboardGlobal"));
const DashboardDirection = lazy(() => import("@/pages/DashboardDirection"));
const Alertes = lazy(() => import("@/pages/Alertes"));
const PlanActions = lazy(() => import("@/pages/PlanActions"));
const Projets = lazy(() => import("@/pages/Projets"));
const ProjetDetail = lazy(() => import("@/pages/ProjetDetail"));
const Conformite = lazy(() => import("@/pages/Conformite"));
const Has = lazy(() => import("@/pages/Has"));
const Risques = lazy(() => import("@/pages/Risques"));
const Ged = lazy(() => import("@/pages/Ged"));
const Preuves = lazy(() => import("@/pages/Preuves"));
const Cartographie = lazy(() => import("@/pages/Cartographie"));
const Audits = lazy(() => import("@/pages/Audits"));
const Admin = lazy(() => import("@/pages/Admin"));
const Rgpd = lazy(() => import("@/pages/Rgpd"));
const Veille = lazy(() => import("@/pages/Veille"));
const BlueKango = lazy(() => import("@/pages/BlueKango"));
const ActionDetail = lazy(() => import("@/pages/ActionDetail"));
const SuiviProjets = lazy(() => import("@/pages/SuiviProjets"));

function Protege() {
  const { me, charge } = useAuth();
  if (charge) return <div className="p-10 text-center text-slate-400">Chargement…</div>;
  if (!me) return <Navigate to="/login" replace />;
  return (
    <SisProvider>
      <Layout />
    </SisProvider>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
      <Suspense fallback={<div className="flex min-h-screen items-center justify-center"><Spinner /></div>}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Protege />}>
            <Route path="/" element={<DashboardGlobal />} />
            <Route path="/direction" element={<DashboardDirection />} />
            <Route path="/alertes" element={<Alertes />} />
            <Route path="/actions" element={<PlanActions />} />
            <Route path="/projets" element={<Projets />} />
            <Route path="/projets/:id" element={<ProjetDetail />} />
            <Route path="/conformite" element={<Conformite />} />
            <Route path="/has" element={<Has />} />
            <Route path="/risques" element={<Risques />} />
            <Route path="/ged" element={<Ged />} />
            <Route path="/preuves" element={<Preuves />} />
            <Route path="/cartographie" element={<Cartographie />} />
            <Route path="/audits" element={<Audits />} />
            <Route path="/admin" element={<Admin />} />
            <Route path="/rgpd" element={<Rgpd />} />
            <Route path="/veille" element={<Veille />} />
            <Route path="/bluekango" element={<BlueKango />} />
            <Route path="/bluekango/:id" element={<ActionDetail />} />
            <Route path="/suivi-projets" element={<SuiviProjets />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
      </AuthProvider>
    </ErrorBoundary>
  );
}
