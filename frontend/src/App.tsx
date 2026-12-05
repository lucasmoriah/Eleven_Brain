import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { FonteProvider } from "./components/Fonte";
import { useAuth } from "./auth";
import Login from "./pages/Login";
import Inicio from "./pages/Inicio";
import NovaDemanda from "./pages/NovaDemanda";
import Resultados from "./pages/Resultados";
import Orientacao from "./pages/Orientacao";
import Atualizada from "./pages/Atualizada";
import Historico from "./pages/Historico";
import Caso from "./pages/Caso";
import Indicadores from "./pages/Indicadores";
import Orientacoes from "./pages/Orientacoes";
import Gestao from "./pages/Gestao";
import Chat from "./pages/Chat";
import Juiz from "./pages/Juiz";

export default function App() {
  const { eu, pronto } = useAuth();
  if (!pronto) return null;
  if (!eu) return <Login />;
  return (
    <FonteProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Chat />} />
          <Route path="central" element={<Inicio />} />
          <Route path="nova" element={<NovaDemanda />} />
          <Route path="triagem/:id" element={<Resultados />} />
          <Route path="triagem/:id/orientacao" element={<Orientacao />} />
          <Route path="triagem/:id/atualizada" element={<Atualizada />} />
          <Route path="triagem/:id/juiz" element={<Juiz />} />
          <Route path="historico" element={<Historico />} />
          <Route path="casos/:id" element={<Caso />} />
          <Route path="indicadores" element={<Indicadores />} />
          <Route path="orientacoes" element={<Orientacoes />} />
          <Route path="gestao" element={<Gestao />} />
        </Route>
      </Routes>
    </FonteProvider>
  );
}
