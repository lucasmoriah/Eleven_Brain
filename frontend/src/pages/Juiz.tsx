import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Gavel, Loader2, Send } from "lucide-react";
import { api, citar } from "../api";
import { FonteChip } from "../components/Fonte";
import { Voltar } from "../components/ui";

export default function Juiz() {
  const { id } = useParams();
  const [personas, setPersonas] = useState<any[]>([]);
  const [pid, setPid] = useState("");
  const [msgs, setMsgs] = useState<any[]>([]);
  const [julgados, setJulgados] = useState<string[]>([]);
  const [txt, setTxt] = useState("");
  const [loading, setLoading] = useState(false);
  const [modo, setModo] = useState("");
  const fim = useRef<HTMLDivElement>(null);
  const p = personas.find((x) => x.id === pid);
  const enviar = async (lista: any[], persona: string) => {
    setLoading(true);
    try { const r = await api.juiz(id!, lista, persona); setModo(r.modo_ia); setJulgados(r.julgados || []); setMsgs([...lista, { role: "assistant", content: r.resposta }]); }
    catch (e: any) { setMsgs([...lista, { role: "assistant", content: `Erro: ${e.message}` }]); }
    setLoading(false);
  };
  useEffect(() => { api.juizPersonas().then((l) => { setPersonas(l); setPid(l[0]?.id || ""); }).catch(() => {}); }, []);
  useEffect(() => { if (pid) { setMsgs([]); enviar([], pid); } }, [id, pid]);
  useEffect(() => { fim.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, loading]);
  const mandar = () => { if (!txt.trim()) return; const l = [...msgs, { role: "user", content: txt }]; setMsgs(l); setTxt(""); enviar(l, pid); };
  return (
    <div>
      <Voltar to={`/triagem/${id}/orientacao`} />
      <h1 className="text-3xl font-bold mt-6 flex items-center gap-3"><Gavel className="w-7 h-7 text-brand-600" /> Juiz simulado</h1>
      <p className="text-slate-700 mt-2">Treino: escolha um perfil de juiz fictício. Ele questiona você sobre o caso, com base apenas no que está registrado.</p>
      <div className="text-xs text-amber-800 bg-amber-50 rounded-md px-3 py-2 mt-3">Simulação para treinamento. Os perfis são fictícios, calibrados em julgados públicos do TJSP, e não representam nenhum magistrado real nem indicam o resultado do caso. {modo && `IA: ${modo}.`}</div>
      <div className="grid sm:grid-cols-2 gap-3 mt-5">
        {personas.map((x) => (
          <button key={x.id} disabled={loading} onClick={() => setPid(x.id)} className={`card text-left p-3 ${x.id === pid ? "ring-2 ring-brand-500" : "hover:bg-slate-50"}`}>
            <div className="text-sm font-semibold">{x.nome}</div>
            <div className="text-xs text-brand-700 font-medium">{x.perfil}</div>
            <div className="text-xs text-slate-600 mt-1">{x.descricao}</div>
          </button>
        ))}
      </div>
      {!!julgados.length && (
        <div className="mt-3">
          <div className="text-[11px] font-semibold text-slate-500 mb-1">Julgados públicos que calibram este perfil neste tipo de caso (clique para abrir)</div>
          <div className="flex flex-wrap gap-1.5">{julgados.map((j) => <FonteChip key={j} id={`julgado:${j}`} />)}</div>
        </div>
      )}
      <div className="card mt-4 p-4 space-y-3 min-h-[320px]">
        {msgs.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : ""}`}>
            <div className={`max-w-[85%] rounded-xl px-4 py-3 text-sm whitespace-pre-line ${m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}>
              {m.role === "assistant" && <div className="text-[11px] font-semibold text-brand-700 mb-1">{p?.nome} (simulação · {p?.perfil})</div>}{citar(m.content)}
            </div>
          </div>
        ))}
        {loading && <div className="text-sm text-slate-500 flex items-center gap-2"><Loader2 className="w-4 h-4 animate-spin" />Analisando o caso…</div>}
        <div ref={fim} />
      </div>
      <div className="flex gap-3 mt-3">
        <input value={txt} onChange={(e) => setTxt(e.target.value)} onKeyDown={(e) => e.key === "Enter" && mandar()} placeholder="Responda como faria em audiência…" className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand-500" />
        <button disabled={loading || !txt.trim()} onClick={mandar} className="btn"><Send className="w-4 h-4" /></button>
      </div>
    </div>
  );
}
