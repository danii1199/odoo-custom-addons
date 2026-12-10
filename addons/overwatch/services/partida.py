"""Datos de partida iniciales para «En partida» (/overwatch/partida): rasgos de cada mapa y de cada héroe, y counters.

Son **orientativos** (el meta cambia con cada parche) y se editan en el backend: Overwatch → Mapas, y la pestaña
«En partida» de cada héroe. `sembrar` los pone una sola vez por mapa o héroe (`partida_seeded`) y nunca pisa lo
editado a mano. Los héroes recientes (Anran, D.Mon, Doctrine…) se dedujeron de sus habilidades oficiales: menos contrastados.
Los mapas que no están aquí no reciben rasgos: la web avisa.

Regla: un héroe es bueno en un mapa si comparte algún rasgo con él. Los rasgos del mapa pesan 3, 2 y 1 por su orden
en MAPAS; la suma de los que comparte el héroe lo ordena, y su rasgo principal (el primero en HEROES) cuenta el doble.
COUNTERS: «A le gana a B». «Quién le gana a A» sale de la misma tabla leída al revés."""

# (clave, nombre, nombre corto, qué significa)
RASGOS = [
    ("largo", "Líneas de visión largas", "Largo alcance",
     "Calles y patios abiertos donde se dispara desde lejos: francotiradores, hitscan y escudos."),
    ("cerrado", "Pelea cercana", "Pelea cercana",
     "Interiores, esquinas y coberturas: se lucha a poca distancia (brawl)."),
    ("estrecho", "Cuellos de botella", "Cuellos de botella",
     "Puertas y pasillos por los que hay que pasar: rinden el daño de área y quien aguanta el paso."),
    ("vertical", "Terreno alto", "Terreno alto",
     "Balcones, tejados y desniveles: rinden los que vuelan o saltan (dive) y los que disparan desde arriba."),
    ("flanco", "Rutas de flanqueo", "Flancos", "Caminos laterales para llegar a la retaguardia rival."),
    ("amplio", "Mapa amplio", "Movilidad", "Zonas grandes y alejadas entre sí: hay que moverse rápido."),
]

# Rasgos de cada mapa, del que más lo define al que menos: pesan 3, 2 y 1 (PESOS)
PESOS = [3, 2, 1]
MAPAS = {
    # Escolta
    "circuit-royal": ["largo", "amplio"],
    "dorado": ["largo", "vertical", "flanco"],
    # Grímsvötn y Neon Junction (2026): por los héroes con más victorias en las webs de estadísticas (counterwatch.gg,
    # overwatchmaps.gg, getwincon.com…, noviembre de 2026) y las guías del mapa
    "grimsvotn": ["cerrado", "flanco", "estrecho"],
    "havana": ["largo", "estrecho"],
    "junkertown": ["largo", "amplio"],
    "rialto": ["largo", "vertical", "estrecho"],
    "route-66": ["largo", "flanco"],
    "shambali-monastery": ["estrecho", "cerrado", "vertical"],
    "watchpoint-gibraltar": ["vertical", "largo", "flanco"],
    # Híbrido
    "blizzard-world": ["estrecho", "cerrado", "vertical"],
    "eichenwalde": ["estrecho", "cerrado", "largo"],
    "hollywood": ["cerrado", "estrecho", "flanco"],
    "kings-row": ["estrecho", "cerrado", "flanco"],
    "midtown": ["estrecho", "largo", "cerrado"],
    "neon-junction": ["cerrado", "estrecho", "flanco"],
    "numbani": ["vertical", "largo", "flanco"],
    "paraiso": ["cerrado", "vertical", "flanco"],
    # Control
    "antarctic-peninsula": ["cerrado", "estrecho"],
    "busan": ["vertical", "flanco", "cerrado"],
    "ilios": ["vertical", "largo", "flanco"],
    "lijiang-tower": ["cerrado", "flanco", "estrecho"],
    "nepal": ["cerrado", "vertical", "flanco"],
    "oasis": ["vertical", "amplio", "flanco"],
    "samoa": ["vertical", "amplio", "largo"],
    # Avance
    "colosseo": ["largo", "vertical", "amplio"],
    "esperanca": ["estrecho", "cerrado", "flanco"],
    "new-queen-street": ["cerrado", "estrecho", "vertical"],
    "runasapi": ["amplio", "largo", "vertical"],
    # Punto crítico
    "aatlis": ["amplio", "vertical", "flanco"],
    "new-junk-city": ["amplio", "flanco", "cerrado"],
    "suravasa": ["amplio", "largo", "flanco"],
}

