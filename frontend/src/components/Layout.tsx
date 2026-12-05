import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Bot, Home, Clock, History, BarChart3, BookOpen, Settings, Scale, LogOut } from "lucide-react";
import { useAuth } from "../auth";

const items = [
  { to: "/", label: "Assistente", icon: Bot, match: (p: string) => p === "/" },
  { to: "/central", label: "Central do DJ", icon: Home, match: (p: string) => p.startsWith("/central") },
  { to: "/nova", label: "Nova demanda", icon: Clock, match: (p: string) => p.startsWith("/nova") || p.startsWith("/triagem") },
  { to: "/historico", label: "Histórico", icon: History, match: (p: string) => p.startsWith("/historico") || p.startsWith("/casos") },
  { to: "/indicadores", label: "Indicadores", icon: BarChart3, match: (p: string) => p.startsWith("/indicadores") },
  { to: "/orientacoes", label: "Orientações", icon: BookOpen, match: (p: string) => p.startsWith("/orientacoes") },
  { to: "/gestao", label: "Gestão", icon: Settings, match: (p: string) => p.startsWith("/gestao") },
];

export default function Layout() {
  const { pathname } = useLocation();
  const { eu, sair, modoIa } = useAuth();
  const ini = (n?: string) => (n || "?").replace("Dra. ", "").split(" ").map((x) => x[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div className="min-h-screen md:flex">
      <aside className="no-print md:w-56 md:shrink-0 bg-side text-white flex md:flex-col md:fixed md:inset-y-0 z-30 sticky top-0">
        <div className="hidden md:flex flex-col items-center pt-7 pb-8 gap-2">
          <Scale className="w-9 h-9" strokeWidth={1.5} />
          <div className="font-semibold">XI de Agosto</div>
          <div className="text-[11px] text-white/50 -mt-1">Eleven Brain</div>
        </div>
        <nav className="flex md:flex-col md:px-3 gap-1 overflow-x-auto px-2 py-2 md:py-0 flex-1 md:flex-none">
          {items.map((it) => (
            <NavLink key={it.to} to={it.to} className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] whitespace-nowrap ${it.match(pathname) ? "bg-brand-600/90 text-white" : "text-white/80 hover:bg-side-item"}`}>
              <it.icon className="w-4 h-4" /> <span className="hidden sm:inline">{it.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="md:mt-auto p-2 md:p-4 flex md:block items-center">
          <div className="hidden md:block text-[10px] text-white/40 mb-3 leading-snug">IA: {modoIa}</div>
          <div className="flex items-center gap-2 text-xs text-white/80">
            <span className="w-7 h-7 rounded-full bg-white/15 grid place-items-center text-[10px] font-semibold shrink-0">{ini(eu?.nome)}</span>
            <div className="min-w-0 flex-1 hidden md:block"><div className="truncate">{eu?.nome}</div><div className="text-[10px] text-white/45 truncate">{eu?.perfil}</div></div>
            <button onClick={sair} title="Sair" className="text-white/60 hover:text-white"><LogOut className="w-4 h-4" /></button>
          </div>
        </div>
      </aside>
      <main className="flex-1 md:ml-56 min-h-screen">
        <div className="no-print bg-amber-100 text-amber-900 text-xs font-semibold text-center py-1.5">Protótipo acadêmico — dados fictícios</div>
        <div className="max-w-4xl mx-auto px-4 sm:px-10 py-8"><Outlet /></div>
      </main>
    </div>
  );
}
