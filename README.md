<div align="center">

# 🧠 Local Markdown Knowledge Base & Graph Visualizer

**An Offline-First Personal Knowledge Management (PKM) Studio & Interactive Force-Directed Graph Visualizer for Windows 10/11**

[![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-06B6D4?style=for-the-badge&logo=windows)](https://github.com/aniket296/markdown-knowledge-graph)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Offline-First PKM](https://img.shields.io/badge/PKM-Offline--First-1E1B4B?style=for-the-badge)](https://github.com/aniket296/markdown-knowledge-graph)
[![Graph: Force-Directed](https://img.shields.io/badge/Graph-Fruchterman--Reingold-818CF8?style=for-the-badge)](https://github.com/aniket296/markdown-knowledge-graph)
[![Packaging: PyInstaller + Inno Setup](https://img.shields.io/badge/Packaging-PyInstaller%20%2B%20Inno%20Setup-10B981?style=for-the-badge)](https://github.com/aniket296/markdown-knowledge-graph)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge)](https://opensource.org/licenses/MIT)

*Turn any local folder of plain-text `.md` notes into a live, searchable, bi-directionally linked knowledge constellation — zero cloud lock-in, zero telemetry, 100% yours forever.*

</div>

---

## 🌍 Why This Exists (Real-World Impact)

Students, software engineers, and researchers accumulate thousands of insights across books, lectures, design docs, and experiments — yet most note apps either trap your thinking inside rigid folders or lock your data behind proprietary cloud subscriptions.

**Local Markdown Knowledge Base & Graph Visualizer** gives you a permanent, future-proof knowledge studio built directly on top of standard UTF-8 Markdown (`.md`) files on your own hard drive:

- **Own Your Thinking Forever:** Plain-text Markdown with YAML frontmatter means your vault remains readable decades from now in any editor or Git repository.
- **See Hidden Connections:** A live **Fruchterman-Reingold force-directed graph** reveals knowledge clusters, central hub notes, isolated orphans, and missing concepts at a glance.
- **Zero Friction, 100% Offline:** Works seamlessly on air-gapped machines, flights, and private research vaults with instant local indexing and debounced auto-save.

---

## ✨ Key Features

- **🕸️ Interactive Force-Directed Graph Visualizer (`Global`, `Local 1-Hop`, `Local 2-Hop`)**
  - Pure-Python **Fruchterman-Reingold** physics solver with center gravity so orphan notes remain neatly framed.
  - Smooth **Mouse-Wheel Zoom** (centered on cursor), **Click-and-Drag Background Pan**, **Live Node Dragging** (edges follow in real time), **Hover Tooltips** (`In` / `Out` degree & folder), and **Reset Zoom / Re-Layout Physics** controls.
  - Distinct visual styling for the **Active Note** (glowing cyan ring), **Search/Tag Highlights** (bright amber), **Ghost Nodes** (dashed outline), and **Folder-Coded Notes**.
- **✍️ Markdown Studio Editor with `[[WikiLink]]` Autocomplete & `Ctrl+Click` Navigation**
  - Lightweight syntax tinting for YAML frontmatter, `#`–`###` headings, cyan underlined `[[WikiLinks]]`, indigo `#tags`, and inline/fenced code blocks.
  - Typing `[[` triggers a floating **WikiLink Autocomplete Popup** (`↑`/`↓`, `Enter`/`Tab` to insert).
  - **`Ctrl+Click`** any `[[WikiLink]]` to jump straight to that note — or create it on the spot if it's a ghost link.
  - Debounced auto-save (`300ms`) with live graph and backlink re-indexing.
- **🔗 Bi-Directional Backlinks & 1-Click Unlinked Mentions**
  - **Incoming Backlinks:** Instantly inspect every note linking to the active note with line numbers and clickable context snippets.
  - **Unlinked Mentions:** Automatically discovers plain-text occurrences of a note's title or aliases across the vault, with a **`🔗 Link`** button that wraps the mention in `[[WikiLinks]]` on disk and updates the graph immediately.
- **👻 Ghost Nodes & Vault Health Diagnostics**
  - Unresolved `[[WikiLinks]]` appear as dashed **Ghost Nodes** on the graph and in the **Health** sidebar tab — click any ghost node to generate its `.md` file with YAML frontmatter and open it immediately.
  - **Orphan Note Detector** surfaces isolated notes (`0` links) so you can weave them into your graph.
- **⚡ `Ctrl+K` Fuzzy Quick Switcher, `#Tag` Browser & One-Click Daily Notes**
  - Instant fuzzy title & alias search (`Ctrl+K`) with keyboard navigation and on-the-fly note creation.
  - Dedicated **`#Tags` Tab** with note counts that filters the vault and highlights matching nodes on the graph.
  - **📅 Daily Note** button creates or opens `Daily/YYYY-MM-DD.md` with a structured Focus / Tasks / Notes template.
  - **Built-in Demo Knowledge Vault** auto-seeds on first launch so you can explore backlinks, unlinked mentions, ghost nodes, and graph modes immediately.

---

## 🏗️ Visual Architecture & Directory Tree

```text
markdown-knowledge-graph/
├── .gitignore                        # Ignores .venv, build/, dist/, dist_installer/, *.exe
├── .env.example                      # Configurable log level, daily subdir, physics iterations, debounce
├── pyproject.toml                    # Project metadata, runtime & dev dependencies, pytest config
├── requirements.txt                  # Core runtime dependencies (PyYAML, Pillow, python-dotenv)
├── run_local.bat                     # One-click Windows local source launcher (auto-bootstraps .venv)
├── build_windows.spec                # PyInstaller standalone single-file .exe spec
├── assets/
│   └── app_icon.ico                  # Multi-resolution (16/32/48/256px) constellation badge icon
├── installer/
│   └── setup.iss                     # Inno Setup 6 Windows installer script (lzma2/ultra64)
├── scripts/
│   ├── generate_icon.py              # Programmatic Pillow icon generator
│   ├── build_exe.bat                 # Runs pytest -> icon gen -> PyInstaller standalone .exe
│   └── build_installer.bat           # Runs build_exe.bat -> Inno Setup compiler (with graceful fallback)
├── src/
│   ├── main.py                       # Windows High-DPI entry point
│   ├── models/
│   │   ├── note_model.py             # WikiLink, BacklinkMatch, UnlinkedMention, NoteDocument
│   │   └── graph_model.py            # GraphNode, GraphEdge, VaultStats, VaultGraph
│   ├── core/
│   │   ├── vault_indexer.py          # Recursive .md scanner, YAML frontmatter, WikiLink & #tag parser
│   │   ├── graph_engine.py           # Graph builder, backlinks, unlinked mentions, 1-2 hop subgraphs
│   │   ├── force_layout.py           # Deterministic Fruchterman-Reingold force-directed solver
│   │   └── search_engine.py          # Fuzzy title/alias switcher & full-text + #tag search
│   ├── gui/
│   │   ├── app.py                    # 3-pane PanedWindow PKM Studio & live graph sync controller
│   │   ├── styles.py                 # Midnight-Indigo & Cyan TTK theme & typography tokens
│   │   └── components/
│   │       ├── toolbar.py            # Vault actions, Quick Switcher, Graph mode & physics controls
│   │       ├── vault_sidebar.py      # 3-tab sidebar: Notes tree, #Tags browser, Vault Health
│   │       ├── note_editor.py        # Syntax-tinted Markdown editor, [[ autocomplete, Ctrl+Click
│   │       ├── graph_canvas.py       # Interactive pan/zoom/drag tk.Canvas graph visualizer
│   │       ├── backlinks_pane.py     # Incoming Backlinks & 1-click Unlinked Mentions drawer
│   │       └── quick_switcher.py     # Keyboard-first Ctrl+K fuzzy Quick Switcher modal
│   └── utils/
│       ├── config.py                 # .env loader, settings.json persistence, PyInstaller asset paths
│       ├── file_ops.py               # UTF-8 read/write, note creator, Daily Notes, Demo Vault seeder
│       └── logger.py                 # Rotating file logger (~/.markdown_knowledge_graph/app.log)
└── tests/
    ├── conftest.py                   # Multi-folder temp vault fixtures
    ├── test_vault_indexer.py         # Frontmatter, code-block exclusion, WikiLink & tag tests
    ├── test_graph_and_backlinks.py   # Ghost nodes, orphans, backlinks, unlinked mentions, BFS subgraphs
    └── test_force_layout_and_search.py # Layout determinism/bounds, fuzzy ranking & #tag search tests
```

---

## 🚀 Quickstart Guide (4 Options)

### Option 1: Windows Installer (`MarkdownKnowledgeGraph_Setup.exe`)
1. Download **`MarkdownKnowledgeGraph_Setup.exe`** from the [GitHub Releases](https://github.com/aniket296/markdown-knowledge-graph/releases) page.
2. Run the setup wizard (supports Start Menu entry, optional Desktop shortcut, and standard Windows Control Panel uninstallation).
3. Launch **Markdown Knowledge Graph** — the built-in 7-note **Demo Knowledge Vault** opens automatically on first launch, or click **Open Vault...** to open any local folder of `.md` files.

### Option 2: One-Click Local Source Launcher (`run_local.bat`)
1. Clone this repository:
   ```cmd
   git clone https://github.com/aniket296/markdown-knowledge-graph.git
   cd markdown-knowledge-graph
   ```
2. Double-click **`run_local.bat`** (or run it from Command Prompt). It automatically creates `.venv`, installs `requirements.txt`, ensures `assets\app_icon.ico` exists, and launches the studio.

### Option 3: Developer Terminal Setup
```powershell
git clone https://github.com/aniket296/markdown-knowledge-graph.git
cd markdown-knowledge-graph

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Launch the desktop application
python -m src.main
```

### Option 4: Rebuilding the Standalone `.exe` & Windows Installer
- **Standalone Portable `.exe`:**
  ```cmd
  scripts\build_exe.bat
  ```
  Runs the full `pytest` suite, regenerates `assets\app_icon.ico`, and compiles `dist\MarkdownKnowledgeGraph.exe`.
- **Full Windows Setup Installer:**
  ```cmd
  scripts\build_installer.bat
  ```
  Builds `dist\MarkdownKnowledgeGraph.exe` and compiles `dist_installer\MarkdownKnowledgeGraph_Setup.exe` via [Inno Setup 6](https://jrsoftware.org/isdl.php) (exits gracefully with instructions if `ISCC.exe` is not installed).

---

## ⌨️ Keyboard Shortcuts & WikiLink Syntax Cheat Sheet

### Keyboard Shortcuts

| Shortcut / Action | Description |
| :--- | :--- |
| `Ctrl+K` | Open **Fuzzy Quick Switcher** (`↑`/`↓` navigate, `Enter` open or create, `Esc` dismiss) |
| `Ctrl+S` | Force-save active note & immediately re-index vault + graph |
| `Ctrl+N` | Create a new Markdown note |
| `Ctrl+Click` on `[[Link]]` | Jump to linked note (or create it if it's a ghost node) |
| Type `[[` in editor | Open floating **`[[WikiLink]]` Autocomplete** (`Enter`/`Tab` to insert) |
| Mouse Wheel on Graph | Smooth zoom centered around cursor |
| Drag Graph Background | Pan the graph canvas |
| Drag Graph Node | Reposition node live with connected edges following in real time |
| Click Graph Node | Open note in editor (or create file if Ghost Node) |

### Supported Markdown & WikiLink Syntax

| Syntax | Behavior |
| :--- | :--- |
| `[[Systems Architecture]]` | Direct bi-directional link to `Systems Architecture.md` |
| `[[Personal Knowledge Management\|PKM]]` | Aliased link displaying `PKM` while targeting `Personal Knowledge Management` |
| `[[Graph Theory#Force-Directed Layouts]]` | Section/heading link targeting `Graph Theory` |
| `[[Future Research]]` | Unresolved target rendered as a dashed **Ghost Node** (click to create) |
| `#evergreen`, `#pkm/core` | Inline tags (fenced code blocks and headings are automatically ignored) |
| YAML `title`, `tags`, `aliases` | Frontmatter metadata parsed automatically for search, backlinks, and mentions |

---

## 🛠️ Tech Stack & Testing

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.11+ (`pathlib`, `dataclasses`, `difflib`, `ctypes` High-DPI) |
| **Desktop GUI** | Native `Tkinter` / `ttk` (`clam` Midnight-Indigo & Cyan theme, `tk.Canvas` graph) |
| **Parsing & Config** | `PyYAML`, `python-dotenv`, regex WikiLink/tag parser |
| **Icon Asset** | `Pillow` (`PIL.ImageDraw` programmatic multi-res `.ico`) |
| **Packaging** | `PyInstaller` (single-file `.exe`) & `Inno Setup 6` (`lzma2/ultra64` installer) |
| **Testing** | `pytest` automated unit test suite |

### Running the Test Suite

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 📄 License

Distributed under the **MIT License**. Build your knowledge graph, keep your plain-text files forever.
