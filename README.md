[![VS Marketplace Downloads](https://img.shields.io/visual-studio-marketplace/d/berkbb.devorabb-vscode-theme)](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme)
[![VS Marketplace Version](https://img.shields.io/visual-studio-marketplace/v/berkbb.devorabb-vscode-theme?color=informational)](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme)
[![License](https://img.shields.io/github/license/berkbb/devorabb?color=important)](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme)

<div align="center">
<img src="https://raw.githubusercontent.com/berkbb/devorabb/main/devoraicon.png" width="140" alt="DevoraBB Icon" />

# Devora Theme by BB

A custom vivid dark theme for **Visual Studio Code** and **Zed** by BB.

![Preview](https://raw.githubusercontent.com/berkbb/devorabb/main/main.jpg)

</div>

## Features

- **Dual-Editor Support (VS Code & Zed):** Works natively as both a Visual Studio Code extension and a Zed theme extension (`https://zed.dev/schema/themes/v0.2.0.json`) from a single repository.
- **Semantic & Tree-sitter Highlighting:** Full coverage for VS Code TextMate/Semantic tokens and Zed Tree-sitter syntax captures.
- **3 Variants:**
  - **DevoraBB:** Core vivid dark palette (`#0f1115`).
  - **DevoraBB Vibrant:** Deep high-contrast dark palette (`#0c0f14`) with punchier highlights.
  - **DevoraBB Soft:** Balanced, softer dark palette (`#15181e`) for extended coding sessions.

## Install

### Visual Studio Code

1. Install the theme from the [VS Marketplace](https://marketplace.visualstudio.com/items?itemName=berkbb.devorabb-vscode-theme).
2. Open the Command Palette (`Ctrl/Cmd + Shift + P`) and search for `Preferences: Color Theme` or use the (`Ctrl/Cmd + K + T`) keyboard shortcut.
3. Select `DevoraBB`, `DevoraBB Vibrant`, or `DevoraBB Soft`.

### Zed Editor

#### Option 1: Install as a Dev Extension
1. Open **Zed**.
2. Open the Command Palette (`Cmd+Shift+P` / `Ctrl+Shift+P`) and run `zed: install dev extension`.
3. Select this repository folder (`devorabb`).
4. Open the Theme Selector (`Cmd+K Cmd+T` / `Ctrl+K Ctrl+T`) and select `DevoraBB`, `DevoraBB Vibrant`, or `DevoraBB Soft`.

#### Option 2: Manual Theme File Copy
Copy `themes/devorabb.json` directly into your local Zed themes directory:
```bash
mkdir -p ~/.config/zed/themes
cp themes/devorabb.json ~/.config/zed/themes/
```

## Repository Structure (VS Code & Zed Coexistence)

- `package.json` & `vscode-themes/*.json`: Visual Studio Code extension manifest and theme definitions.
- `.vscodeignore`: Excludes Zed-specific files (`extension.toml`, `themes/**`) when packaging/publishing to the VS Marketplace via `vsce`.
- `extension.toml` & `themes/devorabb.json`: Zed extension manifest and official Zed `v0.2.0` theme family definition.

## License

[MIT License](LICENSE.txt) © Berk Babadoğan
