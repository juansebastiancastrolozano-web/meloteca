"""
🚪 MELOTECA ONBOARDING — Primer arranque. "Hola, ¿quién sos y dónde está tu música?"
Solo se muestra UNA vez. Después, Meloteca arranca directo.
"""

import os
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gtk, Gdk, Pango, GLib

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.config import get_config

CSS_ONBOARDING = """
.onboarding-bg { background: #0c0c0c; }
.onboarding-card { 
    background: #111; 
    border: 1px solid #1a1a1a; 
    border-radius: 16px;
    padding: 40px; 
}
.onboarding-title { font-size: 32px; font-weight: 900; color: #a855f7; }
.onboarding-subtitle { font-size: 14px; color: #888; margin-top: 6px; }
.onboarding-label { font-size: 12px; font-weight: 700; color: #999; margin-top: 24px; margin-bottom: 6px; letter-spacing: 1px; }

.onboarding-entry {
    background: #151515; border: 1px solid #222; border-radius: 10px;
    padding: 12px 16px; font-size: 15px; color: #ccc;
}
.onboarding-entry:focus { border-color: #a855f7; }

.onboarding-folder-btn {
    background: #151515; border: 1px solid #222; border-radius: 10px;
    padding: 12px 16px; font-size: 13px; color: #888;
}
.onboarding-folder-btn:hover { border-color: #a855f7; color: #ccc; }
.onboarding-folder-btn.active { border-color: #a855f7; color: #ccc; }

.onboarding-start-btn {
    background: #a855f7; color: #000; border: none;
    font-size: 16px; font-weight: 700; padding: 14px 40px; 
    border-radius: 28px; margin-top: 32px;
    letter-spacing: 1px;
}
.onboarding-start-btn:hover { background: #c084fc; }
.onboarding-start-btn:disabled { background: #333; color: #666; }

.onboarding-error { font-size: 11px; color: #f87171; margin-top: 8px; }
.onboarding-hint { font-size: 11px; color: #555; margin-top: 4px; }
"""


