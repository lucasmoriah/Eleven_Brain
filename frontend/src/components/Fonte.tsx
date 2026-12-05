import { createContext, useContext, useState, type ReactNode } from "react";
import { X, FileText, BookOpen, MessageSquare } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api, fonteLabel, fmtData } from "../api";

const Ctx = createContext<(id: string, triagem?: string) => void>(() => {});
export const useFonte = () => useContext(Ctx);

export function FonteProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const nav = useNavigate();
  const open = async (id: string, triagem?: string) => {
    setLoading(true);
    setData({ titulo: fonteLabel(id) });
    try { setData(await api.fonte(id, triagem)); } catch (e: any) { setData({ titulo: fonteLabel(id), conteudo: e.message }); }
    setLoading(false);
  };
  const Icon = data?.tipo === "orientacao" ? BookOpen : data?.tipo === "relato" ? MessageSquare : FileText;
  return (
    <Ctx.Provider value={open}>
      {children}
      {data && (
        <div className="fixed inset-0 z-50 bg-black/30 flex justify-end no-print" onClick={() => setData(null)}>
          <div className="w-[480px] h-full bg-white shadow-2xl p-6 overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <span className="w-9 h-9 rounded-lg bg-brand-50 text-brand-600 grid place-items-center shrink-0"><Icon className="w-5 h-5" /></span>
                <div>
                  <div className="text-xs uppercase tracking-wide text-brand-600 font-semibold">Fonte · {data.tipo || "…"}</div>
                  <h3 className="font-semibold text-lg leading-snug">{data.titulo}</h3>
                  {data.data && <div className="text-xs text-slate-500">{fmtData(data.data)}</div>}
                </div>
              </div>
              <button onClick={() => setData(null)} className="text-slate-400 hover:text-slate-700"><X className="w-5 h-5" /></button>
            </div>
            {loading ? <div className="mt-6 text-sm text-slate-500">Carregando fonte…</div> : (
              <>
                {data.conteudo && <blockquote className="mt-5 border-l-4 border-brand-200 bg-brand-50/60 rounded-r-lg p-4 text-sm leading-relaxed whitespace-pre-line">{data.conteudo}</blockquote>}
                {data.detalhes && (
                  <dl className="mt-5 space-y-3 text-sm">
                    {Object.entries(data.detalhes).map(([k, v]) => (
                      <div key={k}><dt className="text-xs text-slate-500">{k}</dt><dd className="text-slate-800">{String(v)}</dd></div>
                    ))}
                  </dl>
                )}
                {data.relacoes && (
                  <div className="mt-5"><div className="text-xs font-semibold text-slate-500 mb-2">Relações no modelo de conhecimento</div>
                    <ul className="text-[11px] text-slate-600 space-y-1">{data.relacoes.map((r: any, i: number) => <li key={i}><code>{r.de}</code> <b>{r.relacao}</b> <code>{r.para}</code></li>)}</ul></div>
                )}
                {data.caso_id && <button onClick={() => { setData(null); nav(`/casos/${data.caso_id}`); }} className="btn mt-5 text-xs">Abrir registro do caso</button>}
                {data.link && <a href={data.link} target="_blank" rel="noreferrer" className="btn mt-5 text-xs">{data.link_rotulo || "Abrir no TJSP (consulta pública)"}</a>}
                {data.enviado && <div className="mt-4 text-[11px] text-sky-800 bg-sky-50 rounded-md px-3 py-2">Trecho de documento enviado nesta conversa. Dados pessoais foram ocultados antes da análise.</div>}
                {data.calibracao && <div className="mt-4 text-[11px] text-sky-800 bg-sky-50 rounded-md px-3 py-2">Julgado público do TJSP usado só para calibrar o perfil de um juiz fictício. Partes e magistrados não são identificados; o resumo é do Eleven Brain.</div>}
                {data.anonimizado && <div className="mt-4 text-[11px] text-sky-800 bg-sky-50 rounded-md px-3 py-2">Sentença pública do TJSP em que o DJ XI de Agosto atuou. Resumo estruturado por IA com nomes das partes anonimizados.</div>}
                {data.simulado && <div className="mt-6 text-[11px] text-amber-700 bg-amber-50 rounded-md px-3 py-2">Registro fictício criado para a demonstração (BLIS II).</div>}
              </>
            )}
          </div>
        </div>
      )}
    </Ctx.Provider>
  );
}

export function FonteChip({ id, triagem }: { id: string; triagem?: string }) {
  const open = useFonte();
  return (
    <button onClick={() => open(id, triagem)} className="inline-flex items-center gap-1 rounded-md border border-brand-200 bg-brand-50 text-brand-700 text-[11px] px-2 py-0.5 hover:bg-brand-100">
      {fonteLabel(id)}
    </button>
  );
}
