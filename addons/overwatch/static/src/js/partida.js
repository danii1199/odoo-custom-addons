/* «En partida» (/overwatch/partida): para tenerla en el móvil o en otro monitor durante la selección de héroe.
   - Mapa: buscador (filtra al escribir, sin tildes; Enter elige el primero) o botones por modo. Tecla «/» = buscar.
   - Héroes que rinden en ese mapa = los que comparten algún rasgo con él; cada rasgo pesa en el mapa de 1 a 3
     (data.maps[].traits = [[rasgo, peso]]) y la suma de los que comparte decide el puesto; el rasgo principal del
     héroe (main_trait) cuenta el doble.
     Una sola lista de mejor a peor (puesto numerado); tus favoritos, con reborde naranja y ★. Filtro por rol.
   - Mapa elegido: toda la barra cambia de mapa; la captura en miniatura (para recordar el mapa) la abre en grande.
   - Cada tarjeta: «Gana a» (data.heroes[].beats) y «Le ganan» (la misma lista leída al revés).
   - «Nueva partida» (o Esc fuera del buscador) lo limpia todo. Mapa y rol se guardan en la URL (#mapa=…&rol=…)
     para que recargar no lo pierda. */
(function () {
    "use strict";
    const data = JSON.parse(document.getElementById("ow-data").textContent);
    const $ = (sel, root = document) => root.querySelector(sel);
    const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
    const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
    const norm = (t) => String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

    const heroes = data.heroes;
    const byId = new Map(heroes.map((h) => [h.id, h]));
    const maps = new Map(data.maps.map((m) => [m.key, m]));
    const traits = new Map(data.traits.map((t) => [t.id, t]));
    const modeNames = Object.fromEntries(data.modes.map((m) => [m.key, m.name]));
    const roleNames = Object.fromEntries(data.roles.map((r) => [r.key, r.name]));
    const roleOrder = Object.fromEntries(data.roles.map((r, i) => [r.key, i]));
    // «Le ganan»: quién tiene a este héroe en su «Gana a»
    const beatenBy = new Map(heroes.map((h) => [h.id, []]));
    for (const h of heroes) for (const id of h.beats) beatenBy.get(id)?.push(h.id);

    const ICONS = {
        tank: '<path fill="currentColor" d="M12 2 4 5v6c0 5 3.4 9.3 8 11 4.6-1.7 8-6 8-11V5l-8-3Z"/>',
        damage: '<path fill="currentColor" d="M5 3h3v13H5zM10.5 3h3v13h-3zM16 3h3v13h-3zM5 18h3v3H5zM10.5 18h3v3h-3zM16 18h3v3h-3z"/>',
        support: '<path fill="currentColor" d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z"/>',
    };
    const roleIcon = (r) => `<svg class="ow-role-icon" viewBox="0 0 24 24" aria-hidden="true">${ICONS[r] || ""}</svg>`;

    const pick = $(".ow-match-pick");
    const current = $(".ow-match-current");
    const search = $(".ow-match-search");
    const results = $(".ow-match-results");
    const state = { map: null, role: "" };

    // ---------------------------------------------------------------- mapas
    const mapButtons = [];
    for (const box of $$(".ow-match-mode")) {
        const list = data.maps.filter((m) => m.mode === box.dataset.mode);
        box.hidden = !list.length;
        for (const m of list) {
            const b = document.createElement("button");
            b.type = "button";
            b.className = "ow-match-mapbtn";
            b.dataset.key = m.key;
            b.dataset.search = norm(`${m.name} ${m.key}`);
            b.innerHTML = `${m.img ? `<img src="${esc(m.img)}" alt="" loading="lazy" onerror="this.remove()">` : ""}<span>${esc(m.name)}</span>`;
            b.addEventListener("click", () => choose(m.key));
            $(".ow-match-maps", box).appendChild(b);
            mapButtons.push(b);
        }
    }
    $(".ow-match-nomaps").hidden = data.maps.length > 0;

    function filterMaps() {
        const q = norm(search.value);
        // Cada palabra escrita debe empezar alguna palabra del nombre («kin ro» → King's Row)
        const words = q ? q.split(" ") : [];
        for (const b of mapButtons) {
            const parts = b.dataset.search.split(" ");
            b.hidden = !words.every((w) => parts.some((p) => p.startsWith(w)) || b.dataset.search.includes(w));
        }
        for (const box of $$(".ow-match-mode")) box.classList.toggle("ow-empty", !$$(".ow-match-mapbtn:not([hidden])", box).length);
        const first = mapButtons.find((b) => !b.hidden);
        mapButtons.forEach((b) => b.classList.toggle("ow-first", Boolean(q) && b === first));
        return first;
    }
    search.addEventListener("input", filterMaps);
    search.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
            const first = filterMaps();
            if (first) choose(first.dataset.key);
        } else if (ev.key === "Escape") {
            search.value = "";
            filterMaps();
        }
    });

    // ---------------------------------------------------------------- estado y URL
    function choose(key) {
        if (!maps.has(key)) return;
        state.map = key;
        save();
        render();
        window.scrollTo({ top: 0 });
    }

    function save() {
        const p = new URLSearchParams();
        if (state.map) p.set("mapa", state.map);
        if (state.role) p.set("rol", state.role);
        const hash = p.toString();
        history.replaceState(null, "", hash ? `#${hash}` : location.pathname + location.search);
    }

    function load() {
        const p = new URLSearchParams(location.hash.slice(1));
        state.map = maps.has(p.get("mapa")) ? p.get("mapa") : null;
        state.role = roleNames[p.get("rol")] ? p.get("rol") : "";
    }

    function reset() {
        state.map = null;
        state.role = "";
        search.value = "";
        save();
        render();
        search.focus();
    }

    // ---------------------------------------------------------------- héroes
    function chip(id) {
        const h = byId.get(id);
        if (!h) return "";
        const img = h.portrait ? `<img src="${esc(h.portrait)}" alt="" loading="lazy">` : `<i>${esc(h.name[0])}</i>`;
        return `<a class="ow-mchip ow-role-${h.role}" href="/overwatch/heroe/${encodeURIComponent(h.key)}" title="${esc(h.name)} (${esc(roleNames[h.role])})">${img}<span>${esc(h.name)}</span></a>`;
    }

    function chips(ids) {
        const list = ids.map((id) => byId.get(id)).filter(Boolean)
            .sort((a, b) => roleOrder[a.role] - roleOrder[b.role] || a.name.localeCompare(b.name));
        return list.length ? list.map((h) => chip(h.id)).join("") : '<span class="ow-mnone">sin datos</span>';
    }

    function card(h, matched, rank) {
        const tags = matched.map((t) => `<em title="${esc(traits.get(t)?.description)}">${esc(traits.get(t)?.short)}</em>`).join("");
        return `<article class="ow-mcard ow-role-${h.role}${h.fav ? " fav" : ""}">
            <a class="ow-mcard-head" href="/overwatch/heroe/${encodeURIComponent(h.key)}">
                ${rank ? `<span class="ow-mcard-rank">${rank}</span>` : ""}
                ${h.portrait ? `<img src="${esc(h.portrait)}" alt="" loading="lazy">` : `<span class="ow-mcard-ini">${esc(h.name[0])}</span>`}
                <span class="ow-mcard-name">
                    <span class="ow-mcard-role">${roleIcon(h.role)}${esc(roleNames[h.role])}${h.fav ? '<b class="ow-mcard-fav">★ Favorito</b>' : ""}${h.main ? '<b class="ow-mcard-main">♛ Main</b>' : ""}</span>
                    <strong>${esc(h.name)}</strong>
                    ${tags ? `<span class="ow-mcard-tags">${tags}</span>` : ""}
                </span>
            </a>
            <div class="ow-mrow ow-mrow-good"><span class="ow-mrow-label">Gana a</span><div class="ow-mrow-list">${chips(h.beats)}</div></div>
            <div class="ow-mrow ow-mrow-bad"><span class="ow-mrow-label">Le ganan</span><div class="ow-mrow-list">${chips(beatenBy.get(h.id))}</div></div>
        </article>`;
    }

    function render() {
        const m = state.map && maps.get(state.map);
        pick.hidden = Boolean(m);
        current.hidden = !m;
        $$(".ow-match-roles button").forEach((b) => b.classList.toggle("active", b.dataset.role === state.role));
        if (!m) {
            filterMaps();
            document.title = "En partida · Overwatch";
            return;
        }
        document.title = `${m.name} · En partida · Overwatch`;
        $(".ow-match-map-img").style.backgroundImage = m.img ? `url("${m.img.replace(/"/g, "%22")}")` : "";
        const thumb = $(".ow-match-map-thumb");
        thumb.hidden = !m.img;
        if (m.img && $("img", thumb).getAttribute("src") !== m.img) $("img", thumb).src = m.img;
        $("img", thumb).alt = m.name;
        $(".ow-match-map-mode").textContent = modeNames[m.mode] || "";
        $(".ow-match-map-name").textContent = m.name;
        const pesos = new Map(m.traits); // rasgo → peso en este mapa (1-3)
        $(".ow-match-map-traits").innerHTML = [...m.traits].sort((a, b) => b[1] - a[1]).map(([t, w]) =>
            `<em title="${esc(traits.get(t)?.description)} (peso ${w} de 3)">${esc(traits.get(t)?.name)} <b>${"●".repeat(w)}${"○".repeat(3 - w)}</b></em>`).join("");

        // Sin rasgos en el mapa: no hay criterio, salen todos (y se avisa)
        const sinRasgos = !m.traits.length;
        const lista = [];
        for (const h of heroes) {
            if (state.role && h.role !== state.role) continue;
            const matched = h.traits.filter((t) => pesos.has(t)).sort((a, b) => pesos.get(b) - pesos.get(a));
            // El rasgo principal del héroe cuenta el doble
            const score = matched.reduce((n, t) => n + pesos.get(t) * (t === h.main_trait ? 2 : 1), 0);
            if (matched.length || sinRasgos) lista.push({ h, matched, score });
        }
        // De mejor a peor en este mapa: suma de los pesos de los rasgos en común; a igualdad, el que más depende de
        // ellos (todo lo suyo encaja aquí); después tus favoritos, el rol y el nombre. Los favoritos solo se resaltan.
        const encaje = (x) => (x.h.traits.length ? x.matched.length / x.h.traits.length : 0);
        lista.sort((a, b) => (b.score - a.score) || (encaje(b) - encaje(a)) || (b.h.fav - a.h.fav)
            || (roleOrder[a.h.role] - roleOrder[b.h.role]) || a.h.name.localeCompare(b.h.name));
        const rol = state.role ? ` de ${roleNames[state.role].toLowerCase()}` : "";

        let html = "";
        if (sinRasgos) {
            html += `<p class="ow-match-warn">Este mapa aún no tiene rasgos: salen todos los héroes${rol}. Pónselos en el backend (Overwatch → Mapas).</p>`;
        }
        html += `<h2 class="ow-match-h">Recomendados${rol} <small>${lista.length}</small></h2>`;
        html += lista.length
            ? `<div class="ow-match-grid">${lista.map((x, i) => card(x.h, x.matched, sinRasgos ? 0 : i + 1)).join("")}</div>`
            : '<p class="ow-muted ow-match-empty">Ninguno.</p>';
        const sinDatos = heroes.filter((h) => !h.traits.length && (!state.role || h.role === state.role));
        if (sinDatos.length && !sinRasgos) {
            html += `<p class="ow-muted ow-match-missing">Sin datos de partida (no salen): ${sinDatos.map((h) => esc(h.name)).join(", ")}.</p>`;
        }
        results.innerHTML = html;
    }

    // ---------------------------------------------------------------- eventos
    $$(".ow-match-roles button").forEach((b) => b.addEventListener("click", () => {
        state.role = b.dataset.role;
        save();
        render();
    }));
    $('[data-action="reset"]').addEventListener("click", reset);
    // Captura del mapa en grande (toca o Esc para cerrar)
    const zoom = $(".ow-match-zoom");
    $('[data-action="zoom"]').addEventListener("click", (ev) => {
        ev.stopPropagation(); // la barra de alrededor cambia de mapa
        const m = maps.get(state.map);
        if (!m?.img) return;
        $("img", zoom).src = m.img;
        $("img", zoom).alt = m.name;
        zoom.showModal();
    });
    zoom.addEventListener("click", () => zoom.close());
    const banner = $('[data-action="change"]');
    function changeMap() {
        state.map = null;
        save();
        render();
        search.select();
        search.focus();
    }
    banner.addEventListener("click", changeMap);
    banner.addEventListener("keydown", (ev) => {
        if ((ev.key === "Enter" || ev.key === " ") && ev.target === banner) {
            ev.preventDefault();
            changeMap();
        }
    });
    document.addEventListener("keydown", (ev) => {
        if (ev.target.closest("input, textarea, [contenteditable]") || ev.ctrlKey || ev.metaKey || ev.altKey || zoom.open) return;
        if (ev.key === "/") {
            ev.preventDefault();
            if (state.map) {
                state.map = null;
                render();
            }
            search.focus();
        } else if (ev.key === "Escape") {
            reset();
        }
    });
    window.addEventListener("hashchange", () => {
        load();
        render();
    });

    load();
    render();
    if (!state.map && window.matchMedia("(pointer: fine)").matches) search.focus(); // en el móvil no abre el teclado
})();
