[![VS Marketplace Downloads](https://img.shields.io/visual-studio-marketplace/d/berkbb.devorabb-vscode-theme)](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme)
[![VS Marketplace Version](https://img.shields.io/visual-studio-marketplace/v/berkbb.devorabb-vscode-theme?color=informational)](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme)
[![License](https://img.shields.io/github/license/berkbb/devorabb?color=important)](LICENSE.txt)

<div align="center">
<img src="https://raw.githubusercontent.com/berkbb/devorabb/main/devoraicon.png" width="140" alt="DevoraBB Icon" />

# Devora Theme by BB

A custom vivid dark & light theme for **Visual Studio Code** and **Zed** by BB.

![DevoraBB Dark Preview](https://raw.githubusercontent.com/berkbb/devorabb/main/main.png)

![DevoraBB Light Preview](https://raw.githubusercontent.com/berkbb/devorabb/main/main-light.png)

</div>

## Features

- **Dual-Editor Support (VS Code & Zed):** Works natively as both a Visual Studio Code extension and a Zed theme extension (`https://zed.dev/schema/themes/v0.2.0.json`) generated from a single source of truth (`palettes.json`).
- **WCAG AA Contrast Verified:** Automated contrast verification across UI controls, hover states, active line highlights, terminal ANSI colors, and syntax tokens.
- **Full Modern Editor Coverage:** Styled suggest/hover widgets, sticky scroll, inlay hints, bracket pair colorization, Git decorations, AI/chat panels, Markdown, JSON/YAML, CSS, and Zed version control indicators.
- **4 Variants:**
  - **DevoraBB:** Core vivid dark palette (`#0f1115`).
  - **DevoraBB Vibrant:** Deep high-contrast dark palette (`#0c0f14`) with electric cyan accents (`#24e7d3`).
  - **DevoraBB Soft:** Balanced, softer dark palette (`#15181e`) with muted teal accents (`#6ec7bc`) for extended coding sessions.
  - **DevoraBB Light:** Crisp slate light palette (`#f5f7fc`) with ocean-teal accents (`#0e7490` / `#0891b2`).

## Install

### Visual Studio Code

1. Install the theme from the [VS Marketplace](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme).
2. Open the Command Palette (`Ctrl/Cmd + Shift + P`) and search for `Preferences: Color Theme` or use the (`Ctrl/Cmd + K + T`) keyboard shortcut.
3. Select `DevoraBB`, `DevoraBB Vibrant`, `DevoraBB Soft`, or `DevoraBB Light`.

### Zed Editor

#### Option 1: Install as a Dev Extension
1. Open **Zed**.
2. Open the Command Palette (`Cmd+Shift+P` / `Ctrl+Shift+P`) and run `zed: install dev extension`.
3. Select this repository folder (`devorabb`).
4. Open the Theme Selector (`Cmd+K Cmd+T` / `Ctrl+K Ctrl+T`) and select `DevoraBB`, `DevoraBB Vibrant`, `DevoraBB Soft`, or `DevoraBB Light`.

#### Option 2: Manual Theme File Copy
Copy `themes/devorabb.json` directly into your local Zed themes directory:
```bash
mkdir -p ~/.config/zed/themes
cp themes/devorabb.json ~/.config/zed/themes/
```

## Development & Validation

All VS Code and Zed theme files are generated from `palettes.json` via `scripts/build.py`:

```bash
# Regenerate all VS Code & Zed theme files and run WCAG contrast checks
npm run build

# Verify generated files are in sync and pass all contrast/schema checks
npm test
```

## Repository Structure (VS Code & Zed Coexistence)

- `palettes.json` & `scripts/build.py`: Single source of truth palette definitions, theme generator, and WCAG AA contrast validator.
- `package.json` & `vscode-themes/*.json`: Visual Studio Code extension manifest and generated theme definitions.
- `.vscodeignore`: Excludes Zed-specific files (`extension.toml`, `themes/**`), build scripts, preview images, and `.vsix` bundles when packaging via `vsce`.
- `extension.toml` & `themes/devorabb.json`: Zed extension manifest and official Zed `v0.2.0` theme family definition.

## License

[MIT License](LICENSE.txt) © Berk Babadoğan
