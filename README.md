# 🎵 Meloteca

> *"La cultura no debería tener dueño."*

**Meloteca is a GTK4 music player built for album lovers.** No playlists. No algorithms designed to keep you hooked. No subscriptions. No DRM. Just your music library, your way. Open source forever.

Built by a law student who just wanted to listen to his albums in peace.

---

## ✨ Why Meloteca?

Spotify and Apple Music treat albums like afterthoughts. Meloteca treats them like the main event.

| Meloteca | Streaming services |
|---|---|
| Your FLAC files, your disk | Their servers, their rules |
| Full album art, tracklists, metadata | Compressed thumbnails |
| Hybrid 5-layer recommendation engine | Black-box algorithm |
| Qobuz integration for 24-bit FLAC downloads | Compressed streams |
| No telemetry. No accounts. No DRM. | You are the product |
| Open source (GPLv3) | Closed source |

---

## 🧠 Features

### 📚 Library
- **300+ GB FLAC** — 470+ albums, 5,800+ tracks indexed
- Browse by genre, artist, decade
- Real cover art extracted from FLAC metadata
- XDG-compliant (your data, your directories)

### 🎧 Playback
- **bit-perfect FLAC** via libmpv
- 24-bit/96kHz native playback (no resampling)
- Queue management with drag & drop
- Immersive fullscreen mode
- Keyboard shortcuts for everything

### 🔮 Hybrid Recommendation Engine (5 layers)
1. **Acoustic analysis** — BPM, key, timbre, spectral features via Essentia
2. **Social similarity** — Last.fm artist connections
3. **Behavioral** — Your play history, ratings, skips
4. **Contextual** — Time of day, day of week
5. **Diversity MMR** — Maximal Marginal Relevance anti-echo-chamber

### ♥ Personal Library
- Favorites (heart toggle on every album)
- 5-star ratings
- Custom lists ("Metal para estudiar", "Vallenato clásico")
- Play history with relative timestamps

### 📥 Qobuz Integration
- Download any album from Qobuz in 24-bit FLAC
- Auto-metadata tagging (artist, album, year, genre, cover art)
- Download queue with real-time progress
- Anti-duplicate detection

### 🎨 Design
- GTK4 native, responsive UI
- Dark theme with violet accents (#a855f7)
- Onboarding flow for first-time users
- Collapsible sidebar + queue panel

---

## 🚀 Quick Start

### Requirements
- **Linux** with GTK4
- **Python 3.11+**
- **libmpv** (for playback)
- **Essentia** (optional, for acoustic recommendations)

### Install

```bash
# Clone
git clone https://github.com/sebastiancastro/meloteca.git
cd meloteca

# Virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run!
python3 meloteca.py
```

### Environment Variables

```bash
# Qobuz downloads (optional)
export QOBUZ_TOKEN="your_qobuz_token"
export QOBUZ_APP_ID="your_app_id"

# Last.fm recommendations (optional)
export MELOTECA_LASTFM_KEY="your_api_key"
```

See `.env.example` for details.

---

## 🎮 Keyboard Shortcuts

| Key | Action |
|---|---|
| `Space` | Play / Pause |
| `←` `→` | Seek ±5s |
| `Ctrl+↑` `Ctrl+↓` | Previous / Next track |
| `Ctrl+F` | Focus search |
| `Escape` | Clear search / Exit fullscreen |
| `F` | Toggle fullscreen |
| `Ctrl+B` | Toggle sidebar |
| `Ctrl+Q` | Toggle queue panel |

---

## 🏗️ Architecture

```
meloteca/
├── core/
│   ├── library.py          # FLAC indexer, search, stats
│   ├── player.py           # libmpv backend, IPC socket
│   ├── cover_art.py        # FLAC metadata, MusicBrainz fallback
│   ├── recommender.py      # 5-layer hybrid recommendation
│   ├── acoustic_indexer.py # Essentia audio feature extraction
│   ├── api_fetcher.py      # Last.fm integration
│   ├── userdata.py         # Favorites, ratings, lists
│   ├── config.py           # XDG-compliant configuration
│   ├── downloader.py       # Qobuz album downloads
│   └── integrity.py        # Library health checks
├── ui/
│   ├── gtk_app.py          # Main GTK4 window, sidebar, player bar
│   ├── home_view.py        # Home page with stats, favorites, discovery
│   ├── download_view.py    # Qobuz search + download queue
│   └── onboarding_view.py  # First-run setup wizard
├── scripts/
│   ├── dl_worker.py        # Qobuz API direct download worker
│   ├── play.sh             # CLI queue control
│   └── erudito_bridge.py   # External IPC bridge
└── meloteca.py             # Entry point
```

---

## 🤔 FAQ

**Why "Meloteca"?**
"Meloteca" = melo- (music) + -teca (collection). A music library, in Spanish. Also a play on "melómano" (music lover).

**Why not just use Spotify?**
Because my 300 GB of FLAC files sound better than your 320 kbps streams. And because culture shouldn't be rented.

**Why GTK4 and not a web app?**
Native apps are faster, lighter, and don't require a browser. Also, I like GTK4.

**Who built this?**
A Colombian law student who got tired of not having a decent music player for FLAC collections. Built in ~8 hours with the help of an AI assistant and an unhealthy amount of obsession.

---

## 📜 License

Meloteca is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License v3.0**.

See [LICENSE](LICENSE) for the full text.

---

## 🌟 Acknowledgements

- **libmpv** — the best audio playback engine
- **python-mpv** — Python bindings for libmpv
- **GTK4** — native Linux UI toolkit
- **Essentia** — audio analysis library
- **Last.fm** — social music data
- **Qobuz** — lossless music store
- **El Erudito** — the AI assistant that made this possible

---

*Built with obsession in Bogotá, Colombia. No corporations were harmed in the making of this software.*
