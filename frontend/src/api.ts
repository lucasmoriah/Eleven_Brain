const BASE = import.meta.env.VITE_API_BASE || "/api";
let TOKEN = localStorage.getItem("token") || "";
export const setToken = (t: string) => { TOKEN = t; t ? localStorage.setItem("token", t) : localStorage.removeItem("token"); };

async function req(path: string, init?: RequestInit) {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (TOKEN) headers.Authorization = `Bearer ${TOKEN}`;
  const r = await fetch(BASE + path, { ...init, headers });
  const data = await r.json();
  if (r.status === 401 && path !== "/login") { setToken(""); window.dispatchEvent(new Event("sessao-expirada")); }
  if (!r.ok) throw new Error(data.erro || `Erro ${r.status}`);
  return data;
}
const post = (path: string, body: any) => req(path, { method: "POST", body: JSON.stringify(body) });
const qs = (q: Record<string, string>) => new URLSearchParams(Object.entries(q).filter(([, v]) => v)).toString();

export const api = {
  login: (usuario: string, senha: string) => post("/login", { usuario, senha }),
  eu: () => req("/eu"),
  painel: () => req("/painel"),
  catalogo: () => req("/catalogo"),
  casos: (q: Record<string, string> = {}) => req(`/casos?${qs(q)}`),
  caso: (id: string) => req(`/casos/${id}`),
  salvarCaso: (c: any) => post("/casos", c),
  triagem: (body: any) => post("/triagem", body),
  getTriagem: (id: string) => req(`/triagens/${id}`),
  fonte: (id: string, triagem?: string) => req(`/fonte?id=${encodeURIComponent(id)}${triagem ? `&triagem=${triagem}` : ""}`),
  orientacoes: () => req("/orientacoes"),
  publicar: (id: string, versao: string) => post("/orientacoes/publicar", { id, versao }),
  resetar: () => post("/orientacoes/resetar", {}),
  aprovar: (id: string, comentario: string) => post(`/triagens/${id}/aprovar`, { comentario }),
  minuta: (triagem_id: string, texto: string) => post("/minuta", { triagem_id, texto }),
  juiz: (triagem_id: string, mensagens: any[], persona?: string) => post("/juiz", { triagem_id, mensagens, persona }),
  chat: (mensagens: any[], documentos: string[]) => post("/chat", { mensagens, documentos }),
  enviarDocumento: (nome: string, conteudo_base64: string) => post("/documentos", { nome, conteudo_base64 }),
  juizPersonas: () => req("/juiz/personas"),
  indicadores: (q: Record<string, string>) => req(`/indicadores?${qs(q)}`),
  gestao: () => req("/gestao"),
  gestaoPost: (rota: string, body: any) => post(`/gestao/${rota}`, body),
};

export function fonteLabel(f: string) {
  if (f.startsWith("caso:")) return `Caso #${f.slice(5)}`;
  if (f.startsWith("orientacao:")) return f.slice(11).replace("@", " ");
  if (f.startsWith("doc:")) return `Documento enviado · trecho ${f.split("#")[1] || ""}`;
  if (f.startsWith("julgado:")) return `Julgado ${f.slice(8)}`;
  if (f === "relato") return "Relato da demanda";
  return f;
}
export function fmtData(d?: string) {
  if (!d) return "";
  const [y, m, dd] = d.slice(0, 10).split("-");
  return `${dd}/${m}/${y}`;
}
export const citar = (s: string) => (s || "").replace(/\[caso:([^\]]+)\]/g, (_: string, x: string) => `Caso #${x}`).replace(/\[orientacao:([^\]@]+)@([^\]]+)\]/g, "$1 $2").replace(/\[julgado:([^\]]+)\]/g, "(julgado $1)").replace(/\[doc:[^\]#]+#([^\]]+)\]/g, "(documento enviado, trecho $1)");
