import { useState } from "react";
import { Scale, Loader2 } from "lucide-react";
import { useAuth } from "../auth";

export default function Login() {
  const { entrar } = useAuth();
  const [u, setU] = useState("");
  const [s, setS] = useState("");
  const [erro, setErro] = useState("");
  const [loading, setLoading] = useState(false);
  const acessar = async (usuario: string, senha: string) => {
    setErro(""); setLoading(true);
    try { await entrar(usuario, senha); } catch (x: any) { setErro(x.message); }
    setLoading(false);
  };
  const go = (e: any) => { e.preventDefault(); acessar(u, s); };
  return (
    <div className="min-h-screen grid md:grid-cols-2">
      <div className="bg-side text-white flex flex-col items-center justify-center p-10 gap-3">
        <Scale className="w-16 h-16" strokeWidth={1.3} />
        <div className="text-2xl font-semibold">Eleven Brain</div>
        <div className="text-white/60 text-sm text-center max-w-xs">Central de conhecimento do Departamento Jurídico XI de Agosto para apoiar a triagem de novos casos.</div>
        <div className="mt-6 text-[11px] bg-amber-100 text-amber-900 rounded px-2 py-1 font-semibold">Protótipo acadêmico — dados fictícios</div>
      </div>
      <form onSubmit={go} className="flex flex-col justify-center p-10 max-w-sm w-full mx-auto">
        <h1 className="text-2xl font-bold">Entrar</h1>
        <p className="text-sm text-slate-500 mt-1">Acesso dos estagiários e supervisores do DJ.</p>
        <label className="text-sm mt-6">Usuário</label>
        <input value={u} onChange={(e) => setU(e.target.value)} autoFocus placeholder="ESTAGIARIO1" className="mt-1 border border-slate-200 rounded-lg px-3 py-2.5 outline-none focus:border-brand-500" />
        <label className="text-sm mt-4">Senha</label>
        <input type="password" value={s} onChange={(e) => setS(e.target.value)} className="mt-1 border border-slate-200 rounded-lg px-3 py-2.5 outline-none focus:border-brand-500" />
        {erro && <div className="mt-3 text-sm text-rose-700 bg-rose-50 rounded-lg p-2">{erro}</div>}
        <button disabled={!u || !s || loading} className="btn mt-6 justify-center">{loading && <Loader2 className="w-4 h-4 animate-spin" />}Entrar</button>
        {/* TEMPORÁRIO: acesso de teste com a conta de demonstração; remover antes de uso real */}
        <button type="button" disabled={loading} onClick={() => acessar("ESTAGIARIO1", "DJXI")}
          className="mt-3 rounded-lg border border-amber-300 bg-amber-50 text-amber-900 text-sm font-semibold px-3 py-2.5 hover:bg-amber-100 disabled:opacity-50">
          Ambiente de teste — entrar sem login
        </button>
        <div className="text-xs text-slate-400 mt-2">Temporário: entra como estagiário de demonstração, só com dados fictícios.</div>
      </form>
    </div>
  );
}
