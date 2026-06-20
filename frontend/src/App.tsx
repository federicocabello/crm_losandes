import { Route, BrowserRouter, Routes } from "react-router-dom";
import Inspeccion from "./components/pages/Inspeccion";
import Registros from "./components/pages/Registros";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/registros" element={<Registros />} />
        <Route path="/inspeccion" element={<Inspeccion />} />
      </Routes>
    </BrowserRouter>
  );
}
