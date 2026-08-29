# Private AI Copilot

A local-first, real-time AI desktop assistant for Windows 10/11.

## Features

- **Floating Overlay** — Compact search bar that stays on top of your desktop
- **Full Chat Interface** — Expanded view with markdown rendering and code blocks
- **Screen Understanding** — OCR-based text extraction from any visible application
- **Audio Transcription** — System audio and microphone transcription via Whisper
- **Question Detection** — Automatic detection of questions on screen or in speech
- **Local AI** — All processing runs locally via Ollama
- **Privacy-First** — No data leaves your device by default
- **Capture Exclusion** — Overlay excluded from screen captures (Windows 10 2004+)

## Requirements

- Windows 10/11 (64-bit)
- Python 3.11+
- [Ollama](https://ollama.com/) installed and running
- GPU recommended (CUDA for faster AI processing)

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd private_ai_copilot
```

### 2. Create a virtual environment

```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Ollama models

```bash
# Install the main LLM
ollama pull llama3.2

# Install the vision model
ollama pull llava

# Install the embedding model
ollama pull nomic-embed-text
```

### 5. Configure

Copy `.env.example` to `.env` and modify as needed, or configure via the UI Settings.

## Usage

### Start the application

```bash
python main.py
```

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+Space` | Toggle overlay |
| `Ctrl+Shift+Space` | Expand to full chat |
| `Ctrl+Enter` | Send question |
| `Escape` | Hide overlay |
| `Ctrl+Shift+A` | Toggle auto-answer mode |
| `Ctrl+Shift+S` | Capture screen & ask |
| `Ctrl+Shift+M` | Toggle microphone |
| `Ctrl+Shift+L` | Toggle system audio |

### First Run

On first launch, you'll see a welcome screen asking for permissions:

- Screen understanding
- System audio capture
- Microphone access
- Local AI (Ollama)

All processing is local by default.

## Model Recommendations

| Hardware | Recommended LLM | Recommended Vision |
|----------|----------------|-------------------|
| 8GB RAM | llama3.2:3b | llava:7b |
| 16GB RAM | llama3.2:8b | llava:13b |
| 32GB+ RAM | llama3.2:70b | llava:34b |
| 8GB VRAM | llama3.2:8b-q4 | llava:7b-q4 |
| 16GB+ VRAM | llama3.2:70b-q4 | llava:13b-q4 |

## Architecture

```
private_ai_copilot/
├── main.py              # Entry point
├── event_bus.py         # Central event system
├── config/              # Settings management
├── ui/                  # PySide6 user interface
├── screen/              # Screen capture & analysis
├── vision/              # OCR & question detection
├── audio/               # Audio capture & transcription
├── context/             # Rolling context management
├── ai/                  # Ollama integration
├── detection/           # Question & relevance detection
├── windows/             # Windows-specific APIs
├── database/            # SQLite persistence
├── security/            # Privacy & permissions
└── tests/               # Unit & integration tests
```

## Privacy

- **All processing is local** — no cloud APIs required
- **No data upload** — screenshots and audio stay on your device
- **No permanent storage** by default — opt-in for transcripts/screenshots
- **Capture exclusion** — overlay hidden from screen capture tools
- **Transparent status** — always visible indicator shows what's being monitored

## Configuration

All settings can be changed from the UI Settings window or by editing the YAML config:

- Settings file: `%APPDATA%/PrivateAICopilot/settings.yaml`
- Database: `data/copilot.db`
- Logs: `logs/copilot.log`

## Testing

```bash
cd private_ai_copilot
python -m pytest tests/ -v
```

## Building for Distribution

Create a standalone Windows executable and optional installer:

```batch
REM Install build tools
pip install -r build/requirements-build.txt

REM Generate the application icon (auto-runs if missing)
python build/generate_icon.py

REM Build the executable (one-folder mode)
build\build.bat

REM Output: dist\PrivateAICopilot\PrivateAICopilot.exe
```

### Build Options

| Command | Description |
|---------|-------------|
| `build\build.bat` | Default: one-folder mode (faster startup) |
| `build\build.bat --onefile` | Single executable (slower startup) |
| `build\build.bat --clean` | Clean build artifacts first |
| `build\build.bat --icon` | Regenerate the icon before building |

### Creating the Installer

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php)
2. Build the app: `build\build.bat`
3. Compile the installer script:
   ```batch
   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\installer.iss
   ```
4. Output: `dist\installer\PrivateAICopilot_Setup_1.0.0.exe`

See `build/README.md` for detailed build documentation.

## License

Private AI Copilot — Local-first AI assistant.
