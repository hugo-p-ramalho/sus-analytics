"use strict";
const el = id => document.getElementById(id);
const scope = el("scope");
const section = document.querySelector("section");
const pageSize = 50;
let offset = 0, version = "", requestId = 0;
const fmt = new Intl.NumberFormat("pt-BR",{maximumFractionDigits:3});

async function request(path) {
  const key = el("key").value;
  const response = await fetch(path, {
    headers: key ? {"X-API-Key": key} : {},
    signal: AbortSignal.timeout(10000),
  });
  if (response.status === 401) throw new Error("Informe a chave de acesso.");
  if (!response.ok) throw new Error("Indicadores indisponíveis.");
  return response;
}

async function show() {
  const current = ++requestId;
  const path = "/v1/recortes/" + encodeURIComponent(scope.value);
  const params = new URLSearchParams({limite:pageSize,offset});
  if (version) params.set("versao",version);
  const data = await (await request(path + "?" + params)).json();
  if (current !== requestId) return;
  version = data.versao;
  const historical = data.estado_operacional === "historico";
  el("status").textContent = historical ? "Cadastro histórico. Indicadores de registro, sem medida de atendimento ao SUS." :
    data.estado_operacional === "relatorio_oficial_publicado" ?
      `${data.metadados.metas} metas publicadas · São Paulo (capital)` :
      data.metadados.natureza === "vigilancia_dengue" ?
        `Dengue · ${data.metadados.municipios_validos}/${data.metadados.municipios_previstos} municípios com série completa` :
        "Recorte sem liberação operacional.";
  el("source").textContent = (data.metadados.fonte || "CSV fornecido") +
    " · " + (data.metadados.competencia || data.metadados.ano);
  el("version").textContent = "Versão " + version.slice(0,12);
  const table = document.querySelector("tbody");
  table.replaceChildren();
  for (const r of data.indicadores) {
    const row = table.insertRow();
    const [code, kind] = r.indicador.split(":");
    const meta = data.metadados.definicoes?.[code];
    const label = meta ? `${code} · ${meta.titulo || "Indicador"} · ${kind}` : r.indicador.replaceAll("_"," ");
    const valueText = r.valor == null ? meta?.valores_textuais[kind] ?? "Sem informação" : fmt.format(r.valor);
    for (const value of [r.territorio, label, valueText, r.unidade])
      row.insertCell().textContent = value;
  }
  el("previous").disabled = offset === 0;
  el("next").disabled = offset + pageSize >= data.total;
  section.hidden = false;
}

function fail(error) {
  section.hidden = true;
  el("status").textContent = error.message;
}
async function load() {
  const data = await (await request("/v1/recortes")).json();
  scope.replaceChildren(...data.recortes.map(name => new Option(name,name)));
  scope.disabled = false;
  offset = 0; version = "";
  await show();
}
document.querySelector("form").onsubmit = event => { event.preventDefault(); load().catch(fail); };
scope.onchange = () => { offset = 0; version = ""; show().catch(fail); };
el("previous").onclick = () => { offset -= pageSize; show().catch(fail); };
el("next").onclick = () => { offset += pageSize; show().catch(fail); };
el("csv").onclick = async () => {
  try {
    const path = "/v1/recortes/" + encodeURIComponent(scope.value) +
      "/csv?versao=" + encodeURIComponent(version);
    const response = await request(path);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await response.blob());
    link.download = "sus-indicadores.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  } catch (error) { fail(error); }
};
load().catch(fail);
