# web/zcommon/config_ui.py
# Lectura de web/config.ini (configparser). Si falta el archivo o una clave, se usan los valores por defecto.
from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

RUTA_INI = Path(__file__).resolve().parent.parent / "config.ini"


@dataclass(frozen=True)
class ConfigUI:
    menu_visible: bool = True
    menu_compacto: bool = False
    dashboard_visible: bool = True
    dashboard_secciones: frozenset[str] = frozenset({"ventas", "compras"})
    dashboard_meses: int = 12

    def dashboard_en(self, grupo: str | None) -> bool:
        """¿El grupo del menú (ventas, compras...) tiene dashboard?"""
        return bool(grupo) and grupo in self.dashboard_secciones


def cargar(ruta: Path = RUTA_INI) -> ConfigUI:
    base = ConfigUI()
    ini = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    ini.read(ruta, encoding="utf-8")

    secciones = ini.get("dashboard", "secciones", fallback=None)
    return ConfigUI(
        menu_visible=ini.getboolean("menu", "visible", fallback=base.menu_visible),
        menu_compacto=ini.getboolean("menu", "compacto", fallback=base.menu_compacto),
        dashboard_visible=ini.getboolean("dashboard", "visible", fallback=base.dashboard_visible),
        dashboard_secciones=(frozenset(x.strip().lower() for x in secciones.split(",") if x.strip())
                             if secciones is not None else base.dashboard_secciones),
        dashboard_meses=max(1, min(36, ini.getint("dashboard", "meses", fallback=base.dashboard_meses))),
    )


CFG = cargar()
