import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, FileText, Image as ImageIcon, Loader2, Paperclip, Send, ShieldCheck, TriangleAlert, X } from "lucide-react";
import { api, citar } from "../api";
import { FonteChip } from "../components/Fonte";

const SUGESTOES = [
  "Sou inquilina, estou com 3 meses de aluguel atrasado e recebi uma notificação da imobiliária. O que preciso conferir?",
  "Meu nome foi negativado por uma dívida que não reconheço. Quais documentos pedir ao assistido?",
  "Recebi ontem a citação de uma ação de despejo. O que muda?",
];
const COR: Record<string, string> = { vermelho: "bg-red-100 text-red-800", amarelo: "bg-amber-100 text-amber-800", verde: "bg-emerald-100 text-emerald-800" };
const ROTULO: Record<string, string> = { vermelho: "Revisão do supervisor", amarelo: "Faltam informações", verde: "Sem pendências" };

const base64 = (f: File) => new Promise<string>((ok, erro) => {
  const r = new FileReader();
  r.onload = () => ok(String(r.result).split(",")[1] || "");
  r.onerror = () => erro(new Error("não foi possível ler o arquivo"));
  r.readAsDataURL(f);
});

export default function Chat() {
  const [msgs, setMsgs] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [txt, setTxt] = useState("");
  const [loading, setLoading] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const fim = useRef<HTMLDivElement>(null);
  const arquivo = useRef<HTMLInputElement>(null);
  useEffect(() => { fim.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, loading]);

  const mandar = async (texto: string) => {
    if (!texto.trim() || loading) return;
    const lista = [...msgs, { role: "user", content: texto.trim() }];
    setMsgs(lista); setTxt(""); setLoading(true);
    try {
      const r = await api.chat(lista.map(({ role, content }) => ({ role, content })), docs.map((d) => d.id));
      setMsgs([...lista, { role: "assistant", content: r.resposta, meta: r }]);
    } catch (e: any) { setMsgs([...lista, { role: "assistant", content: `Erro: ${e.message}` }]); }
    setLoading(false);
  };
  const anexar = async (files: FileList | null) => {
    if (!files?.length) return;
    setErro(""); setEnviando(true);
    for (const f of Array.from(files)) {
      try { const d = await api.enviarDocumento(f.name, await base64(f)); setDocs((x) => [...x, d]); }
      catch (e: any) { setErro(`${f.name}: ${e.message}`); }
    }
    setEnviando(false);
    if (arquivo.current) arquivo.current.value = "";
  };

  return (
    <div>
      <h1 className="text-3xl font-bold flex items-center gap-3"><Bot className="w-7 h-7 text-brand-600" /> Assistente do DJ</h1>
      <p className="text-slate-700 mt-2">Pergunte direto para a IA. Ela consulta as orientações vigentes, os casos anteriores e os documentos que você enviar, e mostra a fonte de cada resposta.</p>
      <div className="text-xs text-slate-600 bg-slate-100 rounded-md px-3 py-2 mt-3 flex items-start gap-2">
        <ShieldCheck className="w-4 h-4 shrink-0 text-emerald-600" />
        <span>CPF, RG, telefone, e-mail, endereço e dados bancários são ocultados antes de chegar à IA. A resposta não prevê resultado e não substitui o supervisor.</span>
      </div>

      <div className="card mt-5 p-4 space-y-4 min-h-[340px]">
        {!msgs.length && (
          <div className="space-y-2">
            <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide">Experimente</div>
            {SUGESTOES.map((s) => <button key={s} onClick={() => mandar(s)} className="block w-full text-left text-sm rounded-lg border border-slate-200 px-3 py-2 hover:bg-slate-50">{s}</button>)}
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : ""}`}>
            <div className={`max-w-[88%] rounded-xl px-4 py-3 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}>
              {m.meta && (
                <div className="flex flex-wrap items-center gap-2 mb-2">
                  <span className={`text-[11px] font-semibold rounded-md px-2 py-0.5 ${COR[m.meta.semaforo]}`}>{ROTULO[m.meta.semaforo]}</span>
                  {m.meta.orientacao?.id && <span className="text-[11px] text-slate-500">Orientação {m.meta.orientacao.id} {m.meta.orientacao.versao}</span>}
                </div>
              )}
              <div className="whitespace-pre-line">{citar(m.content)}</div>
              {m.meta?.revisao_humana && <div className="mt-2 text-xs text-red-800 bg-red-50 rounded-md px-2 py-1.5 flex items-center gap-1.5"><TriangleAlert className="w-3.5 h-3.5" />Leve ao supervisor antes de encaminhar.</div>}
              {!!m.meta?.fontes?.length && (
                <div className="mt-3 pt-2 border-t border-slate-200">
                  <div className="text-[11px] font-semibold text-slate-500 mb-1">Fontes (clique para abrir)</div>
                  <div className="flex flex-wrap gap-1.5">{m.meta.fontes.map((f: string) => <FonteChip key={f} id={f} />)}</div>
                </div>
              )}
              {!!Object.keys(m.meta?.guardrails?.dados_ocultados || {}).length && (
                <div className="mt-2 text-[11px] text-slate-500">Dados pessoais ocultados na resposta: {Object.entries(m.meta.guardrails.dados_ocultados).map(([k, v]) => `${k} (${v})`).join(", ")}</div>
              )}
            </div>
          </div>
        ))}
        {loading && <div className="text-sm text-slate-500 flex items-center gap-2"><Loader2 className="w-4 h-4 animate-spin" />Consultando orientações, casos e documentos…</div>}
        <div ref={fim} />
      </div>

      {!!docs.length && (
        <div className="mt-3 space-y-2">
          {docs.map((d) => (
            <div key={d.id} className="card px-3 py-2 text-xs flex items-start gap-2">
              {d.tipo === "imagem" ? <ImageIcon className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" /> : <FileText className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" />}
              <div className="min-w-0 flex-1">
                <div className="font-semibold text-slate-800 truncate">{d.nome}</div>
                <div className="text-slate-600">
                  {d.tipo === "imagem"
                    ? `Imagem guardada no bucket · análise separada: ${d.imagens[0]?.status}`
                    : `${d.n_trechos} trecho(s) vetorizado(s)`}
                  {!!Object.keys(d.dados_ocultados || {}).length && ` · dados pessoais ocultados: ${Object.entries(d.dados_ocultados).map(([k, v]) => `${k} (${v})`).join(", ")}`}
                </div>
                {d.lacunas.map((l: string) => <div key={l} className="text-amber-800 mt-0.5">{l}</div>)}
              </div>
              <button title="Remover da conversa" onClick={() => setDocs((x) => x.filter((y) => y.id !== d.id))} className="text-slate-400 hover:text-slate-700"><X className="w-4 h-4" /></button>
            </div>
          ))}
        </div>
      )}
      {erro && <div className="mt-2 text-xs text-red-700">{erro}</div>}

      <div className="flex gap-3 mt-3">
        <input ref={arquivo} type="file" multiple accept=".pdf,.txt,.md,.csv,.png,.jpg,.jpeg,.webp" className="hidden" onChange={(e) => anexar(e.target.files)} />
        <button title="Enviar documento (PDF, texto ou imagem, até 3 MB)" disabled={enviando} onClick={() => arquivo.current?.click()} className="btn-ghost">
          {enviando ? <Loader2 className="w-4 h-4 animate-spin" /> : <Paperclip className="w-4 h-4" />}
        </button>
        <input value={txt} onChange={(e) => setTxt(e.target.value)} onKeyDown={(e) => e.key === "Enter" && mandar(txt)} placeholder="Descreva o caso ou faça uma pergunta…" className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand-500" />
        <button disabled={loading || !txt.trim()} onClick={() => mandar(txt)} className="btn"><Send className="w-4 h-4" /></button>
      </div>
      <p className="text-xs text-slate-500 mt-3">Para registrar o atendimento com checklist e aprovação do supervisor, abra uma <Link to="/nova" className="text-brand-700 underline">nova demanda</Link> na Central do DJ.</p>
    </div>
  );
}
