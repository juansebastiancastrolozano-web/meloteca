"""
📥 DOWNLOAD VIEW — Lee dl_state.json del worker.
"""
import os, sys, json
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib, Pango

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE_FILE = os.path.expanduser("~/meloteca/data/dl_state.json")

class DownloadView(Gtk.Box):
    def __init__(self, library=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr.set_margin_start(24); hdr.set_margin_top(20); hdr.set_margin_bottom(16)
        title = Gtk.Label()
        title.set_markup('<span size="x-large" fgcolor="#a855f7" weight="bold">Descargas</span>')
        title.set_halign(Gtk.Align.START); hdr.append(title)
        sub = Gtk.Label(label='Un album a la vez. Maxima calidad. Sin apuros.')
        sub.set_css_classes(['home-subtitle']); sub.set_halign(Gtk.Align.START); hdr.append(sub)
        self.append(hdr)
        
        self.listbox = Gtk.ListBox()
        self.listbox.set_css_classes(['tracklist'])
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.set_margin_start(24); self.listbox.set_margin_end(24)
        
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True); scroller.set_child(self.listbox)
        self.append(scroller)
        
        GLib.timeout_add(1000, self._refresh)
    
    def _read(self):
        try:
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE) as f:
                    return json.load(f)
        except: pass
        return {}
    
    def _refresh(self):
        self.listbox.remove_all()
        data = self._read()
        
        current = data.get('current')
        queue = data.get('queue', [])
        history = data.get('history', [])
        
        if current:
            sec = Gtk.Label()
            sec.set_markup('<span fgcolor="#a855f7" weight="bold">Descargando ahora</span>')
            sec.set_halign(Gtk.Align.START); sec.set_margin_start(8); sec.set_margin_bottom(4)
            self.listbox.append(sec)
            
            detail = current.get('detail', '')
            track = current.get('track', '')
            tnum = current.get('track_num', 0)
            total = current.get('total', 0)
            done = current.get('done', 0)
            
            # Barra de progreso
            pct = current.get('progress', 0)
            if pct > 0:
                progress = Gtk.ProgressBar()
                progress.set_fraction(pct); progress.set_size_request(-1, 6)
                progress.set_margin_start(8); progress.set_margin_end(8); progress.set_margin_bottom(4)
                self.listbox.append(progress)
            
            if track:
                self._row('⬇', f'{current["query"]}', f'Track {tnum}/{total}: {track} ({done}/{total} completados)')
            else:
                self._row('⬇', current['query'], detail or 'Descargando...')
        
        if queue:
            sec = Gtk.Label()
            sec.set_markup('<span fgcolor="#888" weight="bold">En cola</span>')
            sec.set_halign(Gtk.Align.START); sec.set_margin_start(8); sec.set_margin_top(12); sec.set_margin_bottom(4)
            self.listbox.append(sec)
            for q in queue:
                self._row('...', q, 'Pendiente')
        
        if history:
            sec = Gtk.Label()
            sec.set_markup('<span fgcolor="#888" weight="bold">Historial</span>')
            sec.set_halign(Gtk.Align.START); sec.set_margin_start(8); sec.set_margin_top(12); sec.set_margin_bottom(4)
            self.listbox.append(sec)
            for h in reversed(history[-15:]):
                icon = '✓' if h.get('status') == 'Completado' else '✗'
                self._row(icon, h['query'], h.get('status', ''))
        
        if not current and not queue and not history:
            empty = Gtk.Label()
            empty.set_markup('<span fgcolor="#666">No hay descargas.\nEscribi "descargar Artista Album" en Erudito</span>')
            empty.set_halign(Gtk.Align.CENTER); empty.set_margin_top(40)
            empty.set_justify(Gtk.Justification.CENTER)
            self.listbox.append(empty)
        
        return True
    
    def _row(self, icon, text, sub_text):
        row = Gtk.Box(spacing=10, css_classes=['track-row'])
        row.set_margin_start(6); row.set_margin_end(6)
        ic = Gtk.Label(label=icon); ic.set_css_classes(['track-num']); row.append(ic)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); info.set_hexpand(True)
        t = Gtk.Label(label=text); t.set_css_classes(['track-title'])
        t.set_halign(Gtk.Align.START); t.set_ellipsize(Pango.EllipsizeMode.END)
        info.append(t)
        s = Gtk.Label(label=sub_text); s.set_css_classes(['q-artist']); s.set_halign(Gtk.Align.START)
        info.append(s); row.append(info)
        badge = Gtk.Label(label='FLAC'); badge.set_css_classes(['quality-badge']); row.append(badge)
        self.listbox.append(row)