HEROES = {
    # Tanques
    "dva": ["vertical", "amplio"],
    "doomfist": ["flanco", "vertical", "cerrado"],
    "hazard": ["cerrado", "vertical"],
    "junker-queen": ["cerrado", "estrecho"],
    "mauga": ["cerrado", "estrecho"],
    "orisa": ["estrecho", "largo"],
    "ramattra": ["estrecho", "cerrado"],
    "reinhardt": ["cerrado", "estrecho"],
    "roadhog": ["cerrado", "flanco"],
    "sigma": ["largo", "estrecho"],
    "winston": ["vertical", "flanco"],
    "wrecking-ball": ["amplio", "flanco", "vertical"],
    "zarya": ["cerrado", "estrecho"],
    "dmon": ["cerrado", "estrecho"],
    "domina": ["estrecho", "largo"],
    # Daño
    "ashe": ["largo", "vertical"],
    "bastion": ["estrecho", "cerrado"],
    "cassidy": ["cerrado", "estrecho"],
    "echo": ["vertical", "amplio"],
    "freja": ["vertical", "largo"],
    "genji": ["vertical", "flanco"],
    "hanzo": ["largo", "vertical"],
    "junkrat": ["estrecho", "cerrado"],
    "mei": ["cerrado", "estrecho"],
    "pharah": ["vertical", "amplio"],
    "reaper": ["cerrado", "flanco"],
    "sojourn": ["largo", "amplio"],
    "soldier-76": ["largo", "amplio"],
    "symmetra": ["cerrado", "estrecho"],
    "torbjorn": ["estrecho", "cerrado"],
    "tracer": ["flanco", "amplio"],
    "venture": ["cerrado", "flanco"],
    "widowmaker": ["largo", "vertical"],
    "anran": ["cerrado", "flanco"],
    "emre": ["largo", "amplio"],
    "shion": ["flanco", "amplio"],
    "sierra": ["largo", "vertical"],
    "vendetta": ["cerrado", "flanco"],
    # Apoyo
    "ana": ["largo", "estrecho"],
    "baptiste": ["largo", "estrecho"],
    "brigitte": ["cerrado", "estrecho"],
    "illari": ["largo", "vertical"],
    "juno": ["vertical", "amplio"],
    "kiriko": ["flanco", "cerrado"],
    "lifeweaver": ["vertical", "largo"],
    "lucio": ["cerrado", "amplio"],
    "mercy": ["vertical", "largo"],
    "moira": ["cerrado", "estrecho"],
    "sombra": ["flanco", "amplio"],
    "zenyatta": ["largo", "estrecho"],
    "doctrine": ["vertical", "amplio"],
    "jetpack-cat": ["vertical", "amplio"],
    "mizuki": ["cerrado", "estrecho"],
    "wuyang": ["amplio", "vertical"],
}

