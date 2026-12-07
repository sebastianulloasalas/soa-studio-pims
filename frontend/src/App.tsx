import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { Spinner } from "./components/ui";
import { useAuth } from "./lib/auth";
import Agent from "./pages/Agent";
import Audit from "./pages/Audit";
import Chat from "./pages/Chat";
import Compare from "./pages/Compare";
import Dashboard from "./pages/Dashboard";
import Documents from "./pages/Documents";
import Gaps from "./pages/Gaps";
import GraphPage from "./pages/GraphPage";
import Login from "./pages/Login";
import Projects from "./pages/Projects";
import Search from "./pages/Search";
import Soa from "./pages/Soa";
import Users from "./pages/Users";
import Versions from "./pages/Versions";

export default function App() {
  const { user, loading, isAdmin } = useAuth();
  if (loading) return <Spinner label="Conectando con el servidor…" />;
  if (!user) return <Login />;
  return (
    <HashRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="chat" element={<Chat />} />
          <Route path="graph" element={<GraphPage />} />
          <Route path="soa" element={<Soa />} />
          <Route path="gaps" element={<Gaps />} />
          <Route path="agent" element={<Agent />} />
          <Route path="audit" element={<Audit />} />
          <Route path="compare" element={<Compare />} />
          <Route path="docs" element={<Documents />} />
          <Route path="versions" element={<Versions />} />
          <Route path="search" element={<Search />} />
          <Route path="projects" element={<Projects />} />
          <Route path="users" element={isAdmin ? <Users /> : <Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </HashRouter>
  );
}