class OnboardingView(Gtk.Box):
    """
    Pantalla de bienvenida.
    Se embebe en el content_stack de MelotecaWindow.
    Cuando el usuario completa, llama a on_complete(name, music_dir).
    """

    def __init__(self, on_complete=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['onboarding-bg'])
        self.on_complete = on_complete
        self._selected_folder = ""
        self.set_halign(Gtk.Align.FILL)
        self.set_valign(Gtk.Align.FILL)
        self.set_hexpand(True)
        self.set_vexpand(True)

        # Centrado vertical y horizontal
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_halign(Gtk.Align.CENTER)
        outer.set_valign(Gtk.Align.CENTER)
        outer.set_hexpand(True)
        outer.set_vexpand(True)

        # Tarjeta central
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.set_css_classes(['onboarding-card'])
        card.set_halign(Gtk.Align.CENTER)
        card.set_size_request(520, -1)

        # Logo / Título
        title = Gtk.Label(label="Meloteca")
        title.set_css_classes(['onboarding-title'])
        title.set_halign(Gtk.Align.START)
        card.append(title)

        subtitle = Gtk.Label(label="El explorador de álbumes definitivo. Tu música, en tus términos.")
        subtitle.set_css_classes(['onboarding-subtitle'])
        subtitle.set_halign(Gtk.Align.START)
        subtitle.set_wrap(True)
        card.append(subtitle)

        # ─── Nombre ───
        name_label = Gtk.Label(label="TU NOMBRE")
        name_label.set_css_classes(['onboarding-label'])
        name_label.set_halign(Gtk.Align.START)
        card.append(name_label)

        self.name_entry = Gtk.Entry()
        self.name_entry.set_css_classes(['onboarding-entry'])
        self.name_entry.set_placeholder_text("¿Cómo querés que te llame?")
        self.name_entry.connect('changed', self._on_field_changed)
        card.append(self.name_entry)

        # ─── Carpeta de música ───
        folder_label = Gtk.Label(label="¿DÓNDE ESTÁN TUS ÁLBUMES?")
        folder_label.set_css_classes(['onboarding-label'])
        folder_label.set_halign(Gtk.Align.START)
        card.append(folder_label)

        self.folder_btn = Gtk.Button()
        self.folder_btn.set_css_classes(['onboarding-folder-btn'])
        self.folder_btn.set_halign(Gtk.Align.FILL)
        self._update_folder_label()
        self.folder_btn.connect('clicked', self._browse_folder)
        card.append(self.folder_btn)

        folder_hint = Gtk.Label(label="Seleccioná la carpeta donde guardás tu música. Meloteca buscará álbumes en subcarpetas (Artista/Álbum).")
        folder_hint.set_css_classes(['onboarding-hint'])
        folder_hint.set_halign(Gtk.Align.START)
        folder_hint.set_wrap(True)
        card.append(folder_hint)

        # ─── Error ───
        self.error_label = Gtk.Label(label="")
        self.error_label.set_css_classes(['onboarding-error'])
        self.error_label.set_halign(Gtk.Align.START)
        self.error_label.set_visible(False)
        card.append(self.error_label)

        # ─── Botón Comenzar ───
        self.start_btn = Gtk.Button(label="COMENZAR")
        self.start_btn.set_css_classes(['onboarding-start-btn'])
        self.start_btn.set_halign(Gtk.Align.CENTER)
        self.start_btn.set_sensitive(False)
        self.start_btn.connect('clicked', self._on_start)
        card.append(self.start_btn)

        outer.append(card)
        self.append(outer)

    def _update_folder_label(self):
        if self._selected_folder:
            self.folder_btn.set_label(f"📁  {self._selected_folder}")
            self.folder_btn.set_css_classes(['onboarding-folder-btn', 'active'])
        else:
            self.folder_btn.set_label("📁  Seleccionar carpeta...")
            self.folder_btn.set_css_classes(['onboarding-folder-btn'])

    def _browse_folder(self, btn):
        dialog = Gtk.FileDialog()
        dialog.set_title("Seleccioná tu carpeta de álbumes")
        dialog.set_modal(True)
        # GTK4 FileDialog: select_folder
        dialog.select_folder(
            parent=self.get_root(),
            cancellable=None,
            callback=self._on_folder_selected
        )

    def _on_folder_selected(self, dialog, result):
        try:
            folder = dialog.select_folder_finish(result)
            if folder:
                self._selected_folder = folder.get_path()
                self._update_folder_label()
                self._on_field_changed()
        except Exception:
            pass  # usuario canceló

    def _on_field_changed(self, *args):
        """Habilita el botón solo si hay nombre y carpeta."""
        name_ok = bool(self.name_entry.get_text().strip())
        folder_ok = bool(self._selected_folder)
        self.start_btn.set_sensitive(name_ok and folder_ok)
        self.error_label.set_visible(False)

    def _on_start(self, btn):
        name = self.name_entry.get_text().strip()
        folder = self._selected_folder

        # Validación final
        if not name:
            self.error_label.set_label("Decime tu nombre primero.")
            self.error_label.set_visible(True)
            return

        if not folder or not os.path.isdir(folder):
            self.error_label.set_label("Seleccioná una carpeta que exista.")
            self.error_label.set_visible(True)
            return

        # Verificar que la carpeta contenga al menos algo de música
        has_music = False
        for root, dirs, files in os.walk(folder):
            for f in files:
                if f.lower().endswith(('.flac', '.mp3', '.ogg', '.aac', '.wav', '.m4a', '.opus')):
                    has_music = True
                    break
            if has_music:
                break

        if not has_music:
            self.error_label.set_label(
                "No encontré archivos de música (FLAC, MP3, etc.) en esa carpeta.\n"
                "Meloteca busca subcarpetas con formato Artista/Álbum."
            )
            self.error_label.set_visible(True)
            return

        # Guardar configuración
        cfg = get_config()
        cfg.set_onboarding(name, folder)

        # Avisar al parent
        if self.on_complete:
            self.on_complete(name, folder)


def show_onboarding_in_stack(content_stack, on_complete):
    """
    Agrega la vista de onboarding al content_stack y la muestra.
    Llama a on_complete(name, music_dir) cuando el usuario termina.
    """
    onboarding = OnboardingView(on_complete=on_complete)
    content_stack.add_named(onboarding, 'onboarding')
    content_stack.set_visible_child_name('onboarding')
    return onboarding