# A le gana a B (los principales, no todos)
COUNTERS = {
    # Tanques
    "dva": ["pharah", "echo", "widowmaker", "zenyatta", "ashe", "junkrat", "freja", "sojourn", "sierra"],
    "doomfist": ["widowmaker", "zenyatta", "ana", "ashe", "domina"],
    "junker-queen": ["reinhardt", "ramattra", "mercy", "moira"],
    "mauga": ["roadhog", "winston", "wrecking-ball", "junker-queen", "hazard", "dmon"],
    "orisa": ["reinhardt", "junker-queen", "doomfist", "wrecking-ball"],
    "ramattra": ["orisa", "sigma", "winston"],
    "reinhardt": ["bastion", "soldier-76", "torbjorn"],
    "roadhog": ["wrecking-ball", "doomfist", "genji", "tracer", "mercy", "anran", "vendetta"],
    "sigma": ["widowmaker", "ashe", "bastion", "junkrat", "soldier-76", "pharah", "sierra"],
    "winston": ["widowmaker", "zenyatta", "ana", "genji", "mercy", "hanzo", "illari", "freja", "lifeweaver", "sojourn", "baptiste", "emre", "sierra", "mizuki"],
    "wrecking-ball": ["widowmaker", "ana", "zenyatta", "ashe", "domina"],
    "zarya": ["winston", "dva", "wrecking-ball", "doomfist", "junker-queen"],
    # Héroes recientes: deducidos de sus habilidades oficiales (OverFast), menos contrastados que los demás
    "hazard": ["winston", "genji", "tracer", "wrecking-ball"],
    "dmon": ["widowmaker", "ashe", "hanzo", "soldier-76"],
    "domina": ["widowmaker", "ashe", "hanzo", "winston", "genji"],
    # Daño
    "ashe": ["pharah", "echo", "mercy", "zenyatta", "cassidy", "jetpack-cat"],
    "bastion": ["winston", "wrecking-ball", "roadhog", "ramattra"],
    "cassidy": ["tracer", "wrecking-ball", "pharah", "echo", "sombra", "venture", "freja", "kiriko", "anran", "shion", "jetpack-cat"],
    "echo": ["reinhardt", "junkrat", "torbjorn", "roadhog", "zarya", "moira", "brigitte", "vendetta"],
    "freja": ["pharah", "echo", "mercy", "juno"],
    "genji": ["widowmaker", "zenyatta", "ana", "junkrat", "hanzo", "illari", "sojourn", "emre", "doctrine", "wuyang"],
    "hanzo": ["widowmaker", "ana", "zenyatta", "roadhog", "mercy", "cassidy"],
    "junkrat": ["reinhardt", "orisa", "bastion", "torbjorn", "ramattra", "symmetra", "brigitte", "domina"],
    "mei": ["winston", "wrecking-ball", "tracer", "lucio", "reaper", "venture", "anran", "shion", "vendetta"],
    "pharah": ["junkrat", "reinhardt", "mei", "torbjorn", "reaper", "brigitte", "symmetra", "zarya", "moira", "vendetta"],
    "reaper": ["winston", "roadhog", "mauga", "dva", "wrecking-ball", "ramattra", "zarya", "hazard", "dmon", "domina"],
    "sojourn": ["pharah", "echo", "mercy", "zenyatta", "jetpack-cat"],
    "soldier-76": ["pharah", "echo", "mercy", "juno", "jetpack-cat"],
    "symmetra": ["reinhardt", "sigma", "dmon"],
    "torbjorn": ["tracer", "genji", "sombra", "venture", "lucio", "shion"],
    "tracer": ["ana", "zenyatta", "widowmaker", "hanzo", "mercy", "lifeweaver", "emre", "doctrine", "wuyang"],
    "venture": ["widowmaker", "ana", "zenyatta", "junkrat", "hanzo"],
    "anran": ["ana", "zenyatta", "widowmaker", "mercy", "baptiste"],
    "emre": ["pharah", "echo", "mercy", "juno"],
    "shion": ["widowmaker", "zenyatta", "ana", "hanzo", "ashe"],
    "sierra": ["tracer", "genji", "sombra", "venture"],
    "vendetta": ["widowmaker", "zenyatta", "ana", "mercy", "lifeweaver"],
    "widowmaker": ["pharah", "echo", "mercy", "zenyatta", "ana", "bastion", "symmetra", "illari", "kiriko", "lifeweaver", "cassidy", "baptiste", "moira", "emre", "sierra", "doctrine", "jetpack-cat", "mizuki", "wuyang"],
    # Apoyo
    "ana": ["roadhog", "mauga", "reinhardt", "junker-queen", "doomfist", "ramattra", "hazard", "dmon", "mizuki"],
    "baptiste": ["pharah", "echo", "mercy", "junkrat"],
    "brigitte": ["tracer", "genji", "sombra", "winston", "venture", "doomfist", "anran", "shion", "vendetta"],
    "illari": ["pharah", "echo", "mercy"],
    "juno": ["junkrat", "reinhardt", "mei"],
    "kiriko": ["ana", "sombra", "junkrat", "mei"],
    "lifeweaver": ["roadhog", "junker-queen", "doomfist", "reinhardt"],
    "lucio": ["widowmaker", "zenyatta", "ana"],
    "moira": ["tracer", "genji", "sombra", "venture"],
    "sombra": ["wrecking-ball", "doomfist", "widowmaker", "zenyatta", "ana", "baptiste", "lifeweaver", "domina", "anran", "emre", "doctrine", "mizuki", "wuyang"],
    "doctrine": ["mauga", "roadhog"],
    "jetpack-cat": ["reinhardt", "junker-queen", "reaper"],
    "mizuki": ["tracer", "genji", "venture", "junkrat"],
    "wuyang": ["winston", "doomfist"],
    "zenyatta": ["roadhog", "mauga", "orisa", "reinhardt", "ramattra", "hazard", "dmon"],
}


