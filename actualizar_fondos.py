"""
Actualiza la lista de fondos propios (rápido, sin descargar nada).

Uso:
  1. Copia tus imágenes en las carpetas 'fondos\\menu' y 'fondos\\desafios'
     (se crean al ejecutar este script o crear_pokedex.py).
  2. Ejecuta:  python actualizar_fondos.py
  3. Recarga pokedex_completa.html en el navegador.
"""
import json
from pathlib import Path

EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}


def main():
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
    print(f"Fondos propios: {len(resultado['menu'])} para el menú y {len(resultado['desafios'])} para los desafíos")
    print("Listo. Recarga pokedex_completa.html")


if __name__ == "__main__":
    main()
