import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Loader2, Save } from "lucide-react";
import { api } from "../api";
import { Voltar } from "../components/ui";
import { useAuth } from "../auth";

const POLOS = [{ v: "", l: "Identificar pelo relato" }, { v: "locatario", l: "Inquilino" }, { v: "locador", l: "Locador" }, { v: "alimentando", l: "Alimentando" },
  { v: "trabalhador", l: "Trabalhador" }, { v: "autor", l: "Autor" }, { v: "reu", l: "Réu" }];
const EXEMPLOS = [
  { l: "Locação", d: { titulo: "Aluguel atrasado após perda de emprego", area: "Cível", tipo_demanda: "locacao_inadimplencia", polo_assistido: "locatario",
    resumo_fatos: "Sou inquilina, estou com 3 meses de aluguel atrasado porque perdi o emprego. Recebi uma notificação da imobiliária dizendo que se eu não pagar em 30 dias vão entrar com ação de despejo. Tenho o contrato escrito e a notificação aqui comigo.",
    questao_juridica: "Defesa da locatária e possibilidade de acordo", documentos_apresentados: ["contrato_locacao", "notificacao_recebida"] } },
  { l: "Consumidor", d: { titulo: "Negativação por cartão não reconhecido", area: "Consumidor", tipo_demanda: "consumidor_negativacao", polo_assistido: "autor",
    resumo_fatos: "Meu nome foi negativado por uma dívida de cartão de crédito que eu nunca contratei. Já liguei no banco várias vezes e não resolveram. Tenho o print da negativação no Serasa.",
    questao_juridica: "Inexistência de débito e dano moral", documentos_apresentados: ["print_negativacao"] } },
  { l: "Insuficiente", d: { titulo: "Problema com benefício", area: "Previdenciário", tipo_demanda: "previdenciario", polo_assistido: "autor",
    resumo_fatos: "O INSS negou meu benefício.", questao_juridica: "", documentos_apresentados: [] } },
];
const VAZIO: any = { titulo: "", area: "Cível", tipo_demanda: "", polo_assistido: "", resumo_fatos: "", questao_juridica: "", documentos_apresentados: [],
  documentos_pendentes: [], encaminhamento: "", situacao: "Em triagem", resultado: "", principal: "", apoio: "" };

