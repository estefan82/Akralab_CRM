"""Hook PostToolUse: revisa los comentarios de los .py editados según las reglas de CLAUDE.md."""
import io
import json
import re
import sys
import tokenize

# Palabras prohibidas en comentarios y docstrings (provocan warning al hacer commit)
PROHIBIDAS = re.compile(r"\bTODO\b|\b[Mm][ée]todos?\b")
sys.stderr.reconfigure(encoding="utf-8")


def textos_de_comentarios(codigo: str):
    """Devuelve (línea, texto) de cada comentario y cadena triple (docstrings)."""
    try:
        for tok in tokenize.generate_tokens(io.StringIO(codigo).readline):
            if tok.type == tokenize.COMMENT:
                yield tok.start[0], tok.string
            elif tok.type == tokenize.STRING and re.match(r'^[rRbBuUfF]*("""|\'\'\')', tok.string):
                yield tok.start[0], tok.string
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    ruta = (datos.get("tool_input") or {}).get("file_path", "")
    if not ruta.endswith(".py"):
        return 0
    try:
        with open(ruta, encoding="utf-8") as f:
            codigo = f.read()
    except OSError:
        return 0

    fallos = []
    for linea, texto in textos_de_comentarios(codigo):
        for m in PROHIBIDAS.finditer(texto):
            fallos.append(f"  línea {linea}: '{m.group(0)}'")
    if not fallos:
        return 0

    print(
        f"Reglas de comentarios incumplidas en {ruta}:\n" + "\n".join(fallos)
        + "\nNo uses 'TODO' y escribe 'method' en lugar de 'método'. Corrígelo.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
