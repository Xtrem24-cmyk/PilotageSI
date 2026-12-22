import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/auth/AuthContext";
import { SisProvider } from "@/hooks/useSis";
import ErrorBoundary from "@/components/ErrorBoundary";
import Layout from "@/components/Layout";
import Login from "@/pages/Login";
import DashboardGlobal from "@/pages/DashboardGlobal";
import DashboardDirection from "@/pages/DashboardDirection";
import PlanActions from "@/pages/PlanActions";
import Projets from "@/pages/Projets";
import ProjetDetail from "@/pages/ProjetDetail";
import Conformite from "@/pages/Conformite";
import Has from "@/pages/Has";
import Risques from "@/pages/Risques";
import Ged from "@/pages/Ged";
import Preuves from "@/pages/Preuves";
import Cartographie from "@/pages/Cartographie";
import Audits from "@/pages/Audits";
import Admin from "@/pages/Admin";
import Rgpd from "@/pages/Rgpd";
import Veille from "@/pages/Veille";
import BlueKango from "@/pages/BlueKango";
import ActionDetail from "@/pages/ActionDetail";
import SuiviProjets from "@/pages/SuiviProjets";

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
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Protege />}>
          <Route path="/" element={<DashboardGlobal />} />
          <Route path="/direction" element={<DashboardDirection />} />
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
      </AuthProvider>
    </ErrorBoundary>
  );
}