export default function NovaDemanda() {
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const { pode, eu, estagiarios } = useAuth();
  const [cat, setCat] = useState<any>(null);
  const [f, setF] = useState<any>({ ...VAZIO });
  const [loading, setLoading] = useState("");
  const [erro, setErro] = useState("");
  useEffect(() => { api.catalogo().then(setCat); }, []);
  useEffect(() => {
    const id = sp.get("id");
    if (id) api.caso(id).then((c) => setF({ ...VAZIO, ...c, resultado: c.resultado || "",
      principal: c.responsaveis.find((r: any) => r.papel === "Responsável principal")?.usuario || "", apoio: c.responsaveis.find((r: any) => r.papel === "Apoio")?.usuario || "" }));
    else setF((x: any) => ({ ...x, principal: x.principal || eu?.id }));
  }, [sp, eu]);
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const toggle = (k: string, d: string) => set(k, f[k].includes(d) ? f[k].filter((x: string) => x !== d) : [...f[k], d]);

  const salvar = async (analisar: boolean) => {
    setErro(""); setLoading(analisar ? "Salvando e buscando contexto (casos, orientação, pendências)…" : "Salvando…");
    try {
      const responsaveis = [f.principal && { usuario: f.principal, papel: "Responsável principal" }, f.apoio && f.apoio !== f.principal && { usuario: f.apoio, papel: "Apoio" }].filter(Boolean);
      const { principal, apoio, ...rest } = f;
      const c = await api.salvarCaso({ ...rest, tipo_demanda: f.tipo_demanda || "outro", polo_assistido: f.polo_assistido || "indefinido", resultado: f.resultado || null, responsaveis });
      if (!analisar) { nav(`/casos/${c.id}`); return; }
      const t = await api.triagem({ caso_id: c.id, polo: f.polo_assistido || undefined });
      nav(`/triagem/${t.id}`);
    } catch (e: any) { setErro(e.message); }
    setLoading("");
  };
  if (!cat) return <div className="text-slate-500">Carregando…</div>;
  const docs = Object.entries(cat.documentos) as [string, string][];
  const inp = "w-full mt-1 border border-slate-200 rounded-lg px-3 py-2 text-sm outline-none focus:border-brand-500 bg-white";
  return (
    <div>
      <Voltar to="/central" />
      <h1 className="text-3xl font-bold mt-6">{f.id ? `Editar caso #${f.id}` : "Nova demanda"}</h1>
      <p className="text-slate-700 mt-2">Cadastre o caso como no fluxo de triagem do DJ. Ao salvar, o Eleven Brain busca casos e orientações relacionados.</p>
      {!f.id && <div className="flex gap-3 mt-3 text-xs flex-wrap">Exemplos fictícios: {EXEMPLOS.map((e) => <button key={e.l} onClick={() => setF({ ...VAZIO, principal: eu?.id, ...e.d })} className="text-brand-600 hover:underline">{e.l}</button>)}</div>}
      <div className="card mt-5 p-5 grid sm:grid-cols-2 gap-4">
        <div className="sm:col-span-2"><label className="text-sm font-medium">Título <span className="text-rose-500">*</span></label><input value={f.titulo} onChange={(e) => set("titulo", e.target.value)} className={inp} /></div>
        <div><label className="text-sm font-medium">Área <span className="text-rose-500">*</span></label><select value={f.area} onChange={(e) => set("area", e.target.value)} className={inp}>{cat.areas.map((a: string) => <option key={a}>{a}</option>)}</select></div>
        <div><label className="text-sm font-medium">Tipo de demanda</label><select value={f.tipo_demanda} onChange={(e) => set("tipo_demanda", e.target.value)} className={inp}>
          <option value="">Identificar pelo relato</option>{Object.entries(cat.tipos).map(([k, v]: any) => <option key={k} value={k}>{v}</option>)}</select></div>
        <div><label className="text-sm font-medium">Quem é o assistido</label><select value={f.polo_assistido} onChange={(e) => set("polo_assistido", e.target.value)} className={inp}>{POLOS.map((p) => <option key={p.v} value={p.v}>{p.l}</option>)}</select></div>
        <div><label className="text-sm font-medium">Situação</label><select value={f.situacao} onChange={(e) => set("situacao", e.target.value)} className={inp}>{cat.situacoes.map((s: string) => <option key={s}>{s}</option>)}</select></div>
        <div className="sm:col-span-2"><label className="text-sm font-medium">Resumo dos fatos <span className="text-rose-500">*</span></label>
          <textarea rows={4} value={f.resumo_fatos} onChange={(e) => set("resumo_fatos", e.target.value)} className={inp} placeholder="Ex.: Inquilino relata atraso no pagamento do aluguel e já recebeu notificação de despejo." /></div>
        <div className="sm:col-span-2"><label className="text-sm font-medium">Questão jurídica identificada</label><input value={f.questao_juridica} onChange={(e) => set("questao_juridica", e.target.value)} className={inp} /></div>
        <div><label className="text-sm font-medium">Documentos apresentados</label>
          <div className="mt-1 border border-slate-200 rounded-lg p-2 h-40 overflow-y-auto text-xs space-y-1">{docs.map(([k, v]) => <label key={k} className="flex gap-2"><input type="checkbox" checked={f.documentos_apresentados.includes(k)} onChange={() => toggle("documentos_apresentados", k)} />{v}</label>)}</div></div>
        <div><label className="text-sm font-medium">Documentos pendentes</label>
          <div className="mt-1 border border-slate-200 rounded-lg p-2 h-40 overflow-y-auto text-xs space-y-1">{docs.map(([k, v]) => <label key={k} className="flex gap-2"><input type="checkbox" checked={f.documentos_pendentes.includes(k)} onChange={() => toggle("documentos_pendentes", k)} />{v}</label>)}</div></div>
        <div><label className="text-sm font-medium">Encaminhamento</label><input value={f.encaminhamento} onChange={(e) => set("encaminhamento", e.target.value)} className={inp} placeholder="Ex.: Aguardando documentos" /></div>
        <div><label className="text-sm font-medium">Resultado (se concluído)</label><select disabled={f.situacao !== "Concluído"} value={f.resultado} onChange={(e) => set("resultado", e.target.value)} className={inp}>
          <option value="">—</option>{Object.entries(cat.resultados).map(([k, v]: any) => <option key={k} value={k}>{v}</option>)}</select></div>
        <div><label className="text-sm font-medium">Estagiário responsável</label><select value={f.principal} onChange={(e) => set("principal", e.target.value)} className={inp}>
          {estagiarios.map((u: any) => <option key={u.id} value={u.id}>{u.nome} — {u.classificacao}</option>)}</select></div>
        <div><label className="text-sm font-medium">Apoio</label><select value={f.apoio} onChange={(e) => set("apoio", e.target.value)} className={inp}>
          <option value="">—</option>{estagiarios.map((u: any) => <option key={u.id} value={u.id}>{u.nome} — {u.classificacao}</option>)}</select></div>
      </div>
      {erro && <div className="mt-4 text-sm text-rose-700 bg-rose-50 rounded-lg p-3">{erro}</div>}
      <div className="flex justify-end mt-6 items-center gap-3 flex-wrap">
        {loading && <div className="text-sm text-slate-500 flex items-center gap-2"><Loader2 className="w-4 h-4 animate-spin" />{loading}</div>}
        {!pode("criar_triagem") && <span className="text-xs text-amber-700">Seu perfil não pode cadastrar casos.</span>}
        <button disabled={!!loading || !pode("criar_triagem") || !f.titulo || !f.resumo_fatos} onClick={() => salvar(false)} className="btn-ghost"><Save className="w-4 h-4" />Salvar</button>
        <button disabled={!!loading || !pode("criar_triagem") || !f.titulo || !f.resumo_fatos} onClick={() => salvar(true)} className="btn">Salvar e buscar casos <ArrowRight className="w-4 h-4" /></button>
      </div>
    </div>
  );
}
