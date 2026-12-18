# Change Log

## [Version 0.0.11 - 18.12.2026]

- **More Language Logos:** AppleScript, Assembly, CUDA, Pascal, and Typst file icons now use Material Icon Theme logos (MIT, see `NOTICE`), bringing the logo set to 63 file icons.

## [Version 0.0.10 - 18.12.2026]

- **Language Logos:** 58 file icons (Swift, C#, Objective-C, C, C++, Python, Kotlin, Dart, TypeScript, JavaScript, Go, Rust, Java, Ruby, PHP, Clojure, D, Elixir, Q#, COBOL, Groovy, LaTeX, Protobuf, and more) now use logos from Devicon, Developer Icons, Material Icon Theme, and the Microsoft QDK (all MIT, see `NOTICE`) recoloured from the palette instead of letter monograms.

## [Version 0.0.9 - 18.12.2026]

- **Separate Zed Icon Extension:** The Zed icon theme moved to `icon-theme/` and is published as its own extension (`devorabb-icons`), because Zed does not accept themes and icon themes in one extension. The SVG files moved with it to `icon-theme/icons/`; the VS Code icon themes are unchanged for users.

## [Version 0.0.8 - 18.12.2026]

- **File Icon Theme (`DevoraBB Icons`):** 325 file and folder icons for VS Code and Zed, built from Material Symbols (Apache-2.0, see `NOTICE`) plus language monograms and mapped to 1,000+ file extensions, file names, and folder names (including `.agents`, Spec Kit, Graphify, Xcode, Gradle, and localization folders). Dark and light sets are coloured from `palettes.json` and switch with the editor appearance.
- **Product Icon Theme (`DevoraBB Product Icons`):** Material Symbols based outline icon font for VS Code covering 843 workbench icon ids with 360 glyphs.
- **Shared Icon Generator:** `scripts/icons.py` assembles every icon once from the vendored Material Symbols and its own primitives, and emits the SVG files, the Zed `v0.3.0` icon theme, the VS Code icon themes, and the WOFF font; `npm test` now also checks icon contrast, duplicate associations, and that generated icons are in sync.
- **Selection-Safe Icons:** Each file icon has a thin outline in the side bar colour so it remains visible on accent-coloured selected rows and tabs.

## [Version 0.0.7 - 17.12.2026]

- **New Preview Screenshots:** README now shows up-to-date previews of the dark (`main.png`) and light (`main-light.png`) variants.

## [Version 0.0.6 - 17.12.2026]

- **New Light Variant (`DevoraBB Light`):** Added crisp slate light theme (`#f5f7fc` surface, `#0e7490` / `#0891b2` ocean-teal accent) for both VS Code and Zed.
- **Single-Source-of-Truth Generator & WCAG Validator:** Added `palettes.json` and `scripts/build.py` (`npm run build` / `npm test`) to generate all 4 VS Code themes and the Zed `v0.2.0` family while enforcing WCAG AA contrast and variant parity.
- **Modern VS Code & Zed UI Coverage:** Added full styling for suggest/hover widgets, quick input, command center, menus, breadcrumbs, sticky scroll, inlay hints, bracket pair colorization, Git decorations, merge conflicts, chat/inline chat panels, and Zed `version_control.*` + `search.active_match_background`.
- **Expanded Syntax Highlighting:** Added 30 TextMate scopes (Markdown, JSON/YAML, CSS/SCSS, operators, punctuation, properties, decorators, diffs) and separated `property` vs `variable` colors.
- **Contrast & Parity Fixes:**
  - Raised comment, line number, input placeholder, status bar, peek view title, and button contrast to WCAG AA across all variants.
  - Replaced flat gray `#676767` primary buttons with each variant's signature teal accent.
  - Fixed inverted scrollbar hover opacity (hover now brightens instead of dimming).
  - Eliminated Standard neon token/gutter/peekView/ANSI leftovers in `DevoraBB Soft` and `DevoraBB Vibrant` (both VS Code and Zed).
- **Packaging & Docs Hygiene:** Cleaned `package.json` indentation, fixed README license badge link, removed committed `.vsix` binary, ignored `*.vsix`, and excluded preview/build files in `.vscodeignore`.

## [Version 0.0.5 - 10.11.2026]

- **Zed Editor Support:** Added `extension.toml` and `themes/devorabb.json` adhering to the official Zed theme schema (`https://zed.dev/schema/themes/v0.2.0.json`) for all three variants (`DevoraBB`, `DevoraBB Vibrant`, `DevoraBB Soft`).
- **Dual-Editor Repository Structure:** Moved VS Code theme JSON files to `vscode-themes/` and updated `.vscodeignore` so both VS Marketplace (`vsce`) and Zed extensions work seamlessly from the same repository.

## [Version 0.0.4 - 13.02.2026]

- Modernized the core DevoraBB palette while preserving its original vivid identity.
- Aligned DevoraBB Soft and DevoraBB Vibrant with the same signature color language.
- Improved UI consistency and readability across all three variants.

## [Version 0.0.3 - 13.02.2026]

- Theme refresh with improved contrast and modernized dark palette.
- Added two new variants: `DevoraBB Vibrant` and `DevoraBB Soft`.
- Improved semantic token color coverage for more consistent syntax highlighting.

## [Version 0.0.1 - 11.03.2021]

- Initial release
