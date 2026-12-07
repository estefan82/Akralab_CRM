# web/zcommon/tema.py
# Tema claro/oscuro configurable. Todo ocurre en el navegador: la preferencia se guarda en una cookie
# (no en localStorage, porque el login hace localStorage.clear()) y no interviene la API ni el servidor.
from nicegui import ui

COOKIE = "akralab_tema"

# Paleta "acero": oscuro = grafito pavonado, claro = chapa galvanizada. Las clases t-* son las únicas
# que deben usar las vistas para fondos/textos neutros; el color de Quasar (primary, positive...) se mantiene.
_CSS = """
<style>
html[data-tema="dark"] {
  --t-chrome: #1b1f24;  --t-chrome-text: #e6e9ed;
  --t-canvas: #23282e;  --t-panel: #2b3138;  --t-row: #343b43;  --t-active: #3b4652;
  --t-text: #e6e9ed;    --t-muted: #b8c0c8;  --t-faint: #9aa3ad; --t-border: #3a424b;
  --q-dark-page: #1f2328; --q-dark: #2b3138;
  /* Fondos de botón/aviso con texto blanco >= 4.5:1; como color de texto se aclaran más abajo */
  --q-primary: #2f78bd; --q-positive: #1e7b34; --q-negative: #c62828;
  color-scheme: dark;
}
html[data-tema="light"] {
  --t-chrome: #e4e8ec;  --t-chrome-text: #1c2228;
  --t-canvas: #f4f6f8;  --t-panel: #ffffff;  --t-row: #eaeef2;  --t-active: #d3dce5;
  --t-text: #1c2228;    --t-muted: #47515b;  --t-faint: #5f6973; --t-border: #cfd6dd;
  --q-primary: #1f5f99; --q-positive: #1e7b34; --q-negative: #c62828;
  color-scheme: light;
}
/* En oscuro, primary/positive/negative usados como TEXTO necesitan tonos claros (>= 4.5:1 sobre paneles).
   Van en la capa de importantes de Quasar para poder ganar a sus utilidades text-* (también !important). */
@layer quasar_importants {
  html[data-tema="dark"] .text-primary  { color: #7db4e6 !important; }
  html[data-tema="dark"] .text-positive { color: #4cc06a !important; }
  html[data-tema="dark"] .text-negative { color: #ff7b7b !important; }
}
html[data-tema="light"] body { background: var(--t-canvas); color: var(--t-text); }

.t-chrome { background: var(--t-chrome); color: var(--t-chrome-text); border-color: var(--t-border); }
.t-canvas { background: var(--t-canvas); color: var(--t-text); }
.t-panel  { background: var(--t-panel);  color: var(--t-text); box-shadow: 0 0 0 1px var(--t-border); }
.t-row    { background: var(--t-row);    color: var(--t-text); }
.t-text   { color: var(--t-text); }
.t-muted  { color: var(--t-muted); }
.t-faint  { color: var(--t-faint); }
.t-border { border-color: var(--t-border); }
.t-nav:hover, .t-nav.t-active { background: var(--t-active); }
html[data-tema="light"] .q-separator { background: var(--t-border); }

/* Icono del conmutador: muestra la acción disponible (sol en oscuro, luna en claro) */
html[data-tema="dark"] .t-solo-light, html[data-tema="light"] .t-solo-dark { display: none; }

/* ===================== Layout: menú lateral + barra superior ===================== */
html[data-tema="dark"] {
  --t-side: #121a24; --t-side-text: #d5dde6; --t-side-muted: #8d9aa8; --t-side-hover: rgba(255,255,255,.07);
  --t-side-on: #2f78bd; --t-side-line: #223042; --t-topbar: #1b1f24;
}
html[data-tema="light"] {
  --t-side: #0f2a44; --t-side-text: #e3ebf3; --t-side-muted: #9fb3c8; --t-side-hover: rgba(255,255,255,.08);
  --t-side-on: #1f6fbf; --t-side-line: #1d3a58; --t-topbar: #ffffff;
  --t-canvas: #f3f5f8;
}
.nicegui-content.t-page { padding: 20px 24px; background: var(--t-canvas); min-height: 100%; }
.q-page-container { background: var(--t-canvas); }
.t-content { max-width: 1680px; margin: 0 auto; }

.t-topbar { background: var(--t-topbar) !important; color: var(--t-text);
  border-bottom: 1px solid var(--t-border); min-height: 60px; }
.t-topbar-btn { color: var(--t-muted); }
.t-crumb-actual { font-weight: 600; color: var(--t-text); }
.t-crumbs { font-size: 15px; overflow: hidden; }

.t-side, .t-side .q-drawer__content { background: var(--t-side) !important; color: var(--t-side-text); }
.t-side.nicegui-drawer { padding: 0; gap: 0; }
.t-side-body { height: 100%; padding: 0 12px 10px; }
.t-side-brand { min-height: 60px; padding: 10px 4px; border-bottom: 1px solid var(--t-side-line); margin-bottom: 8px; }
.t-logo { width: 38px; height: 38px; min-width: 38px; border-radius: 10px; display: flex; align-items: center;
  justify-content: center; background: var(--t-side-on); color: #fff; }
.t-brand-name { font-weight: 800; letter-spacing: .04em; font-size: 15px; color: #fff; line-height: 1.2; }
.t-brand-sub { font-size: 12px; color: var(--t-side-muted); line-height: 1.2; }
.t-side-scroll .q-scrollarea__content { padding: 0; }
.t-side-caption { font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  color: var(--t-side-muted); padding: 10px 12px 6px; }

/* Nivel 1 (grupos) y nivel 2 (páginas): mismo aspecto de fila con icono */
.t-side .q-btn { color: var(--t-side-text); }
.t-side-item.q-btn, .t-side-group { min-height: 42px; border-radius: 8px; padding: 0 12px; font-size: 14px; font-weight: 500; }
.t-side-item .q-icon, .t-side-group .q-item__section--avatar .q-icon { font-size: 21px; margin-right: 12px; color: var(--t-side-muted); }
.t-side-group .q-item__section--avatar { min-width: 0; padding-right: 0; }
.t-side-item.q-btn:hover, .t-side-group:hover { background: var(--t-side-hover); }
.t-side-exp .q-expansion-item__content, .t-side-exp .nicegui-expansion-content { padding: 2px 0 4px; gap: 2px; }
html[data-tema="dark"] body { background: var(--t-canvas); }
.t-side-exp .q-item__label { color: var(--t-side-text); }
.t-side-muted { color: var(--t-side-muted) !important; }
.t-nivel-1.t-side-item.q-btn { padding-left: 24px; font-size: 13.5px; }
.t-nivel-1.t-side-item .q-icon { font-size: 19px; }
.t-side-current.q-btn { color: #fff; font-weight: 700; }
.t-side-current .q-icon { color: #fff !important; }

/* Nivel 3: vistas de la página activa, con guía vertical */
.t-side-subs { margin: 2px 0 6px 22px; padding-left: 12px; border-left: 1px solid var(--t-side-line); }
.t-side-subs.t-nivel-1 { margin-left: 34px; }
.t-side-sub.q-btn { min-height: 34px; border-radius: 6px; padding: 0 12px; font-size: 13px; color: var(--t-side-muted); }
.t-side-sub.q-btn:hover { background: var(--t-side-hover); color: var(--t-side-text); }
.t-side-on.q-btn { background: var(--t-side-on) !important; color: #fff !important; font-weight: 600; }

/* Modo compacto (solo iconos) */
.t-side-mini.q-btn { width: 44px; height: 44px; margin: 2px auto; color: var(--t-side-muted); }
.t-side-mini.q-btn:hover { background: var(--t-side-hover); color: #fff; }
.t-side-mini.t-side-current.q-btn { background: var(--t-side-on); color: #fff; }
.t-side-foot.q-btn { margin-top: 6px; border-top: 1px solid var(--t-side-line); border-radius: 0 0 8px 8px; color: var(--t-side-muted); }
.q-drawer--mini .t-side-body { padding: 0 8px 10px; }
.q-drawer--mini .t-side-brand { justify-content: center; padding: 10px 0; }
.q-drawer--mini .t-side-foot.q-btn { padding: 0; justify-content: center; }
.q-drawer--mini .t-side-foot .q-icon { margin-right: 0; }
.t-side .q-btn:focus-visible { outline: 2px solid #9cc7f0; outline-offset: -2px; }

/* KPIs del dashboard */
.t-kpi { border-radius: 12px; }
/* Filas con q-col-gutter: compensan el margen negativo para alinear con las tarjetas */
.t-grid { width: calc(100% + 16px); }
.t-kpi-icon { width: 48px; height: 48px; min-width: 48px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
.t-panel.q-card { border-radius: 12px; }

.q-btn:focus-visible { outline: 2px solid var(--q-primary); outline-offset: 2px; }
@media (prefers-reduced-motion: no-preference) {
  body, .t-chrome, .t-canvas, .t-panel, .t-row { transition: background-color .2s ease, color .2s ease; }
}
</style>
"""

