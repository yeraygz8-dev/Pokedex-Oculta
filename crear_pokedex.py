"""
Prepara la Pokédex completa: descarga la lista oficial de Pokémon (PokeAPI),
sus tipos y las imágenes normales y shiny, y las guarda en la carpeta 'pokedex_datos'.

Uso:
  1. Pon este script en la misma carpeta que 'pokedex_completa.html'.
  2. Ejecútalo:  python crear_pokedex.py
  3. Cuando termine, abre 'pokedex_completa.html'.

Si se corta o lo cierras, puedes volver a ejecutarlo: las imágenes que ya
tienes no se vuelven a descargar.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://pokeapi.co/api/v2/"
SPR = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
CARPETA = Path(__file__).parent / "pokedex_datos"
IMG = CARPETA / "img"
GRITOS = CARPETA / "gritos"
CRIES = "https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/latest/"
YVELTAL = [
    "https://play.pokemonshowdown.com/sprites/ani/yveltal.gif",
    "https://img.pokemondb.net/sprites/black-white/anim/normal/yveltal.gif",
]
TOTAL_ORIGINALES = 1025

# ---- Cartas (Pokémon TCG API) ----
TCG_API = "https://api.pokemontcg.io/v2/cards"
TCG_IMG = "https://images.pokemontcg.io/"
CARTAS = CARPETA / "cartas"            # imágenes pequeñas de las cartas
SOBRES_DIR = CARPETA / "sobres"        # logos de colecciones (y tus fotos de sobres, si quieres ponerlas: basico.png, plus.png...)
# Colecciones cuyo logo sale en los sobres de la tienda
LOGOS_SOBRES = ["base1", "sv1", "sv3pt5", "swsh7", "sv8pt5", "swsh12", "sv2", "sv4", "sv3", "swsh12pt5", "xy1", "swsh3", "swsh45"]
MAX_ESPECIALES_EXTRA = 6               # cartas especiales extra como máximo por Pokémon o forma (súbelo para tener más)
# Pokémon "singulares": Ultraentes y Pokémon Paradoja (valen más, como los legendarios)
SINGULARES = {793, 794, 795, 796, 797, 798, 799, 803, 804, 805, 806,
              984, 985, 986, 987, 988, 989, 990, 991, 992, 993, 994, 995, 1005, 1006, 1009, 1010, 1020, 1021, 1022, 1023}
# Palabras que identifican una forma alterna en el nombre de una carta (en inglés)
FORMAS_TCG = {
    "attack": ["Attack Forme"], "defense": ["Defense Forme"], "speed": ["Speed Forme"],
    "origin": ["Origin Forme"], "sky": ["Sky Forme"], "therian": ["Therian Forme"], "blade": ["Blade Forme"],
    "heat": ["Heat Rotom"], "wash": ["Wash Rotom"], "frost": ["Frost Rotom"], "fan": ["Fan Rotom"], "mow": ["Mow Rotom"],
    "black": ["Black Kyurem"], "white": ["White Kyurem"], "resolute": ["Resolute Form"], "pirouette": ["Pirouette"],
    "unbound": ["Unbound"], "complete": ["Complete Forme"], "10": ["10%"],
    "midnight": ["Midnight"], "dusk": ["Dusk Form"], "dusk-mane": ["Dusk Mane"], "dawn-wings": ["Dawn Wings"],
    "ultra": ["Ultra Necrozma"], "ice": ["Ice Rider"], "shadow": ["Shadow Rider"],
    "rapid-strike": ["Rapid Strike"], "single-strike": ["Single Strike"], "crowned": ["Crowned"],
    "low-key": ["Low-Key", "Low Key"], "amped": ["Amped"], "terastal": ["Terastal"], "stellar": ["Stellar"],
    "eternal": ["Eternal"], "bloodmoon": ["Bloodmoon"], "school": ["School"],
    "wellspring-mask": ["Wellspring Mask"], "hearthflame-mask": ["Hearthflame Mask"], "cornerstone-mask": ["Cornerstone Mask"],
    "rock-star": ["Rock Star"], "pop-star": ["Pop Star"], "libre": ["Libre"], "belle": ["Belle"], "phd": ["Ph.D."],
}

# Formas que nos interesan: megaevoluciones (y regresiones primigenias), regionales y Gigamax
# (incluido el Eternamax de Eternatus)
FORMA = re.compile(r"-(mega|primal|alola|galar|hisui|paldea|gmax|eternamax)(?:-|$)")
LUGARES = {"alola": "Alola", "galar": "Galar", "hisui": "Hisui", "paldea": "Paldea"}

# Generación en la que se añadió cada tipo de forma regional
GEN_REGION = {"alola": 7, "galar": 8, "hisui": 8, "paldea": 9}
# Las megas clásicas y primigenias (generación 6) tienen id <= 10090 en PokeAPI;
# las posteriores (Leyendas Pokémon Z-A) se consideran de la generación 9.
ULTIMA_MEGA_CLASICA = 10090
GEN_RANGOS = [(151, 1), (251, 2), (386, 3), (493, 4), (649, 5), (721, 6), (809, 7), (905, 8), (1025, 9)]

# Las variantes de género que PokeAPI no tiene como ficha propia (Pyroar, Hippowdon...) usan este id:
# ID_GENERO + nº de Pokédex de la especie. Su imagen sale de las ilustraciones de Pokémon HOME.
ID_GENERO = 100000
# Especies con diferencias de género MUY visibles. Para añadir otra, escribe aquí su nombre en inglés
# (tal como sale en PokeAPI, p. ej. "unfezant") y vuelve a ejecutar el script.
# Meowstic, Indeedee, Basculegion y Oinkologne tienen ficha propia de hembra y entran solos.
GENERO_NOTABLE = {"hippopotas", "hippowdon", "unfezant", "frillish", "jellicent", "pyroar"}

# Formas que NO se incluyen (no tienen imagen propia o son idénticas a otra forma).
# Para quitar otra, añade aquí su nombre en inglés tal como sale en PokeAPI y vuelve a ejecutar el script.
FORMAS_EXCLUIDAS = {
    "koraidon-limited-build", "koraidon-swimming-build",
    "miraidon-low-power-mode", "miraidon-aquatic-mode",
    "pikachu-starter", "pikachu-cosplay", "eevee-starter", "greninja-battle-bond",
}

# Traducción de los nombres de las formas alternas (lo que no esté aquí sale en inglés)
FORMAS_ES = {
    "attack": "Forma Ataque", "defense": "Forma Defensa", "speed": "Forma Velocidad",
    "plant": "Manto Planta", "sandy": "Manto Arena", "trash": "Manto Basura",
    "origin": "Forma Origen", "altered": "Forma Alterada", "sky": "Forma Cielo", "land": "Forma Tierra",
    "heat": "Forma Calor", "wash": "Forma Lavado", "frost": "Forma Frío", "fan": "Forma Ventilador", "mow": "Forma Corte",
    "blue-striped": "Raya Azul", "white-striped": "Raya Blanca", "red-striped": "Raya Roja",
    "therian": "Forma Tótem", "incarnate": "Forma Avatar", "black": "Negro", "white": "Blanco",
    "resolute": "Forma Brío", "ordinary": "Forma Habitual", "pirouette": "Forma Danza", "aria": "Forma Lírica",
    "blade": "Forma Filo", "shield": "Forma Escudo", "small": "Tamaño Pequeño", "large": "Tamaño Grande",
    "average": "Tamaño Normal", "super": "Tamaño Supremo",
    "10": "Forma 10%", "50": "Forma 50%", "complete": "Forma Completa",
    "10-power-construct": "Forma 10%, Power Construct", "50-power-construct": "Forma 50%, Power Construct",
    "curly": "Forma Curvada", "droopy": "Forma Lánguida", "stretchy": "Forma Estirada",
    "unbound": "Forma Desatada", "confined": "Forma Contenida",
    "baile": "Estilo Apasionado", "pom-pom": "Estilo Animado", "pau": "Estilo Plácido", "sensu": "Estilo Refinado",
    "midday": "Forma Diurna", "midnight": "Forma Nocturna", "dusk": "Forma Crepuscular",
    "solo": "Forma Individual", "school": "Forma Banco", "busted": "Forma Descubierta", "disguised": "Forma Disfrazada",
    "dusk-mane": "Melena Crepuscular", "dawn-wings": "Alas del Alba", "ultra": "Forma Ultra",
    "original": "Color Original", "noice": "Cara Deshielo", "ice": "Jinete Glacial", "shadow": "Jinete Espectral",
    "hangry": "Forma Voraz", "full-belly": "Forma Saciada", "crowned": "Forma Suprema", "hero": "Forma Heroica",
    "rapid-strike": "Estilo Fluido", "single-strike": "Estilo Brusco", "low-key": "Forma Grave", "amped": "Forma Aguda",
    "three-segment": "Tres Segmentos", "two-segment": "Dos Segmentos", "family-of-four": "Familia de Cuatro",
    "family-of-three": "Familia de Tres", "blue-plumage": "Plumaje Azul", "yellow-plumage": "Plumaje Amarillo",
    "white-plumage": "Plumaje Blanco", "green-plumage": "Plumaje Verde", "terastal": "Forma Teracristal", "stellar": "Forma Astral",
    "sunny": "Forma Sol", "rainy": "Forma Lluvia", "snowy": "Forma Nieve", "sunshine": "Forma Soleada", "overcast": "Forma Encapotada",
    "battle-bond": "Vínculo", "ash": "Ash", "eternal": "Flor Eterna", "dada": "Papá", "bloodmoon": "Luna Sangrienta",
    "starter": "Compañero", "cosplay": "Cosplay", "rock-star": "Roquera", "belle": "Aristócrata", "pop-star": "Superstar",
    "phd": "Doctora", "libre": "Enmascarada", "wellspring-mask": "Máscara Fuente", "hearthflame-mask": "Máscara Horno",
    "cornerstone-mask": "Máscara Cimiento", "standard": "Modo Normal", "zen": "Modo Daruma",
    "combat-breed": "Raza Combatiente", "blaze-breed": "Raza Ardiente", "aqua-breed": "Raza Acuática",
}

ESPECIAL = {
    "mr-mime": "Mr. Mime", "mr-rime": "Mr. Rime", "mime-jr": "Mime Jr.",
    "farfetchd": "Farfetch'd", "sirfetchd": "Sirfetch'd",
    "nidoran-f": "Nidoran♀", "nidoran-m": "Nidoran♂",
    "type-null": "Type: Null", "flabebe": "Flabébé",
    "ho-oh": "Ho-Oh", "porygon-z": "Porygon-Z",
    "jangmo-o": "Jangmo-o", "hakamo-o": "Hakamo-o", "kommo-o": "Kommo-o",
    "wo-chien": "Wo-Chien", "chien-pao": "Chien-Pao",
    "ting-lu": "Ting-Lu", "chi-yu": "Chi-Yu",
}


# Textos de formas en español de España
EXTRA_ES = {
    "standard": "Modo Normal", "zen": "Modo Daruma",
    "combat-breed": "Raza Combatiente", "blaze-breed": "Raza Ardiente", "aqua-breed": "Raza Acuática",
    "curly": "Forma Curvada", "droopy": "Forma Lánguida", "stretchy": "Forma Estirada",
    "single-strike": "Estilo Brusco", "rapid-strike": "Estilo Fluido",
    "amped": "Forma Aguda", "low-key": "Forma Grave",
}


def descargar(url, binario=False, intentos=4, cabeceras=None, espera=30):
    """Descarga una URL. Devuelve None si no existe o si falla tras varios intentos."""
    for i in range(intentos):
        try:
            cab = {"User-Agent": "Mozilla/5.0"}
            if cabeceras:
                cab.update(cabeceras)
            req = urllib.request.Request(url, headers=cab)
            with urllib.request.urlopen(req, timeout=espera) as r:
                datos = r.read()
            return datos if binario else json.loads(datos)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def id_de_url(url):
    return int(url.rstrip("/").split("/")[-1])


def generacion(num):
    for tope, g in GEN_RANGOS:
        if num <= tope:
            return g
    return 9


def bonito(slug):
    if slug in ESPECIAL:
        return ESPECIAL[slug]
    return " ".join(p.capitalize() for p in slug.split("-"))


def extra_es(texto):
    return EXTRA_ES.get(texto, bonito(texto))


def nombre_forma(nombre, m, base, extra_base=""):
    """Nombre en español de una forma: Mega-Charizard X, Groudon Primigenio, Raichu de Alola..."""
    tipo = m.group(1)
    resto = nombre[m.end():].strip("-")
    adicionales = [extra_es(x) for x in (extra_base,) if x]
    if tipo == "mega":
        texto = f"Mega {base}"
        if resto:
            if len(resto) == 1:
                texto += " " + resto.upper()
            else:
                adicionales.append(extra_es(resto))
    elif tipo == "primal":
        texto = f"{base} Primigenio"
        if resto:
            adicionales.append(extra_es(resto))
    elif tipo == "gmax":
        texto = f"{base} Gigamax"
        if resto:
            adicionales.append(extra_es(resto))
    elif tipo == "eternamax":
        texto = f"{base} Eternamax"
    else:
        texto = f"{base} de {LUGARES[tipo]}"
        if resto:
            adicionales.append(extra_es(resto))
    if adicionales:
        texto += " (" + ", ".join(adicionales) + ")"
    return texto


def forma_es(resto):
    """Traduce el nombre de una forma alterna ('dusk-mane' -> 'Melena Crepuscular')."""
    if resto in FORMAS_ES:
        return FORMAS_ES[resto]
    return " ".join(FORMAS_ES.get(p, p.capitalize()) for p in resto.split("-"))


def buscar_base(base, ids_por_nombre):
    """Encuentra la especie aunque el nombre lleve palabras extra (p. ej. 'tatsugiri-curly').
    Devuelve (id, nombre_de_la_especie) o (None, None)."""
    partes = base.split("-")
    while partes:
        clave = "-".join(partes)
        if clave in ids_por_nombre:
            return ids_por_nombre[clave], clave
        partes.pop()
    return None, None


def descargar_especies():
    """Nombre en español, color, diferencias de género y variedades de cada Pokémon
    (se guardan para no repetir la descarga)."""
    archivo = CARPETA / "especies.json"
    datos = {}
    if archivo.exists():
        try:
            datos = {int(k): v for k, v in json.loads(archivo.read_text(encoding="utf-8")).items()}
        except Exception:
            datos = {}
    pendientes = [n for n in range(1, TOTAL_ORIGINALES + 1) if n not in datos or len(datos[n]) < 6]
    if pendientes:
        print(f"Descargando nombres en español y colores de {len(pendientes)} Pokémon...")

        def uno(n):
            info = descargar(API + f"pokemon-species/{n}")
            if not info:
                return n, None
            nombre = ""
            for x in info.get("names", []):
                if x["language"]["name"] == "es":
                    nombre = x["name"]
                    break
            color = (info.get("color") or {}).get("name", "")
            variedades = [[id_de_url(v["pokemon"]["url"]), v["pokemon"]["name"], bool(v.get("is_default"))]
                          for v in info.get("varieties", [])]
            return n, [nombre, color, bool(info.get("has_gender_differences")), variedades,
                       bool(info.get("is_legendary")), bool(info.get("is_mythical"))]

        with ThreadPoolExecutor(max_workers=8) as pool:
            for i, (n, valor) in enumerate(pool.map(uno, pendientes), start=1):
                if valor:
                    datos[n] = valor
                if i % 200 == 0 or i == len(pendientes):
                    print(f"  {i}/{len(pendientes)}")
        archivo.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    nombres = {n: v[0] for n, v in datos.items() if v[0]}
    colores = {n: v[1] for n, v in datos.items() if v[1]}
    extras = {n: {"gen": v[2], "var": v[3], "lg": "M" if v[5] else ("L" if v[4] else "")} for n, v in datos.items() if len(v) >= 6}
    return nombres, colores, extras


def construir_lista():
    print("Descargando la lista de Pokémon...")
    especies = descargar(API + f"pokemon-species?limit={TOTAL_ORIGINALES}")
    formas = descargar(API + "pokemon?limit=3000")
    if not especies or not formas:
        raise SystemExit("No se pudo descargar la lista. Revisa tu conexión a internet y vuelve a probar.")

    nombres_es, colores, extras = descargar_especies()
    ids_por_nombre = {}
    planas = {}     # forma "sencilla" de cada grupo (Mega Magearna), para unirla a sus variantes
    datos = []
    for e in especies["results"]:
        num = id_de_url(e["url"])
        if num > TOTAL_ORIGINALES:
            continue
        ids_por_nombre[e["name"]] = num
        ficha = {"id": num, "n": nombres_es.get(num) or bonito(e["name"]), "t": "o", "b": num, "g": generacion(num),
                 "co": colores.get(num, "")}
        clase = extras.get(num, {}).get("lg") or ("S" if num in SINGULARES else "")
        if clase:
            ficha["lg"] = clase      # L legendario, M mítico, S singular (Ultraente o Paradoja)
        datos.append(ficha)

    faltan = [d["n"] for d in datos if d["id"] not in nombres_es]
    if faltan:
        print(f"  Aviso: {len(faltan)} Pokémon sin nombre en español en PokeAPI (se usa el nombre en inglés).")
        (CARPETA / "sin_nombre_es.txt").write_text("\n".join(faltan) + "\n", encoding="utf-8")

    for p in formas["results"]:
        num = id_de_url(p["url"])
        nombre = p["name"]
        if num <= TOTAL_ORIGINALES:
            continue
        if "totem" in nombre or "cap" in nombre.split("-"):
            continue
        m = FORMA.search(nombre)
        if not m:
            continue
        base_slug = nombre[: m.start()]
        base_id, especie = buscar_base(base_slug, ids_por_nombre)
        if base_id is None:
            print("  Aviso: no encuentro la especie base de", nombre)
            base_id = 9999
            base_es, extra_base = bonito(base_slug), ""
        else:
            base_es = nombres_es.get(base_id) or bonito(especie)
            extra_base = base_slug[len(especie):].strip("-")
        grupo = m.group(1)
        tipo = "m" if grupo in ("mega", "primal") else ("g" if grupo in ("gmax", "eternamax") else "r")
        if tipo == "m":
            gen_forma = 6 if num <= ULTIMA_MEGA_CLASICA else 9
        elif tipo == "g":
            gen_forma = 8   # Gigantamax y Eternamax: Espada y Escudo
        else:
            gen_forma = GEN_REGION[m.group(1)]
        resto = nombre[m.end():].strip("-")
        ficha = {
            "id": num,
            "n": nombre_forma(nombre, m, base_es, extra_base),
            "t": tipo,
            "b": base_id,
            "g": generacion(base_id) if base_id != 9999 else 0,
            "gf": gen_forma,
            "co": colores.get(base_id, ""),
        }
        # Varias formas de lo mismo (Mega Tatsugiri, Gigamax de Toxtricity, Tauros de Paldea...):
        # se agrupan y en la Pokédex solo se ve una; el resto sale en el botón "Formas".
        ficha["_r"] = (extra_base + "-" + resto).strip("-")   # temporal: sirve para asignar cartas
        if base_id != 9999 and (extra_base or len(resto) > 1):
            ficha["grp"] = f"{base_id}:{grupo}"
        elif base_id != 9999 and not extra_base and not resto:
            planas[f"{base_id}:{grupo}"] = ficha
        datos.append(ficha)

    # Si una forma sencilla tiene variantes del mismo tipo (Mega Magearna y Mega Magearna Original),
    # entran todas en el mismo grupo y la sencilla es la que se ve en la rejilla.
    for clave, ficha in planas.items():
        if any(d.get("grp") == clave for d in datos):
            ficha["grp"] = clave

    conteo = {}
    for d in datos:
        if "grp" in d:
            conteo[d["grp"]] = conteo.get(d["grp"], 0) + 1
    vistos = set()
    ids_planas = {f["id"] for f in planas.values()}
    for d in sorted((x for x in datos if "grp" in x), key=lambda x: (0 if x["id"] in ids_planas else 1, x["id"])):
        if conteo[d["grp"]] < 2:
            del d["grp"]
        elif d["grp"] in vistos:
            d["h"] = 1          # oculto en la rejilla de la Pokédex
        else:
            vistos.add(d["grp"])

    # Formas alternas (Zygarde, Lycanroc, Deoxys...) y variantes de género
    slug_por_id = {v: k for k, v in ids_por_nombre.items()}
    ya = {d["id"] for d in datos}
    for num in sorted(extras):
        slug_esp = slug_por_id.get(num)
        if not slug_esp:
            continue
        base_es = nombres_es.get(num) or bonito(slug_esp)
        info = extras[num]
        hembra_propia = False
        for pid, slug, es_defecto in info["var"]:
            partes = slug.split("-")
            if es_defecto or pid in ya or "totem" in partes or "cap" in partes or FORMA.search(slug) or slug in FORMAS_EXCLUIDAS:
                continue
            resto = slug[len(slug_esp):].strip("-") if slug.startswith(slug_esp) else slug
            if resto == "male":
                continue
            if resto == "female":
                hembra_propia = True
                datos.append({"id": pid, "n": f"{base_es} (hembra)", "t": "s", "b": num, "g": generacion(num),
                              "co": colores.get(num, ""), "gn": "f"})
            else:
                datos.append({"id": pid, "n": f"{base_es} ({forma_es(resto)})", "t": "f", "b": num,
                              "g": generacion(num), "co": colores.get(num, ""), "_r": resto})
            ya.add(pid)
        if slug_esp in GENERO_NOTABLE and not hembra_propia:
            if not info["gen"]:
                print(f"  Aviso: PokeAPI no marca diferencias de género en {slug_esp}")
            datos.append({"id": ID_GENERO + num, "n": f"{base_es} (hembra)", "t": "s", "b": num,
                          "g": generacion(num), "co": colores.get(num, ""), "gn": "f"})

    # Orden: por número de Pokédex de la especie, el original primero y luego sus formas
    datos.sort(key=lambda d: (d["b"], 0 if d["t"] == "o" else 1, d["id"]))
    return datos


def descargar_evoluciones():
    """Líneas evolutivas: {id: [etapas_de_la_línea, etapa_de_este_pokémon, id_del_que_evoluciona]}.
    Lapras -> [1, 1, 0]; Machop -> [3, 1, 0]; Machoke -> [3, 2, 66]; Machamp -> [3, 3, 67]."""
    archivo = CARPETA / "evoluciones.json"
    if archivo.exists():
        try:
            datos = {int(k): v for k, v in json.loads(archivo.read_text(encoding="utf-8")).items()}
            if all(n in datos and len(datos[n]) >= 3 for n in range(1, TOTAL_ORIGINALES + 1)):
                return datos
        except Exception:
            pass
    print("Descargando las líneas evolutivas...")
    lista = descargar(API + "evolution-chain?limit=2000")
    if not lista:
        print("  Aviso: no se pudieron descargar las líneas evolutivas (el Poke-Akinator no tendrá esas pistas).")
        return {}
    urls = [c["url"] for c in lista["results"]]

    def recorrer(nodo, nivel, padre, salida):
        pid = id_de_url(nodo["species"]["url"])
        salida.append((pid, nivel, padre))
        for hijo in nodo.get("evolves_to", []):
            recorrer(hijo, nivel + 1, pid, salida)

    def una(url):
        info = descargar(url)
        if not info:
            return None
        salida = []
        recorrer(info["chain"], 1, 0, salida)
        return salida

    datos, fallos = {}, 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, salida in enumerate(pool.map(una, urls), start=1):
            if salida is None:
                fallos += 1
            else:
                total = max(n for _, n, _ in salida)
                for pid, n, padre in salida:
                    if pid <= TOTAL_ORIGINALES:
                        datos[pid] = [total, n, padre]
            if i % 100 == 0 or i == len(urls):
                print(f"  {i}/{len(urls)}")
    if fallos:
        print(f"  Aviso: fallaron {fallos} líneas evolutivas. Vuelve a ejecutar el script para reintentarlo.")
    elif datos:
        archivo.write_text(json.dumps(datos), encoding="utf-8")
    return datos


def descargar_stats(ids):
    """Las seis estadísticas base de cada Pokémon y forma (su suma sirve para valorar las cartas)."""
    archivo = CARPETA / "stats.json"
    datos = {}
    if archivo.exists():
        try:
            datos = {int(k): v for k, v in json.loads(archivo.read_text(encoding="utf-8")).items()}
        except Exception:
            datos = {}
    pendientes = sorted(i for i in ids if not isinstance(datos.get(i), list))      # (antes solo se guardaba el total)
    if pendientes:
        print(f"Descargando estadísticas base de {len(pendientes)} Pokémon...")

        def uno(i):
            info = descargar(API + f"pokemon/{i}")
            if not info:
                return i, None
            por_nombre = {s["stat"]["name"]: s["base_stat"] for s in info.get("stats", [])}
            orden = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
            return i, [por_nombre.get(n, 0) for n in orden]      # PS, Ataque, Defensa, At. Esp., Def. Esp., Velocidad

        with ThreadPoolExecutor(max_workers=8) as pool:
            for k, (i, valor) in enumerate(pool.map(uno, pendientes), start=1):
                if valor:
                    datos[i] = valor
                if k % 200 == 0 or k == len(pendientes):
                    print(f"  {k}/{len(pendientes)}")
        archivo.write_text(json.dumps(datos), encoding="utf-8")
    return datos


def descargar_tipos(ids_validos):
    """Devuelve {id: [tipo1, tipo2]} usando los 18 tipos de PokeAPI."""
    print("Descargando los tipos de cada Pokémon...")
    lista = descargar(API + "type?limit=100")
    if not lista:
        print("  Aviso: no se pudieron descargar los tipos.")
        return {}
    tipos = {}
    for t in lista["results"]:
        if t["name"] in ("unknown", "shadow", "stellar"):
            continue
        info = descargar(t["url"])
        if not info:
            print("  Aviso: no se pudo descargar el tipo", t["name"])
            continue
        for entrada in info["pokemon"]:
            pid = id_de_url(entrada["pokemon"]["url"])
            if pid in ids_validos:
                tipos.setdefault(pid, []).append((entrada["slot"], t["name"]))
    return {pid: [nombre for _, nombre in sorted(v)] for pid, v in tipos.items()}


EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}


def listar_fondos():
    """Prepara las carpetas fondos/menu y fondos/desafios y apunta qué imágenes propias hay."""
    base = Path(__file__).parent / "fondos"
    resultado = {}
    for tema in ("menu", "desafios"):
        carpeta = base / tema
        carpeta.mkdir(parents=True, exist_ok=True)
        resultado[tema] = sorted(
            f"fondos/{tema}/{f.name}" for f in carpeta.iterdir() if f.suffix.lower() in EXT_IMAGEN
        )
    (base / "lista.js").write_text(
        "window.FONDOS = " + json.dumps(resultado, ensure_ascii=False) + ";\n", encoding="utf-8"
    )
    (base / "LEEME.txt").write_text(
        "FONDOS PROPIOS\n"
        "==============\n"
        "Copia aquí tus imágenes (jpg, png, webp...) y ejecuta de nuevo crear_pokedex.py\n"
        "o actualizar_fondos.py para que la Pokédex las use:\n\n"
        "  fondos\\menu       -> fondo del menú principal (fotos, paisajes, fanarts...)\n"
        "  fondos\\desafios   -> fondo de los desafíos (volcanes, fuego, peligro...)\n\n"
        "Si una carpeta tiene imágenes, se usan solo esas. Si está vacía, la Pokédex usa\n"
        "sus propios fondos con ilustraciones oficiales de Pokémon.\n",
        encoding="utf-8",
    )
    print(f"Fondos propios: {len(resultado['menu'])} para el menú y {len(resultado['desafios'])} para los desafíos")


def bajar(tarea):
    ruta, urls = tarea
    if ruta.exists() and ruta.stat().st_size > 0:
        return True
    for u in urls:
        contenido = descargar(u, binario=True)
        if contenido:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(contenido)
            return True
    return False


def asegurar_pillow():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        pass
    print("Instalando Pillow (hace falta para calcular el color de megas y formas regionales)...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow", "-q"])
        import importlib
        importlib.invalidate_caches()
        import PIL  # noqa: F401
        return True
    except Exception:
        return False


def color_dominante(ruta):
    """Color más representativo de una imagen (ignora fondo transparente, blancos, grises y negros)."""
    import colorsys
    from PIL import Image
    im = Image.open(ruta).convert("RGBA").resize((64, 64))
    bins = {}
    tot = [0, 0, 0, 0]
    for r, g, b, a in im.getdata():
        if a < 200:
            continue
        tot[0] += 1; tot[1] += r; tot[2] += g; tot[3] += b
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.3 or v < 0.3:
            continue
        w = s * v
        e = bins.setdefault(int(h * 24) % 24, [0, 0, 0, 0])
        e[0] += w; e[1] += r * w; e[2] += g * w; e[3] += b * w
    if not tot[0]:
        return ""
    best = max(bins.values(), key=lambda e: e[0]) if bins else None
    if best and best[0] >= 0.05 * tot[0]:
        r, g, b = best[1] / best[0], best[2] / best[0], best[3] / best[0]
    else:   # Pokémon blanco, gris o negro: color medio
        r, g, b = tot[1] / tot[0], tot[2] / tot[0], tot[3] / tot[0]
    return "#%02x%02x%02x" % (int(r), int(g), int(b))


def colores_de_formas(datos):
    """Añade 'cf' (color propio) a megas y formas regionales. Devuelve True si cambió algo."""
    formas = [d for d in datos if d["t"] != "o"]
    if not formas or not asegurar_pillow():
        print("Aviso: sin Pillow las megas y formas regionales usarán el color de su tipo.")
        return False
    print("Calculando el color propio de megas, formas regionales, Gigamax y formas alternas...")
    cambiado = False
    for d in formas:
        ruta = IMG / "normal" / f"{d['id']}.png"
        if not ruta.exists():
            continue
        try:
            c = color_dominante(ruta)
        except Exception:
            c = ""
        if c and d.get("cf") != c:
            d["cf"] = c
            cambiado = True
    return cambiado


def recortar_yveltal():
    """El GIF trae mucho margen transparente: lo recorta y lo guarda como yveltal.webp animado."""
    origen, destino = CARPETA / "yveltal.gif", CARPETA / "yveltal.webp"
    if destino.exists() or not origen.exists() or not asegurar_pillow():
        return
    try:
        from PIL import Image, ImageSequence
        im = Image.open(origen)
        frames, tiempos = [], []
        for f in ImageSequence.Iterator(im):
            frames.append(f.convert("RGBA"))
            tiempos.append(f.info.get("duration", 60) or 60)
        caja = None
        for f in frames:
            b = f.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
            if b:
                caja = b if caja is None else (min(caja[0], b[0]), min(caja[1], b[1]), max(caja[2], b[2]), max(caja[3], b[3]))
        if not caja:
            return
        frames = [f.crop(caja) for f in frames]
        frames[0].save(destino, save_all=True, append_images=frames[1:], duration=tiempos, loop=0, lossless=True)
        print("Sprite de Yveltal recortado.")
    except Exception as e:
        print("Aviso: no se pudo recortar el sprite de Yveltal:", e)


def clave_api_tcg():
    """Clave opcional de la Pokémon TCG API (gratis en dev.pokemontcg.io): variable de entorno o tcg_api_key.txt."""
    clave = os.environ.get("POKEMONTCG_API_KEY", "").strip()
    archivo = Path(__file__).parent / "tcg_api_key.txt"
    if not clave and archivo.exists():
        clave = archivo.read_text(encoding="utf-8").strip()
    return clave


def descargar_cartas():
    """Descarga todas las cartas de Pokémon (sin entrenadores ni energías) de la Pokémon TCG API."""
    archivo = CARPETA / "cartas_api.json"
    if archivo.exists():
        try:
            cartas = json.loads(archivo.read_text(encoding="utf-8"))
            if cartas:
                return cartas
        except Exception:
            pass
    carpeta = CARPETA / "cartas_api"
    carpeta.mkdir(exist_ok=True)
    clave = clave_api_tcg()
    cab = {"X-Api-Key": clave} if clave else None
    consulta = urllib.parse.quote("nationalPokedexNumbers:[1 TO 1025]")
    base = f"{TCG_API}?q={consulta}&select=id,name,subtypes,rarity,nationalPokedexNumbers,set&pageSize=250&page="
    print("Descargando la lista de cartas de la Pokémon TCG API" + ("" if clave else " (sin clave: puede tardar más)") + "...")

    def pagina(n):
        f = carpeta / f"p{n}.json"
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                pass
        info = descargar(base + str(n), intentos=6, cabeceras=cab, espera=90)
        if not info or "data" not in info:
            return None
        info["data"] = [simplificar_carta(c) for c in info["data"]]
        f.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        return info

    primera = pagina(1)
    if not primera:
        print("  Aviso: no se pudo contactar con la Pokémon TCG API. Las cartas se omiten (vuelve a ejecutar el script más tarde).")
        return []
    total = primera.get("totalCount", len(primera["data"]))
    paginas = max(1, -(-total // 250))
    cartas = list(primera["data"])
    fallos = 0
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, info in enumerate(pool.map(pagina, range(2, paginas + 1)), start=2):
            if info:
                cartas.extend(info["data"])
            else:
                fallos += 1
            if i % 10 == 0 or i == paginas:
                print(f"  página {i}/{paginas}")
    if fallos:
        print(f"  Aviso: fallaron {fallos} páginas de cartas. Vuelve a ejecutar el script para completarlas (lo ya bajado se conserva).")
        return cartas
    archivo.write_text(json.dumps(cartas, ensure_ascii=False), encoding="utf-8")
    return cartas


def simplificar_carta(c):
    s = c.get("set") or {}
    return {"id": c.get("id", ""), "n": c.get("name", ""), "s": c.get("subtypes") or [], "r": c.get("rarity") or "",
            "d": c.get("nationalPokedexNumbers") or [], "f": s.get("releaseDate", ""), "set": s.get("name", "")}


def clase_rareza(rareza, subtipos):
    """0 normal · 1 holo · 2 especial (ex, V, GX...) · 3 ultra rara (full art, VMAX, ilustración) · 4 secreta (alt art, hyper)."""
    r = (rareza or "").lower().replace("-", " ")
    t = set(r.split())
    st = set(subtipos or [])
    if any(x in r for x in ("special illustration", "hyper", "secret", "rainbow", "black white")):
        return 4
    if t & {"vmax", "vstar", "ultra"} or any(x in r for x in ("illustration", "lv.x", "holo star", "trainer gallery", "amazing", "radiant")):
        return 3
    if st & {"VMAX", "VSTAR"}:
        return 3
    if t & {"v", "ex", "gx", "break", "prime", "legend", "shiny", "shining", "ace", "double", "star"} or st & {"V", "ex", "EX", "GX", "BREAK", "MEGA", "TAG TEAM", "Radiant", "Tera", "V-UNION", "LEGEND"}:
        return 2
    if "holo" in t:
        return 1
    return 0


def es_plana(subtipos):
    return not (set(subtipos or []) & {"V", "VMAX", "VSTAR", "ex", "EX", "GX", "BREAK", "MEGA", "TAG TEAM", "LEGEND",
                                       "Radiant", "Tera", "V-UNION", "Prime", "Star", "LV.X"})


def clasificar_carta(c):
    n, sub = c["n"], set(c["s"])
    if "MEGA" in sub or n.startswith("M ") or n.startswith("Mega ") or n.startswith("Primal "):
        return "m"
    for pref, region in (("Alolan ", "Alola"), ("Galarian ", "Galar"), ("Hisuian ", "Hisui"), ("Paldean ", "Paldea")):
        if n.startswith(pref):
            return "r:" + region
    if "VMAX" in sub:
        return "g"
    return "o"


def elegir_entrada(candidatos, nombre):
    """Entre varias formas del mismo tipo (Mega X o Y, Urshifu...) escoge la que cuadra con el nombre de la carta."""
    if not candidatos:
        return None
    if len(candidatos) == 1:
        return candidatos[0]
    palabras = set(re.split(r"[\s\-]+", nombre.lower()))
    for e in candidatos:
        r = e.get("_r", "").lower()
        if r and (r in palabras or any(k.lower() in nombre.lower() for k in FORMAS_TCG.get(r, []))):
            return e
    return sorted(candidatos, key=lambda e: e["id"])[0]


def destino_carta(c, por_b):
    if len(c["d"]) != 1:
        return None                    # cartas de equipo (varios Pokémon): se omiten
    ents = por_b.get(c["d"][0])
    if not ents:
        return None
    clase = clasificar_carta(c)
    if clase == "m":
        return elegir_entrada([e for e in ents if e["t"] == "m"], c["n"])
    if clase.startswith("r:"):
        return elegir_entrada([e for e in ents if e["t"] == "r" and clase[2:] in e["n"]], c["n"])
    if clase == "g":
        gm = [e for e in ents if e["t"] == "g"]
        if gm:
            return elegir_entrada(gm, c["n"])
    for e in ents:                     # formas alternas (Giratina Origen, Kyurem Negro...)
        if e["t"] == "f":
            kws = FORMAS_TCG.get(e.get("_r"))
            if kws and any(k.lower() in c["n"].lower() for k in kws):
                return e
    originales = [e for e in ents if e["t"] == "o"]
    return originales[0] if originales else None


def seleccionar_cartas(datos, cartas):
    """Para cada Pokémon o forma: 1 carta estándar, 1 especial y varias especiales extra (si existen)."""
    por_b = {}
    for d in datos:
        if d["id"] < ID_GENERO and d["t"] in ("o", "m", "r", "g", "f"):
            por_b.setdefault(d["b"], []).append(d)
    asignadas = {}
    for c in cartas:
        e = destino_carta(c, por_b)
        if e:
            asignadas.setdefault(e["id"], []).append(c)
    elegidas = []
    sin_carta = []
    for d in datos:
        lista = asignadas.get(d["id"])
        if not lista:
            if d["id"] < ID_GENERO and d["t"] in ("o", "m", "r", "g", "f"):
                sin_carta.append(d["n"])
            continue
        for c in lista:
            c["_rc"] = clase_rareza(c["r"], c["s"])
        nuevas_primero = sorted(lista, key=lambda c: c["f"], reverse=True)
        planas = [c for c in nuevas_primero if c["_rc"] <= 1 and es_plana(c["s"])]
        # estándar: la carta normal más reciente (o la más sencilla si solo hay cartas especiales)
        if planas:
            estandar = sorted(planas, key=lambda c: c["_rc"])[0]      # estable: a igual rareza, la más reciente
        else:
            estandar = sorted(nuevas_primero, key=lambda c: c["_rc"])[0]
        fija = ESTANDAR_FIJA.get(d["id"])
        if fija:
            estandar = next((c for c in lista if c["id"] == fija), estandar)
        restantes = [c for c in nuevas_primero if c is not estandar]
        restantes.sort(key=lambda c: -c["_rc"])      # estable: dentro de cada rareza, la más reciente primero
        especial = restantes[0] if restantes and restantes[0]["_rc"] >= 1 else None
        extras = [c for c in restantes[1:] if c["_rc"] >= 2][:MAX_ESPECIALES_EXTRA]
        elegidas.append([estandar["id"], d["id"], 0, estandar["_rc"], estandar["set"]])
        if especial:
            elegidas.append([especial["id"], d["id"], 1, especial["_rc"], especial["set"]])
        for c in extras:
            elegidas.append([c["id"], d["id"], 2, c["_rc"], c["set"]])
    return elegidas, sin_carta


def _hash(ruta):
    import hashlib
    return hashlib.md5(ruta.read_bytes()).hexdigest()


UMBRAL_DORSO = 12      # diferencia media (0-255) por debajo de la cual una imagen se considera el dorso

# Cartas que se descartan SIEMPRE (su imagen sale mal). Además puedes añadir códigos en pokedex_datos\cartas_excluir.txt
EXCLUIR_SIEMPRE = {"me55-27"}

# Carta estándar fija para un Pokémon (nº de Pokédex -> código de carta). Si no existe, se elige sola.
ESTANDAR_FIJA = {25: "base1-58"}      # Pikachu: la carta sencilla del Set Base

# Huellas (miniatura 12x16 en grises) del dorso de una carta Pokémon. Así el dorso se reconoce siempre,
# aunque todavía no exista pokedex_datos\dorso.png.
HUELLAS_DORSO = [
    [53, 50, 60, 65, 80, 86, 82, 80, 79, 78, 81, 67, 46, 74, 103, 126, 140, 143, 129, 151, 148, 155, 179, 101, 39, 111, 152, 114, 135, 128, 118, 147, 133, 129, 148, 96, 43, 87, 134, 128, 133, 125, 119, 120, 128, 142, 152, 87, 43, 89, 107, 155, 185, 175, 140, 101, 68, 75, 99, 70, 47, 84, 137, 222, 190, 124, 131, 150, 112, 74, 70, 50, 57, 136, 190, 211, 116, 112, 123, 131, 148, 111, 71, 52, 50, 157, 212, 198, 136, 90, 191, 198, 162, 170, 71, 45, 40, 84, 186, 215, 172, 137, 183, 208, 177, 207, 141, 47, 45, 60, 105, 198, 182, 159, 183, 188, 183, 201, 138, 55, 53, 67, 64, 90, 150, 157, 167, 182, 220, 137, 75, 48, 80, 92, 73, 63, 80, 108, 173, 197, 162, 92, 79, 48, 105, 156, 133, 117, 112, 115, 129, 133, 126, 127, 76, 46, 110, 152, 134, 141, 148, 121, 131, 138, 114, 155, 111, 41, 120, 201, 180, 170, 161, 128, 141, 132, 113, 90, 64, 46, 88, 125, 124, 121, 117, 92, 88, 73, 56, 52, 46, 53],
    [62, 82, 97, 126, 147, 153, 137, 153, 151, 152, 159, 162, 60, 117, 124, 121, 128, 124, 114, 138, 135, 131, 150, 172, 60, 147, 137, 121, 149, 131, 126, 144, 149, 135, 146, 143, 61, 107, 118, 133, 129, 129, 116, 108, 100, 112, 141, 136, 62, 101, 122, 192, 210, 183, 151, 116, 72, 65, 73, 87, 71, 100, 180, 228, 155, 105, 117, 158, 140, 87, 75, 66, 114, 154, 218, 187, 110, 118, 127, 131, 131, 148, 74, 69, 104, 184, 219, 186, 126, 84, 193, 206, 167, 183, 107, 54, 57, 120, 215, 208, 162, 137, 180, 209, 182, 198, 180, 88, 54, 68, 154, 207, 176, 157, 183, 198, 170, 213, 168, 113, 65, 68, 67, 131, 169, 162, 168, 172, 203, 197, 89, 74, 87, 68, 67, 61, 90, 121, 173, 207, 207, 121, 81, 65, 150, 128, 98, 89, 99, 105, 140, 142, 132, 109, 92, 64, 159, 150, 140, 144, 139, 127, 130, 145, 128, 135, 137, 59, 185, 157, 142, 147, 140, 114, 124, 131, 112, 125, 124, 62, 198, 195, 189, 179, 173, 134, 155, 136, 110, 79, 57, 58],
]


def huella(ruta):
    """Miniatura en grises de la imagen: sirve para reconocer el dorso aunque esté recomprimido o tenga otro tamaño."""
    from PIL import Image
    with Image.open(ruta) as im:
        return list(im.convert("L").resize((12, 16)).getdata())


def distancia(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def detectar_dorsos(elegidas, conocidos, usar_pillow):
    """Cartas cuya imagen es el dorso de relleno que la API sirve cuando aún no hay escaneo.
    1) Imágenes idénticas repetidas en varias cartas. 2) Imágenes que se parecen mucho al dorso (miniatura)."""
    por_hash = {}
    for c in elegidas:
        f = CARTAS / f"{c[0]}.png"
        if f.exists() and f.stat().st_size > 0:
            por_hash.setdefault(_hash(f), []).append(c[0])
    falsos, dorso = set(), None
    for h, ids in por_hash.items():
        if h in conocidos or len(ids) >= 3:
            conocidos.add(h)
            falsos.update(ids)
            if dorso is None or len(ids) > len(por_hash[dorso]):
                dorso = h
    ruta = (CARTAS / f"{por_hash[dorso][0]}.png") if dorso else None
    if ruta and ruta.exists():
        (CARPETA / "dorso.png").write_bytes(ruta.read_bytes())          # el dorso real de las cartas
    if usar_pillow:
        try:
            refs = [list(r) for r in HUELLAS_DORSO]
            if (CARPETA / "dorso.png").exists():
                refs.append(huella(CARPETA / "dorso.png"))
            for c in elegidas:
                f = CARTAS / f"{c[0]}.png"
                if c[0] in falsos or not f.exists() or f.stat().st_size == 0:
                    continue
                try:
                    if min(distancia(huella(f), r) for r in refs) < UMBRAL_DORSO:
                        falsos.add(c[0])
                except Exception:
                    pass
        except Exception:
            pass
    return falsos, ruta


def procesar_cartas(datos):
    """Selecciona las cartas, descarga sus imágenes y descarta las que no tienen imagen real."""
    cartas = descargar_cartas()
    if not cartas:
        if not (CARPETA / "cartas.js").exists():
            (CARPETA / "cartas.js").write_text("window.CARTAS = [];\n", encoding="utf-8")
        return
    archivo = CARPETA / "cartas_sin_imagen.json"
    estado = {"ids": [], "hashes": []}
    if archivo.exists():
        try:
            estado.update(json.loads(archivo.read_text(encoding="utf-8")))
        except Exception:
            pass
    excluidas, conocidos = set(estado["ids"]), set(estado["hashes"])
    manual = CARPETA / "cartas_excluir.txt"      # códigos de cartas con mala imagen, uno por línea (se pueden añadir a mano)
    codigos = set(EXCLUIR_SIEMPRE)
    if manual.exists():
        crudo = manual.read_bytes()
        texto = None
        for codif in ("utf-8-sig", "utf-16", "cp1252"):      # el Bloc de notas puede guardar en distintas codificaciones
            try:
                texto = crudo.decode(codif)
                break
            except UnicodeDecodeError:
                pass
        for linea in (texto or "").splitlines():
            linea = linea.split("#")[0].strip().strip("\ufeff")
            if linea:
                codigos.add(linea)
    ids_api = {c["id"].lower(): c["id"] for c in cartas}      # se ignoran mayúsculas/minúsculas
    for cod in sorted(codigos):
        real = ids_api.get(cod.lower())
        if real:
            excluidas.add(real)
        else:
            print(f"  Aviso: la carta '{cod}' no existe en la lista de la API (revisa el código)")
    if codigos:
        print(f"Cartas excluidas a mano: {', '.join(sorted(codigos))}")
    pillow = asegurar_pillow()
    temporales = set()      # cartas cuya imagen no se pudo bajar ahora (se reintentarán en otra ejecución)
    CARTAS.mkdir(exist_ok=True)
    for ronda in range(1, 6):
        disponibles = [c for c in cartas if c["id"] not in excluidas and c["id"] not in temporales]
        elegidas, sin_carta = seleccionar_cartas(datos, disponibles)
        tareas = []
        for c in elegidas:
            serie, numero = c[0].split("-", 1)
            tareas.append((CARTAS / f"{c[0]}.png", [f"{TCG_IMG}{serie}/{numero}.png"]))
        print(f"Imágenes de {len(tareas)} cartas (ronda {ronda})...")
        with ThreadPoolExecutor(max_workers=8) as pool:
            for i, ok in enumerate(pool.map(bajar, tareas), start=1):
                if i % 500 == 0 or i == len(tareas):
                    print(f"  {i}/{len(tareas)}")
        faltan = {c[0] for c in elegidas if not (CARTAS / f"{c[0]}.png").exists()}
        falsos, dorso = detectar_dorsos(elegidas, conocidos, pillow)
        if not (faltan or falsos):
            break
        excluidas |= falsos
        temporales |= faltan
        archivo.write_text(json.dumps({"ids": sorted(excluidas), "hashes": sorted(conocidos)}), encoding="utf-8")
        print(f"  {len(falsos)} cartas sin escaneo (solo dorso) y {len(faltan)} sin imagen: se sustituyen por otras")
    (CARPETA / "cartas.js").write_text("window.CARTAS = " + json.dumps(elegidas, ensure_ascii=False) + ";\n", encoding="utf-8")
    (CARPETA / "lista_cartas.txt").write_text(
        f"Cartas seleccionadas: {len(elegidas)}\n\nPokémon o formas SIN carta ({len(sin_carta)}):\n" + "\n".join(sin_carta) +
        f"\n\nCartas descartadas por no tener imagen real: {len(excluidas)}\n", encoding="utf-8")
    tipos_c = [sum(1 for c in elegidas if c[2] == k) for k in (0, 1, 2)]
    print(f"Cartas: {len(elegidas)} ({tipos_c[0]} estándar, {tipos_c[1]} especiales, {tipos_c[2]} especiales extra) | "
          f"Pokémon o formas sin carta: {len(sin_carta)} | descartadas por no tener imagen: {len(excluidas)}")


def guardar_datos(datos):
    limpios = [{k: v for k, v in d.items() if not k.startswith("_")} for d in datos]
    (CARPETA / "datos.js").write_text(
        "window.POKEDEX = " + json.dumps(limpios, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )


def main():
    CARPETA.mkdir(exist_ok=True)
    listar_fondos()
    datos = construir_lista()

    originales = sum(1 for d in datos if d["t"] == "o")
    regionales = sum(1 for d in datos if d["t"] == "r")
    megas = sum(1 for d in datos if d["t"] == "m")
    gigas = sum(1 for d in datos if d["t"] == "g")
    alternas = sum(1 for d in datos if d["t"] == "f")
    generos = sum(1 for d in datos if d["t"] == "s")
    (CARPETA / "lista_formas.txt").write_text(
        f"Formas alternas: {alternas} | Variantes de género: {generos}\n\n" +
        "\n".join(f"{d['n']}  (id {d['id']})" for d in datos if d["t"] in ("f", "s")) +
        "\n\nFormas agrupadas (solo se ve la primera en la Pokédex):\n" +
        "\n".join(f"{d['n']}{'  [oculta]' if d.get('h') else ''}" for d in datos if d.get("grp")) + "\n",
        encoding="utf-8",
    )
    print(f"Formas alternas: {alternas} | Variantes de género: {generos} (lista en pokedex_datos\\lista_formas.txt)")
    print(f"Originales: {originales} | Formas regionales: {regionales} | Megaevoluciones: {megas} | Gigamax: {gigas}")
    (CARPETA / "lista_gigamax.txt").write_text(
        f"Gigamax encontrados: {gigas}\n\n" + "\n".join(d["n"] for d in datos if d["t"] == "g") + "\n",
        encoding="utf-8",
    )

    nombres_megas = [d["n"] for d in datos if d["t"] == "m"]
    (CARPETA / "lista_megas.txt").write_text(
        f"Megaevoluciones encontradas: {len(nombres_megas)}\n\n" + "\n".join(nombres_megas) + "\n",
        encoding="utf-8",
    )
    print("La lista de megas encontradas se ha guardado en pokedex_datos\\lista_megas.txt")

    tipos = descargar_tipos({d["id"] for d in datos if d["id"] < ID_GENERO})
    sin_tipos = []
    for d in datos:
        d["ty"] = tipos.get(d["b"] if d["id"] >= ID_GENERO else d["id"], [])
        if not d["ty"]:
            sin_tipos.append(d["n"])
    print(f"Pokémon con tipos: {len(datos) - len(sin_tipos)} de {len(datos)}")
    if sin_tipos:
        (CARPETA / "sin_tipos.txt").write_text("\n".join(sin_tipos) + "\n", encoding="utf-8")
        print("Algunos no tienen tipos en PokeAPI; la lista está en pokedex_datos\\sin_tipos.txt")

    # Estadísticas base: sirven para valorar cada carta
    stats = descargar_stats({d["id"] for d in datos if d["id"] < ID_GENERO})
    for d in datos:
        v = stats.get(d["b"] if d["id"] >= ID_GENERO else d["id"])
        if isinstance(v, list) and any(v):
            d["st"] = v
            d["bst"] = sum(v)
        elif v:
            d["bst"] = v

    # Línea evolutiva (para el Poke-Akinator): solo los 1025 originales
    evo = descargar_evoluciones()
    for d in datos:
        if d["t"] == "o" and d["id"] in evo:
            d["ev"] = evo[d["id"]]
    print(f"Pokémon con línea evolutiva: {sum(1 for d in datos if 'ev' in d)} de {originales}")

    guardar_datos(datos)

    tareas = []
    for d in datos:
        for tipo in ("normal", "shiny"):
            sh = "shiny/" if tipo == "shiny" else ""
            ruta = IMG / tipo / f"{d['id']}.png"
            if d["id"] >= ID_GENERO:    # variante de género sin ficha propia: ilustración HOME de la hembra
                urls = [f"{SPR}other/home/{sh}female/{d['b']}.png", f"{SPR}{sh}female/{d['b']}.png"]
            else:
                urls = [
                    f"{SPR}other/official-artwork/{sh}{d['id']}.png",
                    f"{SPR}other/home/{sh}{d['id']}.png",
                    f"{SPR}{sh}{d['id']}.png",
                ]
            tareas.append((ruta, urls))
        # Grito: el de la forma y, si no existe, el de su especie base
        urls = [] if d["id"] >= ID_GENERO else [f"{CRIES}{d['id']}.ogg"]
        if d["t"] != "o" and d["b"] != 9999:
            urls.append(f"{CRIES}{d['b']}.ogg")
        tareas.append((GRITOS / f"{d['id']}.ogg", urls))
    # Sprite animado de Yveltal para la firma del menú
    tareas.append((CARPETA / "yveltal.gif", YVELTAL))

    # Logos de colecciones para los sobres de la tienda
    for serie in LOGOS_SOBRES:
        tareas.append((SOBRES_DIR / f"logo_{serie}.png", [f"{TCG_IMG}{serie}/logo.png"]))

    procesar_cartas(datos)
    print(f"Comprobando/descargando {len(tareas)} archivos: imágenes, gritos y sprite (los que ya tienes se saltan)...")
    fallos = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (tarea, ok) in enumerate(zip(tareas, pool.map(bajar, tareas)), start=1):
            if not ok:
                fallos.append(tarea[0].name)
            if i % 100 == 0 or i == len(tareas):
                print(f"  {i}/{len(tareas)}")

    recortar_yveltal()
    if colores_de_formas(datos):
        guardar_datos(datos)

    if fallos:
        print(f"No se pudieron descargar {len(fallos)} archivos. Vuelve a ejecutar el script para reintentarlo.")
    print("Listo. Ya puedes abrir pokedex_completa.html")


if __name__ == "__main__":
    main()
