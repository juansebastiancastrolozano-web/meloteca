"""
🎛️ MELOTECA TUI — Interfaz Terminal Minimalista y Hermosa
Usa `rich` para una UI limpia con colores, barras y navegación.
"""
import os, sys, time, json, threading
from datetime import datetime
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.progress import BarColumn, Progress, TextColumn, SpinnerColumn
from rich.text import Text
from rich.live import Live
from rich import box
from rich.align import Align

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.library import Library
from core.integrity import IntegrityCheck
from core.downloader import Downloader, DownloadTask

console = Console()
lib = Library()
integrity = IntegrityCheck(lib)
downloader = Downloader()

current_tab = 'biblioteca'

def make_layout() -> Layout:
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=3),
    )
    layout["body"].split_row(
        Layout(name="sidebar", size=20),
        Layout(name="content"),
    )
    return layout

def header_panel() -> Panel:
    title = Text("🎛️  M E L O T E C A", style="bold white on #1a1a2e")
    subtitle = Text(f"  {lib.stats()['albums']} álbumes · {lib.stats()['tracks']} tracks · {lib.stats()['size']}", style="dim")
    return Panel(Align.center(title + Text("\n") + subtitle), box=box.SIMPLE, border_style="#a855f7")

def footer_panel() -> Panel:
    tabs = [
        ("[B]iblioteca", "biblioteca"),
        ("[D]escargas", "descargas"),
        ("[I]ntegridad", "integridad"),
        ("[E]scuchas", "escuchas"),
        ("[S]alir", "salir"),
    ]
    parts = []
    for label, tab in tabs:
        if tab == current_tab:
            parts.append(f"[bold white on #a855f7] {label} [/]")
        else:
            parts.append(f"[dim]{label}[/]")
    return Panel(Text("  ".join(parts), justify="center"), box=box.SIMPLE, border_style="#a855f7")

def sidebar_panel() -> Panel:
    stats = lib.stats()
    issues = integrity.scan()
    total_issues = sum(len(v) for v in issues.values())
    
    text = Text()
    text.append("📚 BIBLIOTECA\n", style="bold #a855f7")
    text.append(f"  {stats['albums']} álbumes\n")
    text.append(f"  {stats['tracks']} tracks\n")
    text.append(f"  {stats['artists']} artistas\n")
    text.append(f"  {stats['size']}\n\n")
    
    text.append("🔍 INTEGRIDAD\n", style="bold #a855f7")
    if total_issues == 0:
        text.append("  ✅ Impecable\n", style="green")
    else:
        text.append(f"  ⚠️ {total_issues} problemas\n", style="yellow")
    
    text.append("\n📥 DESCARGAS\n", style="bold #a855f7")
    if downloader.current:
        text.append(f"  🔄 {downloader.current.artist[:15]}...\n")
    text.append(f"  {len(downloader.queue)} en cola\n")
    text.append(f"  {sum(1 for t in downloader.history if t.status=='done')} completadas\n")
    
    return Panel(text, title="Estado", border_style="#a855f7", box=box.SIMPLE)

def biblioteca_view() -> Panel:
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold #a855f7")
    table.add_column("Artista", style="bold")
    table.add_column("Álbum", style="cyan")
    table.add_column("Año")
    table.add_column("Tracks")
    table.add_column("Tamaño")
    
    for alb in lib.search("")[:20]:
        table.add_row(
            alb['artist'][:25], alb['album'][:35],
            str(alb.get('year', '?')), str(alb['track_count']),
            alb['size_fmt']
        )
    
    return Panel(table, title="📚 Biblioteca", border_style="#a855f7")

