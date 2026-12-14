/* Utilidades compartidas: formato de fechas, llamadas a la API, chips y la tarjeta de rutina. */
const INTENSITY_LABEL = { low: "Baja", medium: "Media", high: "Alta" };
const SIDE_TYPES = ["Calentamiento", "Cuerpo-Mente"];
const MINUTES = [10, 15, 20, 30, 40, 45, 60];
const MONTHS = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const iso = d => d.toLocaleDateString("sv");  // YYYY-MM-DD en hora local
const today = () => iso(new Date());
const fmtDay = s => { const d = new Date(s + "T12:00"); return d.toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long" }); };

/* Llama a /rutifuerta/api/<path>. Si la sesión de Odoo ha caducado, vuelve al login. */
async function api(path, body) {
  const r = await fetch("/rutifuerta" + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (!(r.headers.get("Content-Type") || "").includes("json")) {
    location.href = "/web/login?redirect=" + encodeURIComponent("/rutifuerta" + location.hash);
    return new Promise(() => {});  // la página se va: que nadie siga con datos vacíos
  }
  return r.json();
}
function store(key, val) {
  try { if (val === undefined) return JSON.parse(localStorage.getItem(key) || "null"); localStorage.setItem(key, JSON.stringify(val)); } catch { return null; }
}
function chip(label, on, onClick) {
  const el = document.createElement("span");
  el.className = "chip" + (on ? " on" : "");
  el.innerHTML = label;
  el.onclick = () => { el.classList.toggle("on"); onClick(el.classList.contains("on")); };
  return el;
}
function toggle(list, v) { const i = list.indexOf(v); i >= 0 ? list.splice(i, 1) : list.push(v); }

let META = null;
let BLOCKED = new Set();  // ids de las rutinas que el usuario no quiere que se le propongan
const blockHooks = [];    // cada pestaña se apunta para repintarse al bloquear/desbloquear
function onBlockChange(fn) { blockHooks.push(fn); }

/* Bloquea o desbloquea una rutina (solo para este usuario) y avisa a las pestañas. */
async function toggleBlock(id) {
  const blocked = !BLOCKED.has(id);
  const res = await api("/api/blocked", { id, blocked });
  if (res.error) return;
  BLOCKED = new Set(res.blocked);
  blockHooks.forEach(fn => fn(id, blocked));
}
let DEFAULT_MIN = 30;  // duración por defecto (ajustes del servidor), editable en la cabecera

/* Insignia de prioridad (viene del servidor en los bloques del plan): 0 = siempre, 1 = la más importante. */
function priorityBadge(b) {
  if (b.priority === undefined) return "";
  return b.priority === 0
    ? `<span class="prio always" title="El calentamiento no se recorta">Siempre</span>`
    : `<span class="prio p${Math.min(b.priority, 4)}" title="Si no te da tiempo a todo, recorta desde la de número más alto">Prioridad ${b.priority}</span>`;
}
/* Explicación que acompaña a un plan con prioridades. */
const PRIORITY_HINT = `<p class="muted prio-hint">¿Vas justo de tiempo? Hazlas en este orden, pero si no llegas a todo,
  deja fuera primero la de número de prioridad más alto.</p>`;

/* Tarjeta de rutina reutilizable. opts: {done, onCheck, extra (html de botones), numbered, replace (onclick para
   cambiarla por otra si está bloqueada pero sigue en un plan)} */
function blockCard(b, i, opts = {}) {
  const tags = [b.group, b.trainingType, b.warmupIncluded && b.trainingType !== "Calentamiento" ? "Con calentamiento" : "",
                ...(b.materials || [])].filter(Boolean);
  const blocked = BLOCKED.has(b.id);
  const blockBtn = blocked
    ? `<button class="ghost" onclick="toggleBlock(${b.id})" title="Vuelve a proponértela">Desbloquear</button>`
    : `<button class="ghost" onclick="toggleBlock(${b.id})" title="No te la vuelve a proponer (solo a ti)">🚫 No proponer</button>`;
  return `
  <div class="block${opts.done ? " done" : ""}${blocked ? " blocked" : ""}">
    <img src="${esc(b.previewImage)}" alt="" loading="lazy">
    <div class="info">
      <div class="head">
        <div class="t">${opts.numbered ? (i + 1) + ". " : ""}${esc(b.title)} ${priorityBadge(b)}${blocked ? ' <span class="prio blk">🚫 Bloqueada</span>' : ""}</div>
        ${opts.onCheck ? `<button class="check${opts.done ? " on" : ""}" onclick="${opts.onCheck}" title="${opts.done ? "Desmarcar" : "Marcar como hecha"}" aria-pressed="${!!opts.done}">✓</button>` : ""}
      </div>
      <div class="m">${b.durationMinutes} min${b.format ? " · " + esc(b.format) : ""} · ${esc(INTENSITY_LABEL[b.intensity] || b.intensity || "")}${b.trainers?.length ? " · " + esc(b.trainers.join(", ")) : ""}</div>
      ${opts.note ? `<div class="m">${opts.note}</div>` : ""}
      <div>${tags.map(t => `<span class="tag">${esc(t)}</span>`).join("")}</div>
      <div class="actions">
        <a class="open" href="${esc(b.url)}" target="_blank" rel="noopener">▶ Abrir en FuertaFit</a>
        ${opts.extra || ""}
        ${blocked && opts.replace ? `<button class="main" onclick="${opts.replace}">Cambiarla por otra</button>` : ""}
        ${blockBtn}
      </div>
    </div>
  </div>`;
}

/* Marcar / desmarcar una rutina como hecha un día concreto. */
async function setDone(id, day, done) {
  await api(done ? "/api/history" : "/api/history/remove", { postIds: [id], doneOn: day });
}