def sembrar(env):
    """Crea los rasgos que falten y da rasgos y counters a los mapas y héroes que aún no los recibieron. Idempotente.
    Un héroe que llega más tarde recibe también los «X le gana a él» de los que ya estaban."""
    Trait = env["ow.trait"].sudo()
    rasgos = {t.key: t for t in Trait.search([])}
    for i, (key, name, short, desc) in enumerate(RASGOS):
        if key not in rasgos:
            rasgos[key] = Trait.create({"key": key, "name": name, "short": short, "description": desc,
                                        "sequence": (i + 1) * 10})
    ids = lambda claves: [rasgos[k].id for k in claves if k in rasgos]  # noqa: E731

    for m in env["ow.map"].sudo().with_context(active_test=False).search([("partida_seeded", "=", False)]):
        if m.key in MAPAS:
            m.write({"trait_line_ids": [(0, 0, {"trait_id": rasgos[k].id, "weight": PESOS[min(n, len(PESOS) - 1)]})
                                        for n, k in enumerate(MAPAS[m.key]) if k in rasgos],
                     "partida_seeded": True})

    Hero = env["ow.hero"].sudo().with_context(active_test=False)
    por_clave = {h.key: h for h in Hero.search([])}
    for h in Hero.search([("partida_seeded", "=", False)]):
        if h.key not in HEROES and h.key not in COUNTERS and not any(h.key in v for v in COUNTERS.values()):
            continue
        gana = [por_clave[k].id for k in COUNTERS.get(h.key, []) if k in por_clave]
        pierde = [por_clave[k].id for k, lista in COUNTERS.items() if h.key in lista and k in por_clave]
        principal = ids(HEROES.get(h.key, [])[:1])
        h.write({"trait_ids": [(4, i) for i in ids(HEROES.get(h.key, []))],
                 "main_trait_id": principal[0] if principal and not h.main_trait_id else h.main_trait_id.id,
                 "counter_ids": [(4, i) for i in gana], "countered_by_ids": [(4, i) for i in pierde],
                 "partida_seeded": True})


def completar(env):
    """Añade lo que falte de este archivo a lo que ya hay, sin quitar nada: todos los pares de COUNTERS y los rasgos de
    los héroes que no tienen ninguno. Para las migraciones que amplían los datos (los ya sembrados no los reciben de
    `sembrar`). Ojo: vuelve a poner un par de COUNTERS que se hubiera quitado a mano."""
    sembrar(env)
    rasgos = {t.key: t.id for t in env["ow.trait"].sudo().search([])}
    Hero = env["ow.hero"].sudo().with_context(active_test=False)
    por_clave = {h.key: h for h in Hero.search([])}
    for key, lista in COUNTERS.items():
        h = por_clave.get(key)
        nuevos = [por_clave[k].id for k in lista if k in por_clave and por_clave[k] not in h.counter_ids] if h else []
        if nuevos:
            h.write({"counter_ids": [(4, i) for i in nuevos]})
    for key, claves in HEROES.items():
        h = por_clave.get(key)
        if h and not h.trait_ids:
            h.write({"trait_ids": [(4, rasgos[k]) for k in claves if k in rasgos], "partida_seeded": True})
        # Rasgo principal (el primero de la lista) si aún no tiene y está entre los suyos
        if h and not h.main_trait_id and claves and claves[0] in rasgos and rasgos[claves[0]] in h.trait_ids.ids:
            h.main_trait_id = rasgos[claves[0]]