def descargas_view() -> Panel:
    text = Text()
    
    if downloader.current:
        t = downloader.current
        text.append("🔄 DESCARGANDO AHORA\n", style="bold yellow")
        text.append(f"  {t.artist} — {t.album}\n")
        bar_len = 30
        filled = int(bar_len * t.progress / 100)
        bar = '█' * filled + '░' * (bar_len - filled)
        text.append(f"  [{bar}] {t.progress:.1f}%")
        if t.speed:
            text.append(f" @ {t.speed}")
        text.append("\n\n")
    
    if downloader.queue:
        text.append("⏳ EN COLA\n", style="bold cyan")
        for t in downloader.queue[:8]:
            text.append(f"  · {t.artist} — {t.album}\n")
        text.append("\n")
    
    if downloader.history:
        text.append("✅ COMPLETADAS\n", style="bold green")
        for t in downloader.history[-5:]:
            icon = '✅' if t.status == 'done' else '❌'
            text.append(f"  {icon} {t.artist} — {t.album}\n")
    
    if not downloader.current and not downloader.queue and not downloader.history:
        text.append("  [dim]No hay descargas activas.[/]\n")
        text.append("  [dim]Usá: python3 -m core.downloader 'Artista' 'Álbum'[/]\n")
    
    return Panel(text, title="📥 Descargas", border_style="#a855f7")

def integridad_view() -> Panel:
    issues = integrity.scan()
    text = Text()
    
    for category, title, style in [
        ('broken', '🗑 ROTOS (.tmp huérfanos)', 'red'),
        ('empty', '📭 VACÍOS', 'yellow'),
        ('suspicious', '⚠️ SOSPECHOSOS (1 track)', 'orange3'),
        ('incomplete', '📉 INCOMPLETOS', 'purple'),
    ]:
        items = issues[category]
        if not items: continue
        text.append(f"\n{title}: {len(items)}\n", style=f"bold {style}")
        for item in items[:8]:
            text.append(f"  · {item['artist']} — {item['album']}\n", style="dim")
            text.append(f"    {item['reason']} | {item['size']}\n", style="dim")
    
    total = sum(len(v) for v in issues.values())
    if total == 0:
        text.append("\n✅ ¡Biblioteca impecable!\n", style="green bold")
    
    return Panel(text, title="🔍 Integridad", border_style="#a855f7")

def escuchas_view() -> Panel:
    text = Text()
    unplayed = lib.not_played_since(30)
    
    text.append("📅 SIN ESCUCHAR HACE 30+ DÍAS\n", style="bold #a855f7")
    text.append(f"   {len(unplayed)} álbumes\n\n")
    
    for alb in unplayed[:15]:
        last = alb.get('last_played')
        if last:
            days = int((datetime.now().timestamp() - last) / 86400)
            text.append(f"  {alb['artist'][:20]} — {alb['album'][:30]}\n")
            text.append(f"    {days}d sin escuchar\n", style="dim")
        else:
            text.append(f"  {alb['artist'][:20]} — {alb['album'][:30]}\n")
            text.append(f"    nunca escuchado\n", style="red")
    
    return Panel(text, title="🕰️ Tracking de Escuchas", border_style="#a855f7")


def update_dashboard(layout: Layout):
    layout["header"].update(header_panel())
    layout["sidebar"].update(sidebar_panel())
    layout["footer"].update(footer_panel())
    
    views = {
        'biblioteca': biblioteca_view,
        'descargas': descargas_view,
        'integridad': integridad_view,
        'escuchas': escuchas_view,
    }
    view_fn = views.get(current_tab, biblioteca_view)
    layout["content"].update(view_fn())


def main():
    global current_tab
    layout = make_layout()
    
    # Cargar tanda si existe
    tanda_file = "/tmp/tanda-chimba.json"
    if os.path.exists(tanda_file) and not downloader.queue:
        with open(tanda_file) as f:
            albums = json.load(f)
        # Filtrar lives
        albums = [a for a in albums if not ('Joy Division' in a['artist'] and 'Closer' in a['album'])]
        downloader.add_batch(albums)
    
    downloader._on_update = lambda: None  # La UI se actualiza sola con Live
    
    with Live(layout, refresh_per_second=4, screen=True) as live:
        while True:
            update_dashboard(layout)
            
            # Check input (non-blocking)
            if console.is_terminal:
                import select
                if select.select([sys.stdin], [], [], 0.5)[0]:
                    key = sys.stdin.read(1).lower()
                    if key == 'b': current_tab = 'biblioteca'
                    elif key == 'd': current_tab = 'descargas'
                    elif key == 'i': current_tab = 'integridad'
                    elif key == 'e': current_tab = 'escuchas'
                    elif key == 's':
                        downloader.stop()
                        break
                    elif key == 'g':
                        # Iniciar descargas
                        if downloader.queue and not downloader._running:
                            downloader.start()

if __name__ == '__main__':
    main()
