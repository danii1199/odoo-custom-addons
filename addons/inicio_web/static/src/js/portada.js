/* Portada (inicio_web): reloj en vivo, saludo según la hora, el cielo de ahora en Madrid y un foco de luz que sigue al ratón en las tarjetas. */
(function () {
    "use strict";

    /* En todo el sitio: si el tema es oscuro, se lo decimos al navegador (color-scheme). Si no, los controles nativos
       (calendario de las fechas, listas de los desplegables) salen en claro sobre fondo oscuro, y algunos navegadores
       de móvil (Samsung Internet con modo oscuro) «oscurecen» por su cuenta una página que ya es oscura. */
    function esquemaDeColor() {
        const m = getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g);
        if (!m || (m[3] !== undefined && +m[3] === 0)) return;
        const [r, g, b] = m.map(Number);
        document.documentElement.style.colorScheme = (0.299 * r + 0.587 * g + 0.114 * b) < 128 ? "dark" : "light";
    }
    if (document.body) esquemaDeColor();
    else document.addEventListener("DOMContentLoaded", esquemaDeColor);
    const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
    const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
        "octubre", "noviembre", "diciembre"];

    function saludo(h) {
        if (h >= 6 && h < 13) return "Buenos días";
        if (h >= 13 && h < 21) return "Buenas tardes";
        return "Buenas noches";
    }

    /* ---------- El cielo de ahora en Madrid ---------- */
    const MINUTO = 6e4;
    const LUNAS = ["Luna nueva", "Luna creciente", "Cuarto creciente", "Luna casi llena", "Luna llena", "Luna menguante",
        "Cuarto menguante", "Luna a punto de ser nueva"];
    const otroDia = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, 12);
    const hora = (d) => d.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Madrid" });

    function duracion(ms) {
        const m = Math.max(1, Math.round(ms / MINUTO)), h = Math.floor(m / 60);
        return [h && `${h} h`, m % 60 && `${m % 60} min`].filter(Boolean).join(" ");
    }

    /* Fase de 0 a 1 (0 nueva, 0,5 llena), contando ciclos desde la luna nueva del 6 de enero de 2000 */
    const faseLunar = (d) => ((((d - Date.UTC(2000, 0, 6, 18, 14)) / 864e5 / 29.530588853) % 1) + 1) % 1;

    /* Qué se ve: el sol entre que sale y se pone, o la luna entre que se pone y vuelve a salir */
    function cielo(d) {
        const hoy = window.iniSol(d);
        if (d >= hoy.sale && d < hoy.pone) {
            const queda = hoy.pone - d, va = d - hoy.sale, mitad = Math.abs(va - queda) / 2;
            let titular = `Quedan ${duracion(queda)} de sol`;
            if (va < 20 * MINUTO) titular = "Acaba de amanecer";
            else if (mitad < 10 * MINUTO) titular = "El sol está en lo más alto";
            else if (queda < 60 * MINUTO) titular = `El sol se esconde en ${duracion(queda)}`;
            const manana = window.iniSol(otroDia(d, 1));
            const cambio = Math.round(((manana.pone - manana.sale) - (hoy.pone - hoy.sale)) / MINUTO);
            const luz = cambio ? `Mañana, ${Math.abs(cambio)} min ${cambio > 0 ? "más" : "menos"} de luz` : "Mañana, la misma luz que hoy";
            return { astro: "sol", desde: hoy.sale, hasta: hoy.pone, titular, luz };
        }
        const antes = d < hoy.sale;
        const desde = antes ? window.iniSol(otroDia(d, -1)).pone : hoy.pone;
        const hasta = antes ? hoy.sale : window.iniSol(otroDia(d, 1)).sale;
        const falta = hasta - d, fase = faseLunar(d);
        let titular = `Amanece en ${duracion(falta)}`;
        if (d - desde < 20 * MINUTO) titular = "El sol se acaba de esconder";
        else if (falta < 60 * MINUTO) titular = `El sol sale en ${duracion(falta)}`;
        const iluminada = Math.round((1 - Math.cos(2 * Math.PI * fase)) / 2 * 100);
        return { astro: "luna", desde, hasta, titular, fase, luz: `${LUNAS[Math.round(fase * 8) % 8]}, al ${iluminada} %` };
    }

    /* Parte iluminada de la luna: medio borde y la curva que la separa de la sombra (en el norte crece por la derecha) */
    function luna(x, y, r, fase) {
        const creciente = fase < 0.5, k = Math.cos(2 * Math.PI * fase);
        return `<circle class="ini-sombra" cx="${x}" cy="${y}" r="${r}"/><path class="ini-astro" d="M${x} ${y - r}`
            + `A${r} ${r} 0 0 ${creciente ? 1 : 0} ${x} ${y + r}`
            + `A${Math.abs(k * r).toFixed(1)} ${r} 0 0 ${creciente === k > 0 ? 0 : 1} ${x} ${y - r}Z"/>`;
    }

    function pintarCielo(app, d) {
        const sitio = (que) => app.querySelector(`[data-ini-cielo=${que}]`);
        const caja = sitio("arco");
        if (!caja || !window.iniSol) return;
        const c = cielo(d), t = (d - c.desde) / (c.hasta - c.desde);
        const punto = (u) => [(20 + 300 * u).toFixed(1), (84 - 64 * Math.sin(Math.PI * u)).toFixed(1)];
        const linea = (a, b) => "M" + Array.from({ length: 41 }, (_, i) => punto(a + (b - a) * i / 40).join(" ")).join("L");
        const [x, y] = punto(t).map(Number);
        sitio("titular").textContent = c.titular;
        sitio("luz").textContent = c.luz;
        caja.dataset.astro = c.astro;
        /* Fuera de la plantilla del SVG: anidadas, el minificador de Odoo se come los espacios */
        const [uno, otro] = c.astro === "sol" ? ["sale", "se pone"] : ["se puso", "sale"];
        const leyenda = `El sol ${uno} a las ${hora(c.desde)} y ${otro} a las ${hora(c.hasta)}`;
        caja.innerHTML = `<svg viewBox="0 0 340 112" role="img" aria-label="${leyenda}">`
            + `<line class="ini-horizonte" x1="0" y1="84" x2="340" y2="84"/><path class="ini-arco" d="${linea(0, 1)}"/>`
            + `<path class="ini-recorrido" d="${linea(0, t)}"/><circle class="ini-halo" cx="${x}" cy="${y}" r="19"/>`
            + (c.astro === "sol" ? `<circle class="ini-astro" cx="${x}" cy="${y}" r="11"/>` : luna(x, y, 11, c.fase))
            + `<text x="0" y="106">${hora(c.desde)}</text><text x="340" y="106" text-anchor="end">${hora(c.hasta)}</text></svg>`;
    }

    function iniciar() {
        const app = document.querySelector(".ini-app");
        if (!app) return;
        const reloj = app.querySelector("[data-ini-reloj]");
        const fecha = app.querySelector("[data-ini-fecha]");
        const sal = app.querySelector("[data-ini-saludo]");
        const pad = (n) => String(n).padStart(2, "0");

        function tic() {
            const d = new Date();
            reloj.innerHTML = `${pad(d.getHours())}<span class="ini-dos">:</span>${pad(d.getMinutes())}`;
            const dia = DIAS[d.getDay()];
            fecha.textContent = `${dia[0].toUpperCase()}${dia.slice(1)}, ${d.getDate()} de ${MESES[d.getMonth()]}`;
            if (sal) sal.textContent = saludo(d.getHours());
            pintarCielo(app, d);
        }
        tic();
        setInterval(tic, 10000);

        /* «Personalizar menú» flota: se cierra al pulsar fuera o con Esc */
        const ajustes = app.querySelector(".ini-ajustes");
        if (ajustes) {
            document.addEventListener("pointerdown", (ev) => {
                if (!ajustes.contains(ev.target)) ajustes.open = false;
            }, true);  /* en captura: hay partes del sitio que no dejan pasar el clic */
            document.addEventListener("keydown", (ev) => {
                if (ev.key !== "Escape" || !ajustes.open) return;
                ajustes.open = false;
                ajustes.querySelector("summary").focus();
            });
        }

        app.querySelectorAll(".ini-tarjeta").forEach((t) => {
            t.addEventListener("pointermove", (ev) => {
                const r = t.getBoundingClientRect();
                t.style.setProperty("--x", `${ev.clientX - r.left}px`);
                t.style.setProperty("--y", `${ev.clientY - r.top}px`);
            });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciar);
    } else {
        iniciar();
    }
})();
