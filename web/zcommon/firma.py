# web/zcommon/firma.py
# Panel de firma manuscrita (canvas HTML + pointer events: ratón, dedo o lápiz).
# La firma se guarda como data URL PNG ("data:image/png;base64,...") y se imprime en el parte PDF.
from __future__ import annotations

import json
from typing import Optional

from nicegui import ui

# Se evalúa con run_javascript (idempotente): funciona aunque la vista se monte tras conectar el cliente
_JS = """
window.akrFirma = window.akrFirma || {
  _c(id) { return document.getElementById('c' + id); },
  _pintar(c, dataUrl) {
    // offsetWidth no se ve afectado por la animación (scale) del diálogo
    const w = c.offsetWidth, h = c.offsetHeight, r = window.devicePixelRatio || 1;
    c.width = w * r; c.height = h * r;
    const ctx = c.getContext('2d');
    ctx.setTransform(r, 0, 0, r, 0, 0);
    ctx.lineWidth = 2.2; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#1f2933';
    c._vacia = !dataUrl;
    if (dataUrl) {
      const img = new Image();
      img.onload = () => ctx.drawImage(img, 0, 0, w, h);
      img.src = dataUrl;
    }
  },
  _eventos(c) {
    if (c._conEventos) return;
    c._conEventos = true;
    const pos = (e) => { const b = c.getBoundingClientRect();
      return [(e.clientX - b.left) * c.offsetWidth / b.width, (e.clientY - b.top) * c.offsetHeight / b.height]; };
    c.addEventListener('pointerdown', (e) => {
      e.preventDefault(); c.setPointerCapture(e.pointerId); c._trazo = true;
      const ctx = c.getContext('2d'), [x, y] = pos(e);
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 0.1, y + 0.1); ctx.stroke();
      c._vacia = false;
    });
    c.addEventListener('pointermove', (e) => {
      if (!c._trazo) return;
      const ctx = c.getContext('2d'), [x, y] = pos(e);
      ctx.lineTo(x, y); ctx.stroke();
    });
    const fin = () => { c._trazo = false; };
    c.addEventListener('pointerup', fin);
    c.addEventListener('pointercancel', fin);
  },
  // El contenido del diálogo se monta al abrirlo: se reintenta hasta que el canvas existe y tiene tamaño
  init(id, dataUrl, intentos = 40) {
    const c = this._c(id);
    if (!c || !c.offsetWidth) {
      if (intentos > 0) setTimeout(() => this.init(id, dataUrl, intentos - 1), 50);
      return;
    }
    this._eventos(c);
    this._pintar(c, dataUrl);
  },
  limpiar(id) { const c = this._c(id); if (c) this._pintar(c, null); },
  valor(id) { const c = this._c(id); return (!c || c._vacia) ? null : c.toDataURL('image/png'); },
};
"""


class PanelFirma:
    """Recuadro para que el cliente firme. Usar `iniciar()` cada vez que se muestre y `valor()` al guardar."""

    def __init__(self, etiqueta: str = "Firma del cliente", alto: int = 170) -> None:
        with ui.column().classes("w-full gap-1"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(etiqueta).classes("text-subtitle2 text-weight-bold text-primary")
                ui.button("Borrar firma", icon="backspace", on_click=self.limpiar) \
                    .props("flat dense no-caps color=red size=sm")
            self.canvas = ui.element("canvas").classes("w-full rounded-borders").style(
                f"height: {alto}px; background: #fff; border: 1px dashed #9aa5b1; "
                "touch-action: none; cursor: crosshair;")
            ui.label("Firme dentro del recuadro con el ratón, el dedo o un lápiz.").classes("text-caption t-faint")

    def iniciar(self, data_url: Optional[str] = None) -> None:
        ui.run_javascript(_JS + f"; akrFirma.init({self.canvas.id}, {json.dumps(data_url)})")

    def limpiar(self) -> None:
        ui.run_javascript(f"akrFirma.limpiar({self.canvas.id})")

    async def valor(self) -> Optional[str]:
        """Data URL PNG de la firma, o None si el recuadro está vacío."""
        return await ui.run_javascript(f"akrFirma.valor({self.canvas.id})", timeout=5)
