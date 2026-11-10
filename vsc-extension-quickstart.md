# Welcome to your VS Code & Zed Theme Extension

## What's in the folder

* This folder contains all of the files necessary for both **Visual Studio Code** and **Zed** color theme extensions.
* `package.json` - VS Code manifest file that defines the location of the VS Code theme files and specifies the base theme (`vs-dark`).
* `vscode-themes/DevoraBB-color-theme.json`, `vscode-themes/DevoraBB-vibrant-color-theme.json`, `vscode-themes/DevoraBB-soft-color-theme.json` - VS Code color theme definition files.
* `extension.toml` - Zed extension manifest file (`id = "devorabb-theme"`).
* `themes/devorabb.json` - Zed color theme family definition file (`https://zed.dev/schema/themes/v0.2.0.json`).
* `.vscodeignore` - Ensures `vsce package` / `vsce publish` only packages VS Code files for the VS Marketplace.

## Get up and running straight away

### Visual Studio Code
* Press `F5` to open a new window with your extension loaded.
* Open `File > Preferences > Color Themes` and pick `DevoraBB`, `DevoraBB Vibrant`, or `DevoraBB Soft`.
* Open a file that has a language associated. The languages' configured grammar will tokenize the text and assign 'scopes' to the tokens. To examine these scopes, invoke the `Inspect Editor Tokens and Scopes` command from the Command Palette (`Ctrl+Shift+P` or `Cmd+Shift+P` on Mac).

### Zed Editor
* Open the Command Palette (`Cmd+Shift+P` or `Ctrl+Shift+P`) and run `zed: install dev extension`, then select this repository directory (or copy `themes/devorabb.json` into `~/.config/zed/themes/`).
* Open `theme selector: toggle` (`Cmd+K Cmd+T` or `Ctrl+K Ctrl+T`) and select `DevoraBB`, `DevoraBB Vibrant`, or `DevoraBB Soft`.

## Make changes

* In VS Code, changes to `vscode-themes/*.json` are automatically applied to the Extension Development Host window.
* In Zed, changes to `themes/devorabb.json` are hot-reloaded when installed as a dev extension or placed in `~/.config/zed/themes/`.