# Se ejecuta en <head> antes de pintar: fija data-tema al instante (sin parpadeo) y, cuando Quasar
# ya está montado, sincroniza su modo oscuro para que inputs, tablas y menús sigan el tema.
_JS = """
<script>
(function () {
  var K = "%s";
  function leer() {
    var m = document.cookie.match(new RegExp("(?:^|; )" + K + "=(dark|light)"));
    return m ? m[1] : null;
  }
  function aplicar(t) {
    document.documentElement.dataset.tema = t;
    if (window.Quasar && Quasar.Dark) Quasar.Dark.set(t === "dark");
  }
  window.akralabTema = {
    set: function (t) {
      document.cookie = K + "=" + t + "; max-age=31536000; path=/; SameSite=Lax";
      aplicar(t);
      // Aviso al servidor (ui.on("akralab_tema")) para las vistas que pintan colores, como el dashboard
      if (window.emitEvent) emitEvent("akralab_tema", t);
    },
    toggle: function () {
      this.set(document.documentElement.dataset.tema === "dark" ? "light" : "dark");
    }
  };
  // Sin preferencia guardada: se mantiene el oscuro de siempre
  var inicial = leer() || "dark";
  aplicar(inicial);
  document.addEventListener("DOMContentLoaded", function () { aplicar(leer() || inicial); });
})();
</script>
""" % COOKIE


def instalar_tema() -> None:
    """Registra CSS y script del tema en todas las páginas (llamar una vez al arrancar)."""
    ui.add_head_html(_JS + _CSS, shared=True)


def boton_tema() -> None:
    """Botón del header que alterna claro/oscuro sin pasar por el servidor."""
    with ui.button().props('flat round aria-label="Cambiar tema claro/oscuro"') \
            .on("click", js_handler="() => window.akralabTema.toggle()"):
        ui.icon("light_mode").classes("t-solo-dark")
        ui.icon("dark_mode").classes("t-solo-light")
        ui.tooltip("Cambiar tema claro/oscuro")
