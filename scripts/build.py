#!/usr/bin/env python3
"""Single-source-of-truth theme and icon generator and WCAG validator for VS Code & Zed."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

import icons

ROOT = pathlib.Path(__file__).resolve().parent.parent
PALETTES_PATH = ROOT / "palettes.json"


def hex_to_rgba(color: str) -> tuple[float, float, float, float]:
    h = color.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    if len(h) == 8:
        return (
            int(h[0:2], 16),
            int(h[2:4], 16),
            int(h[4:6], 16),
            int(h[6:8], 16) / 255.0,
        )
    raise ValueError(f"Invalid hex color: {color}")


def alpha_value(color: str) -> int:
    h = color.lstrip("#")
    return int(h[6:8], 16) if len(h) == 8 else 255


def blend(fg_hex: str, bg_hex: str) -> str:
    r1, g1, b1, a = hex_to_rgba(fg_hex)
    r2, g2, b2, _ = hex_to_rgba(bg_hex)
    r = round(r1 * a + r2 * (1.0 - a))
    g = round(g1 * a + g2 * (1.0 - a))
    b = round(b1 * a + b2 * (1.0 - a))
    return f"#{r:02x}{g:02x}{b:02x}"


def relative_luminance(hex_color: str) -> float:
    r, g, b, _ = hex_to_rgba(hex_color)
    channels = []
    for c in (r, g, b):
        s = c / 255.0
        channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str, base_bg: str | None = None) -> float:
    eff_bg = blend(bg_hex, base_bg) if (len(bg_hex.lstrip("#")) == 8 and base_bg) else bg_hex
    eff_fg = blend(fg_hex, eff_bg) if len(fg_hex.lstrip("#")) == 8 else fg_hex
    l1 = relative_luminance(eff_fg)
    l2 = relative_luminance(eff_bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def zed_hex(color: str) -> str:
    h = color.lstrip("#")
    if len(h) == 6:
        return f"#{h}ff"
    if len(h) == 8:
        return f"#{h}"
    raise ValueError(f"Invalid hex color: {color}")


def with_alpha(color: str, alpha_hex: str) -> str:
    h = color.lstrip("#")[:6]
    return f"#{h}{alpha_hex}"


def scale_hex(color: str, factor: float) -> str:
    r, g, b, _ = hex_to_rgba(color)
    nr = max(0, min(255, round(r * factor)))
    ng = max(0, min(255, round(g * factor)))
    nb = max(0, min(255, round(b * factor)))
    return f"#{nr:02x}{ng:02x}{nb:02x}"


def build_vscode_theme(v: dict[str, Any]) -> dict[str, Any]:
    ui = v["ui"]
    ed = v["editor"]
    st = v["status"]
    br = v["brackets"]
    tm = v["terminal"]
    sy = v["syntax"]
    is_light = v["type"] == "light"
    const_settings: dict[str, Any] = {"foreground": sy["constant"]}
    if sy.get("constantItalic"):
        const_settings["fontStyle"] = "italic"

    colors = {
        "focusBorder": ui["focusBorder"],
        "foreground": ui["foreground"],
        "disabledForeground": ui["disabledForeground"],
        "descriptionForeground": ui["descriptionForeground"],
        "errorForeground": ui["errorForeground"],
        "icon.foreground": ui["iconForeground"],
        "selection.background": ed["selectionBg"],
        "widget.shadow": "#00000026" if is_light else "#00000066",
        "widget.border": ui["borderStrong"],
        "sash.hoverBorder": ui["accent"],
        "activityBar.background": ui["activityBarBg"],
        "activityBar.foreground": ui["activityBarFg"],
        "activityBar.inactiveForeground": ui["activityBarInactiveFg"],
        "activityBar.activeBorder": ui["activityBarActiveBorder"],
        "activityBar.border": ui["border"],
        "activityBarBadge.background": ui["badgeBg"],
        "activityBarBadge.foreground": ui["badgeFg"],
        "sideBar.background": ui["sideBarBg"],
        "sideBar.foreground": ui["sideBarFg"],
        "sideBar.border": ui["border"],
        "sideBarTitle.foreground": ui["sideBarHeaderFg"],
        "sideBarSectionHeader.background": ui["sideBarHeaderBg"],
        "sideBarSectionHeader.foreground": ui["sideBarHeaderFg"],
        "sideBarSectionHeader.border": ui["border"],
        "titleBar.activeBackground": ui["titleBarBg"],
        "titleBar.activeForeground": ui["titleBarFg"],
        "titleBar.inactiveBackground": ui["titleBarInactiveBg"],
        "titleBar.inactiveForeground": ui["titleBarInactiveFg"],
        "titleBar.border": ui["border"],
        "commandCenter.foreground": ui["titleBarFg"],
        "commandCenter.activeForeground": ui["titleBarFg"],
        "commandCenter.background": ui["surfaceBg"],
        "commandCenter.activeBackground": ui["elevatedBg"],
        "commandCenter.border": ui["borderStrong"],
        "menu.background": ui["elevatedBg"],
        "menu.foreground": ui["foreground"],
        "menu.selectionBackground": ui["listActiveBg"],
        "menu.selectionForeground": ui["listActiveFg"],
        "menu.separatorBackground": ui["borderStrong"],
        "menu.border": ui["borderStrong"],
        "statusBar.background": ui["statusBarBg"],
        "statusBar.foreground": ui["statusBarFg"],
        "statusBar.border": ui["border"],
        "statusBar.debuggingBackground": ui["statusBarDebugBg"],
        "statusBar.debuggingForeground": ui["statusBarDebugFg"],
        "statusBar.noFolderBackground": ui["statusBarNoFolderBg"],
        "statusBar.noFolderForeground": ui["statusBarNoFolderFg"],
        "statusBarItem.remoteBackground": ui["accent"],
        "statusBarItem.remoteForeground": ui["accentFg"],
        "badge.background": ui["badgeBg"],
        "badge.foreground": ui["badgeFg"],
        "editorGroup.border": ui["border"],
        "editorGroupHeader.tabsBackground": ui["tabInactiveBg"],
        "editorGroupHeader.tabsBorder": ui["border"],
        "tab.border": ui["border"],
        "tab.activeBackground": ui["tabActiveBg"],
        "tab.activeForeground": ui["tabActiveFg"],
        "tab.activeBorderTop": ui["tabActiveBorderTop"],
        "tab.unfocusedActiveBorderTop": with_alpha(ui["tabActiveBorderTop"], "80"),
        "tab.inactiveBackground": ui["tabInactiveBg"],
        "tab.inactiveForeground": ui["tabInactiveFg"],
        "tab.hoverBackground": ui["tabHoverBg"],
        "tab.hoverForeground": ui["tabHoverFg"],
        "breadcrumb.foreground": ui["descriptionForeground"],
        "breadcrumb.background": ed["background"],
        "breadcrumb.focusForeground": ui["foreground"],
        "breadcrumb.activeSelectionForeground": ui["accent"],
        "breadcrumbPicker.background": ui["elevatedBg"],
        "editor.background": ed["background"],
        "editor.foreground": ed["foreground"],
        "editorLineNumber.foreground": ed["lineNumber"],
        "editorLineNumber.activeForeground": ed["activeLineNumber"],
        "editorCursor.foreground": ed["cursor"],
        "editor.selectionBackground": ed["selectionBg"],
        "editor.inactiveSelectionBackground": ed["inactiveSelectionBg"],
        "editor.selectionHighlightBackground": ed["selectionHighlightBg"],
        "editor.wordHighlightBackground": ed["wordHighlightBg"],
        "editor.wordHighlightStrongBackground": ed["wordHighlightStrongBg"],
        "editor.findMatchBackground": ed["findMatchBg"],
        "editor.findMatchHighlightBackground": ed["findMatchHighlightBg"],
        "editor.lineHighlightBackground": ed["lineHighlightBg"],
        "editorBracketMatch.background": ed["bracketMatchBg"],
        "editorBracketMatch.border": ed["bracketMatchBorder"],
        "editorBracketHighlight.foreground1": br[0],
        "editorBracketHighlight.foreground2": br[1],
        "editorBracketHighlight.foreground3": br[2],
        "editorBracketHighlight.foreground4": br[3],
        "editorBracketHighlight.foreground5": br[4],
        "editorBracketHighlight.foreground6": br[5],
        "editorBracketHighlight.unexpectedBracket.foreground": st["error"],
        "editorWhitespace.foreground": ed["whitespace"],
        "editorIndentGuide.background": ed["indentGuide"],
        "editorIndentGuide.activeBackground": ed["activeIndentGuide"],
        "editorIndentGuide.background1": ed["indentGuide"],
        "editorIndentGuide.activeBackground1": ed["activeIndentGuide"],
        "editorRuler.foreground": ed["ruler"],
        "editorCodeLens.foreground": sy["comment"],
        "editorLink.activeForeground": sy["link"],
        "editorStickyScroll.background": ui["surfaceBg"],
        "editorStickyScrollHover.background": ui["hoverBg"],
        "editorInlayHint.background": ed["inlayHintBg"],
        "editorInlayHint.foreground": ed["inlayHintFg"],
        "editorInlayHint.typeForeground": sy["type"],
        "editorInlayHint.parameterForeground": sy["parameter"],
        "editorError.foreground": st["error"],
        "editorWarning.foreground": st["warning"],
        "editorInfo.foreground": st["info"],
        "editorHint.foreground": st["hint"],
        "editorGutter.background": ed["gutterBg"],
        "editorGutter.addedBackground": st["added"],
        "editorGutter.modifiedBackground": st["modified"],
        "editorGutter.deletedBackground": st["deleted"],
        "diffEditor.insertedTextBackground": st["diffInsertedBg"],
        "diffEditor.removedTextBackground": st["diffRemovedBg"],
        "diffEditor.insertedLineBackground": st["diffInsertedLineBg"],
        "diffEditor.removedLineBackground": st["diffRemovedLineBg"],
        "merge.currentHeaderBackground": with_alpha(st["added"], "4d"),
        "merge.currentContentBackground": with_alpha(st["added"], "1f"),
        "merge.incomingHeaderBackground": with_alpha(st["info"], "4d"),
        "merge.incomingContentBackground": with_alpha(st["info"], "1f"),
        "gitDecoration.addedResourceForeground": st["added"],
        "gitDecoration.modifiedResourceForeground": st["modified"],
        "gitDecoration.deletedResourceForeground": st["deleted"],
        "gitDecoration.untrackedResourceForeground": st["added"],
        "gitDecoration.ignoredResourceForeground": st["ignored"],
        "gitDecoration.conflictingResourceForeground": st["conflict"],
        "gitDecoration.submoduleResourceForeground": st["info"],
        "editorWidget.background": ui["elevatedBg"],
        "editorWidget.foreground": ui["foreground"],
        "editorWidget.border": ui["borderStrong"],
        "editorSuggestWidget.background": ui["elevatedBg"],
        "editorSuggestWidget.border": ui["borderStrong"],
        "editorSuggestWidget.foreground": ui["foreground"],
        "editorSuggestWidget.highlightForeground": ui["listHighlightFg"],
        "editorSuggestWidget.selectedBackground": ui["listActiveBg"],
        "editorSuggestWidget.selectedForeground": ui["listActiveFg"],
        "editorHoverWidget.background": ui["elevatedBg"],
        "editorHoverWidget.border": ui["borderStrong"],
        "editorHoverWidget.foreground": ui["foreground"],
        "quickInput.background": ui["elevatedBg"],
        "quickInput.foreground": ui["foreground"],
        "quickInputList.focusBackground": ui["listActiveBg"],
        "quickInputList.focusForeground": ui["listActiveFg"],
        "list.activeSelectionBackground": ui["listActiveBg"],
        "list.activeSelectionForeground": ui["listActiveFg"],
        "list.focusBackground": ui["listActiveBg"],
        "list.focusForeground": ui["listActiveFg"],
        "list.inactiveSelectionBackground": ui["listInactiveBg"],
        "list.hoverBackground": ui["listHoverBg"],
        "list.highlightForeground": ui["listHighlightFg"],
        "list.errorForeground": st["error"],
        "list.warningForeground": st["warning"],
        "input.background": ui["inputBg"],
        "input.foreground": ui["inputFg"],
        "input.border": ui["inputBorder"],
        "input.placeholderForeground": ui["inputPlaceholder"],
        "inputOption.activeBackground": ui["inputOptionActiveBg"],
        "inputOption.activeBorder": ui["inputOptionActiveBorder"],
        "inputOption.activeForeground": ui["inputOptionActiveFg"],
        "button.background": ui["accent"],
        "button.foreground": ui["accentFg"],
        "button.hoverBackground": ui["accentHover"],
        "button.secondaryBackground": ui["secondaryAccent"],
        "button.secondaryForeground": ui["secondaryFg"],
        "button.secondaryHoverBackground": ui["secondaryHover"],
        "dropdown.background": ui["inputBg"],
        "dropdown.foreground": ui["inputFg"],
        "dropdown.border": ui["inputBorder"],
        "checkbox.background": ui["inputBg"],
        "checkbox.foreground": ui["accent"],
        "checkbox.border": ui["inputBorder"],
        "panel.background": ui["panelBg"],
        "panel.border": ui["panelBorder"],
        "panelTitle.activeForeground": ui["tabActiveFg"],
        "panelTitle.inactiveForeground": ui["descriptionForeground"],
        "panelTitle.activeBorder": ui["accent"],
        "terminal.background": tm["background"],
        "terminal.foreground": tm["foreground"],
        "terminalCursor.foreground": tm["cursor"],
        "terminal.ansiBlack": tm["black"],
        "terminal.ansiRed": tm["red"],
        "terminal.ansiGreen": tm["green"],
        "terminal.ansiYellow": tm["yellow"],
        "terminal.ansiBlue": tm["blue"],
        "terminal.ansiMagenta": tm["magenta"],
        "terminal.ansiCyan": tm["cyan"],
        "terminal.ansiWhite": tm["white"],
        "terminal.ansiBrightBlack": tm["brightBlack"],
        "terminal.ansiBrightRed": tm["brightRed"],
        "terminal.ansiBrightGreen": tm["brightGreen"],
        "terminal.ansiBrightYellow": tm["brightYellow"],
        "terminal.ansiBrightBlue": tm["brightBlue"],
        "terminal.ansiBrightMagenta": tm["brightMagenta"],
        "terminal.ansiBrightCyan": tm["brightCyan"],
        "terminal.ansiBrightWhite": tm["brightWhite"],
        "chat.requestBackground": ui["surfaceBg"],
        "chat.requestBorder": ui["borderStrong"],
        "chat.slashCommandBackground": with_alpha(ui["accent"], "26"),
        "chat.slashCommandForeground": ui["accent"],
        "inlineChat.background": ui["elevatedBg"],
        "inlineChat.border": ui["borderStrong"],
        "minimap.background": ed["minimapBg"],
        "minimap.findMatchHighlight": ui["accent"],
        "minimap.selectionHighlight": st["info"],
        "minimap.errorHighlight": st["error"],
        "minimap.warningHighlight": st["warning"],
        "peekView.border": ui["accent"],
        "peekViewEditor.background": ui["peekEditorBg"],
        "peekViewEditor.matchHighlightBackground": ed["findMatchBg"],
        "peekViewResult.background": ui["peekResultBg"],
        "peekViewResult.selectionBackground": ui["peekResultSelBg"],
        "peekViewResult.selectionForeground": ui["peekResultSelFg"],
        "peekViewTitle.background": ui["peekTitleBg"],
        "peekViewTitleLabel.foreground": ui["peekTitleFg"],
        "peekViewTitleDescription.foreground": ui["peekTitleDescFg"],
        "notificationCenterHeader.background": ui["notifHeaderBg"],
        "notificationCenterHeader.foreground": ui["notifHeaderFg"],
        "notifications.background": ui["notifBg"],
        "notifications.foreground": ui["notifFg"],
        "notifications.border": ui["borderStrong"],
        "scrollbarSlider.background": ui["scrollbarBg"],
        "scrollbarSlider.hoverBackground": ui["scrollbarHover"],
        "scrollbarSlider.activeBackground": ui["scrollbarActive"],
    }

    token_colors = [
        {
            "name": "Comment",
            "scope": [
                "comment",
                "comment.block.documentation",
                "punctuation.definition.comment",
            ],
            "settings": {"foreground": sy["comment"], "fontStyle": "italic"},
        },
        {
            "name": "Keyword and Storage",
            "scope": ["keyword", "storage", "storage.type", "keyword.control"],
            "settings": {"foreground": sy["keyword"]},
        },
        {
            "name": "Operator",
            "scope": ["keyword.operator"],
            "settings": {"foreground": sy["operator"]},
        },
        {
            "name": "Punctuation",
            "scope": [
                "punctuation",
                "punctuation.separator",
                "punctuation.terminator",
                "punctuation.section",
            ],
            "settings": {"foreground": sy["punctuation"]},
        },
        {
            "name": "String",
            "scope": [
                "string",
                "punctuation.definition.string.begin",
                "punctuation.definition.string.end",
            ],
            "settings": {"foreground": sy["string"]},
        },
        {
            "name": "Regular Expression",
            "scope": ["string.regexp"],
            "settings": {"foreground": sy["regexp"]},
        },
        {
            "name": "Number and Constant",
            "scope": [
                "constant.numeric",
                "constant.language",
                "constant.character",
                "constant.escape",
                "support.constant",
            ],
            "settings": const_settings,
        },
        {
            "name": "Function",
            "scope": [
                "entity.name.function",
                "support.function",
                "meta.function-call.generic",
            ],
            "settings": {"foreground": sy["function"]},
        },
        {
            "name": "Types and Classes",
            "scope": [
                "entity.name.type",
                "entity.name.class",
                "entity.other.inherited-class",
                "support.type",
                "support.class",
            ],
            "settings": {"foreground": sy["type"]},
        },
        {
            "name": "Decorators and Annotations",
            "scope": [
                "meta.decorator",
                "storage.type.annotation",
                "punctuation.definition.annotation",
            ],
            "settings": {"foreground": sy["decorator"]},
        },
        {
            "name": "Variable",
            "scope": ["variable", "entity.name.variable"],
            "settings": {"foreground": sy["variable"]},
        },
        {
            "name": "Language Variable",
            "scope": ["variable.language"],
            "settings": {"foreground": sy["variableLanguage"], "fontStyle": "italic"},
        },
        {
            "name": "Property",
            "scope": [
                "variable.other.property",
                "variable.other.object.property",
                "support.variable.property",
            ],
            "settings": {"foreground": sy["property"]},
        },
        {
            "name": "Parameter",
            "scope": ["variable.parameter"],
            "settings": {"foreground": sy["parameter"]},
        },
        {
            "name": "HTML and JSX Tag",
            "scope": ["entity.name.tag", "punctuation.definition.tag"],
            "settings": {"foreground": sy["tag"]},
        },
        {
            "name": "Attribute",
            "scope": ["entity.other.attribute-name"],
            "settings": {"foreground": sy["attribute"], "fontStyle": "italic"},
        },
        {
            "name": "JSON and YAML Key",
            "scope": ["support.type.property-name.json", "entity.name.tag.yaml"],
            "settings": {"foreground": sy["jsonKey"]},
        },
        {
            "name": "CSS Selectors",
            "scope": [
                "entity.other.attribute-name.class.css",
                "entity.other.attribute-name.id.css",
            ],
            "settings": {"foreground": sy["function"]},
        },
        {
            "name": "CSS Properties",
            "scope": ["support.type.property-name.css"],
            "settings": {"foreground": sy["property"]},
        },
        {
            "name": "CSS Property Values",
            "scope": ["support.constant.property-value.css"],
            "settings": {"foreground": sy["constant"]},
        },
        {
            "name": "Markdown Heading",
            "scope": ["markup.heading", "punctuation.definition.heading.markdown"],
            "settings": {"foreground": sy["heading"], "fontStyle": "bold"},
        },
        {
            "name": "Markdown Bold",
            "scope": ["markup.bold"],
            "settings": {"foreground": sy["bold"], "fontStyle": "bold"},
        },
        {
            "name": "Markdown Italic",
            "scope": ["markup.italic"],
            "settings": {"foreground": sy["italic"], "fontStyle": "italic"},
        },
        {
            "name": "Markdown Code",
            "scope": ["markup.inline.raw", "markup.fenced_code.block"],
            "settings": {"foreground": sy["string"]},
        },
        {
            "name": "Markdown Link",
            "scope": ["markup.underline.link", "string.other.link.title.markdown"],
            "settings": {"foreground": sy["link"]},
        },
        {
            "name": "Markdown Quote and List",
            "scope": ["markup.quote", "punctuation.definition.list.begin.markdown"],
            "settings": {"foreground": sy["tag"]},
        },
        {
            "name": "Diff Inserted",
            "scope": ["markup.inserted"],
            "settings": {"foreground": st["added"]},
        },
        {
            "name": "Diff Deleted",
            "scope": ["markup.deleted"],
            "settings": {"foreground": st["deleted"]},
        },
        {
            "name": "Diff Changed",
            "scope": ["markup.changed"],
            "settings": {"foreground": st["modified"]},
        },
        {
            "name": "Invalid",
            "scope": ["invalid", "invalid.illegal"],
            "settings": {"foreground": sy["invalid"]},
        },
    ]

    semantic_token_colors = {
        "namespace": sy["type"],
        "class": sy["type"],
        "struct": sy["type"],
        "interface": sy["type"],
        "enum": sy["type"],
        "typeParameter": sy["type"],
        "type": sy["type"],
        "parameter": sy["parameter"],
        "variable": sy["variable"],
        "variable.readonly": sy["constant"],
        "property": sy["property"],
        "enumMember": sy["constant"],
        "function": sy["function"],
        "method": sy["function"],
        "macro": sy["decorator"],
        "decorator": sy["decorator"],
        "keyword": sy["keyword"],
        "string": sy["string"],
        "number": sy["constant"],
        "regexp": sy["regexp"],
        "operator": sy["operator"],
        "comment": {"foreground": sy["comment"], "fontStyle": "italic"},
    }

    return {
        "name": v["name"],
        "$schema": "vscode://schemas/color-theme",
        "type": v["type"],
        "semanticHighlighting": True,
        "colors": colors,
        "tokenColors": token_colors,
        "semanticTokenColors": semantic_token_colors,
    }


def syn_entry(
    color: str, font_style: str | None = None, font_weight: int | None = None
) -> dict[str, Any]:
    return {"color": zed_hex(color), "font_style": font_style, "font_weight": font_weight}


def build_zed_variant(v: dict[str, Any]) -> dict[str, Any]:
    ui = v["ui"]
    ed = v["editor"]
    st = v["status"]
    tm = v["terminal"]
    sy = v["syntax"]
    is_light = v["type"] == "light"
    dim_factor = 1.25 if is_light else 0.75
    const_style = "italic" if sy.get("constantItalic") else None

    players = [
        {
            "cursor": zed_hex(ed["cursor"]),
            "background": zed_hex(ed["cursor"]),
            "selection": zed_hex(ed["selectionBg"]),
        },
        {
            "cursor": zed_hex(ui["tertiaryAccent"]),
            "background": zed_hex(ui["tertiaryAccent"]),
            "selection": with_alpha(ui["tertiaryAccent"], "3d"),
        },
        {
            "cursor": zed_hex(sy["type"]),
            "background": zed_hex(sy["type"]),
            "selection": with_alpha(sy["type"], "3d"),
        },
        {
            "cursor": zed_hex(sy["function"]),
            "background": zed_hex(sy["function"]),
            "selection": with_alpha(sy["function"], "3d"),
        },
        {
            "cursor": zed_hex(sy["keyword"]),
            "background": zed_hex(sy["keyword"]),
            "selection": with_alpha(sy["keyword"], "3d"),
        },
        {
            "cursor": zed_hex(sy["parameter"]),
            "background": zed_hex(sy["parameter"]),
            "selection": with_alpha(sy["parameter"], "3d"),
        },
        {
            "cursor": zed_hex(sy["constant"]),
            "background": zed_hex(sy["constant"]),
            "selection": with_alpha(sy["constant"], "3d"),
        },
        {
            "cursor": zed_hex(sy["string"]),
            "background": zed_hex(sy["string"]),
            "selection": with_alpha(sy["string"], "3d"),
        },
    ]

    return {
        "name": v["name"],
        "appearance": v["type"],
        "style": {
            "background.appearance": "opaque",
            "accents": [
                zed_hex(ui["accent"]),
                zed_hex(ui["secondaryAccent"]),
                zed_hex(ui["tertiaryAccent"]),
                zed_hex(sy["type"]),
                zed_hex(sy["keyword"]),
                zed_hex(sy["function"]),
                zed_hex(sy["string"]),
            ],
            "border": zed_hex(ui["borderStrong"]),
            "border.variant": zed_hex(ui["border"]),
            "border.focused": zed_hex(ui["focusBorder"]),
            "border.selected": zed_hex(ui["accent"]),
            "border.transparent": "#00000000",
            "border.disabled": zed_hex(ui["border"]),
            "elevated_surface.background": zed_hex(ui["elevatedBg"]),
            "surface.background": zed_hex(ui["chromeBg"]),
            "background": zed_hex(ui["chromeBg"]),
            "element.background": zed_hex(ui["elevatedBg"]),
            "element.hover": zed_hex(ui["hoverBg"]),
            "element.active": zed_hex(ui["activeBg"]),
            "element.selected": zed_hex(ui["activeBg"]),
            "element.disabled": zed_hex(ui["surfaceBg"]),
            "drop_target.background": with_alpha(ui["accent"], "3d"),
            "ghost_element.background": "#00000000",
            "ghost_element.hover": with_alpha(ui["hoverBg"], "99"),
            "ghost_element.active": with_alpha(ui["activeBg"], "99"),
            "ghost_element.selected": with_alpha(ui["activeBg"], "99"),
            "ghost_element.disabled": with_alpha(ui["surfaceBg"], "80"),
            "text": zed_hex(ui["foreground"]),
            "text.muted": zed_hex(ui["descriptionForeground"]),
            "text.placeholder": zed_hex(ui["inputPlaceholder"]),
            "text.disabled": zed_hex(ui["disabledForeground"]),
            "text.accent": zed_hex(ui["accent"]),
            "icon": zed_hex(ui["foreground"]),
            "icon.muted": zed_hex(ui["iconForeground"]),
            "icon.disabled": zed_hex(ui["disabledForeground"]),
            "icon.placeholder": zed_hex(ui["descriptionForeground"]),
            "icon.accent": zed_hex(ui["accent"]),
            "status_bar.background": zed_hex(ui["chromeBg"]),
            "title_bar.background": zed_hex(ui["titleBarBg"]),
            "title_bar.inactive_background": zed_hex(ui["titleBarInactiveBg"]),
            "toolbar.background": zed_hex(ed["background"]),
            "tab_bar.background": zed_hex(ui["tabInactiveBg"]),
            "tab.inactive_background": zed_hex(ui["tabInactiveBg"]),
            "tab.active_background": zed_hex(ui["tabActiveBg"]),
            "search.match_background": zed_hex(ed["findMatchHighlightBg"]),
            "search.active_match_background": zed_hex(ed["findMatchBg"]),
            "panel.background": zed_hex(ui["panelBg"]),
            "panel.focused_border": zed_hex(ui["accent"]),
            "panel.indent_guide": zed_hex(ed["indentGuide"]),
            "panel.indent_guide_active": zed_hex(ed["activeIndentGuide"]),
            "panel.indent_guide_hover": zed_hex(ui["accent"]),
            "pane.focused_border": zed_hex(ui["focusBorder"]),
            "pane_group.border": zed_hex(ui["border"]),
            "scrollbar.thumb.background": zed_hex(ui["scrollbarBg"]),
            "scrollbar.thumb.hover_background": zed_hex(ui["scrollbarHover"]),
            "scrollbar.thumb.border": "#00000000",
            "scrollbar.track.background": "#00000000",
            "scrollbar.track.border": zed_hex(ui["border"]),
            "editor.foreground": zed_hex(ed["foreground"]),
            "editor.background": zed_hex(ed["background"]),
            "editor.gutter.background": zed_hex(ed["gutterBg"]),
            "editor.subheader.background": zed_hex(ui["surfaceBg"]),
            "editor.active_line.background": zed_hex(ed["lineHighlightBg"]),
            "editor.highlighted_line.background": zed_hex(ed["selectionHighlightBg"]),
            "editor.line_number": zed_hex(ed["lineNumber"]),
            "editor.active_line_number": zed_hex(ed["activeLineNumber"]),
            "editor.invisible": zed_hex(ed["whitespace"]),
            "editor.wrap_guide": zed_hex(ed["ruler"]),
            "editor.active_wrap_guide": zed_hex(ed["activeIndentGuide"]),
            "editor.indent_guide": zed_hex(ed["indentGuide"]),
            "editor.indent_guide_active": zed_hex(ed["activeIndentGuide"]),
            "editor.document_highlight.bracket_background": zed_hex(ed["bracketMatchBg"]),
            "editor.document_highlight.read_background": zed_hex(ed["wordHighlightBg"]),
            "editor.document_highlight.write_background": zed_hex(ed["wordHighlightStrongBg"]),
            "terminal.background": zed_hex(tm["background"]),
            "terminal.ansi.background": zed_hex(tm["background"]),
            "terminal.foreground": zed_hex(tm["foreground"]),
            "terminal.bright_foreground": zed_hex(tm["brightForeground"]),
            "terminal.dim_foreground": zed_hex(tm["dimForeground"]),
            "terminal.ansi.black": zed_hex(tm["black"]),
            "terminal.ansi.bright_black": zed_hex(tm["brightBlack"]),
            "terminal.ansi.dim_black": zed_hex(scale_hex(tm["black"], dim_factor)),
            "terminal.ansi.red": zed_hex(tm["red"]),
            "terminal.ansi.bright_red": zed_hex(tm["brightRed"]),
            "terminal.ansi.dim_red": zed_hex(scale_hex(tm["red"], dim_factor)),
            "terminal.ansi.green": zed_hex(tm["green"]),
            "terminal.ansi.bright_green": zed_hex(tm["brightGreen"]),
            "terminal.ansi.dim_green": zed_hex(scale_hex(tm["green"], dim_factor)),
            "terminal.ansi.yellow": zed_hex(tm["yellow"]),
            "terminal.ansi.bright_yellow": zed_hex(tm["brightYellow"]),
            "terminal.ansi.dim_yellow": zed_hex(scale_hex(tm["yellow"], dim_factor)),
            "terminal.ansi.blue": zed_hex(tm["blue"]),
            "terminal.ansi.bright_blue": zed_hex(tm["brightBlue"]),
            "terminal.ansi.dim_blue": zed_hex(scale_hex(tm["blue"], dim_factor)),
            "terminal.ansi.magenta": zed_hex(tm["magenta"]),
            "terminal.ansi.bright_magenta": zed_hex(tm["brightMagenta"]),
            "terminal.ansi.dim_magenta": zed_hex(scale_hex(tm["magenta"], dim_factor)),
            "terminal.ansi.cyan": zed_hex(tm["cyan"]),
            "terminal.ansi.bright_cyan": zed_hex(tm["brightCyan"]),
            "terminal.ansi.dim_cyan": zed_hex(scale_hex(tm["cyan"], dim_factor)),
            "terminal.ansi.white": zed_hex(tm["white"]),
            "terminal.ansi.bright_white": zed_hex(tm["brightWhite"]),
            "terminal.ansi.dim_white": zed_hex(scale_hex(tm["white"], dim_factor)),
            "link_text.hover": zed_hex(sy["link"]),
            "version_control.added": zed_hex(st["added"]),
            "version_control.modified": zed_hex(st["modified"]),
            "version_control.deleted": zed_hex(st["deleted"]),
            "version_control.renamed": zed_hex(st["renamed"]),
            "version_control.conflict": zed_hex(st["conflict"]),
            "version_control.ignored": zed_hex(st["ignored"]),
            "conflict": zed_hex(st["conflict"]),
            "conflict.background": with_alpha(st["conflict"], "1a"),
            "conflict.border": with_alpha(st["conflict"], "66"),
            "created": zed_hex(st["added"]),
            "created.background": with_alpha(st["added"], "1a"),
            "created.border": with_alpha(st["added"], "66"),
            "deleted": zed_hex(st["deleted"]),
            "deleted.background": with_alpha(st["deleted"], "1a"),
            "deleted.border": with_alpha(st["deleted"], "66"),
            "error": zed_hex(st["error"]),
            "error.background": with_alpha(st["error"], "1a"),
            "error.border": with_alpha(st["error"], "66"),
            "hidden": zed_hex(ui["disabledForeground"]),
            "hidden.background": with_alpha(ui["borderStrong"], "1a"),
            "hidden.border": with_alpha(ui["borderStrong"], "66"),
            "hint": zed_hex(st["hint"]),
            "hint.background": with_alpha(st["hint"], "1a"),
            "hint.border": with_alpha(st["hint"], "66"),
            "ignored": zed_hex(st["ignored"]),
            "ignored.background": with_alpha(ui["borderStrong"], "1a"),
            "ignored.border": with_alpha(ui["borderStrong"], "66"),
            "info": zed_hex(st["info"]),
            "info.background": with_alpha(st["info"], "1a"),
            "info.border": with_alpha(st["info"], "66"),
            "modified": zed_hex(st["modified"]),
            "modified.background": with_alpha(st["modified"], "1a"),
            "modified.border": with_alpha(st["modified"], "66"),
            "predictive": zed_hex(sy["comment"]),
            "predictive.background": with_alpha(ui["borderStrong"], "1a"),
            "predictive.border": with_alpha(ui["borderStrong"], "66"),
            "renamed": zed_hex(st["renamed"]),
            "renamed.background": with_alpha(st["renamed"], "1a"),
            "renamed.border": with_alpha(st["renamed"], "66"),
            "success": zed_hex(st["added"]),
            "success.background": with_alpha(st["added"], "1a"),
            "success.border": with_alpha(st["added"], "66"),
            "unreachable": zed_hex(ui["disabledForeground"]),
            "unreachable.background": with_alpha(ui["borderStrong"], "1a"),
            "unreachable.border": with_alpha(ui["borderStrong"], "66"),
            "warning": zed_hex(st["warning"]),
            "warning.background": with_alpha(st["warning"], "1a"),
            "warning.border": with_alpha(st["warning"], "66"),
            "players": players,
            "syntax": {
                "attribute": syn_entry(sy["attribute"], "italic"),
                "boolean": syn_entry(sy["constant"], const_style),
                "comment": syn_entry(sy["comment"], "italic"),
                "comment.doc": syn_entry(sy["comment"], "italic"),
                "constant": syn_entry(sy["constant"], const_style),
                "constructor": syn_entry(sy["type"]),
                "embedded": syn_entry(sy["variable"]),
                "emphasis": syn_entry(sy["italic"], "italic"),
                "emphasis.strong": syn_entry(sy["bold"], None, 700),
                "enum": syn_entry(sy["type"]),
                "function": syn_entry(sy["function"]),
                "function.method": syn_entry(sy["function"]),
                "function.special.definition": syn_entry(sy["function"]),
                "hint": syn_entry(st["hint"]),
                "keyword": syn_entry(sy["keyword"]),
                "label": syn_entry(sy["decorator"]),
                "link_text": syn_entry(sy["link"], "italic"),
                "link_uri": syn_entry(sy["type"]),
                "namespace": syn_entry(sy["type"]),
                "number": syn_entry(sy["constant"], const_style),
                "operator": syn_entry(sy["operator"]),
                "predictive": syn_entry(sy["comment"], "italic"),
                "preproc": syn_entry(sy["decorator"]),
                "primary": syn_entry(sy["variable"]),
                "property": syn_entry(sy["property"]),
                "punctuation": syn_entry(sy["punctuation"]),
                "punctuation.bracket": syn_entry(sy["punctuation"]),
                "punctuation.delimiter": syn_entry(sy["punctuation"]),
                "punctuation.list_marker": syn_entry(sy["tag"]),
                "punctuation.markup": syn_entry(sy["tag"]),
                "punctuation.special": syn_entry(sy["constant"]),
                "selector": syn_entry(sy["function"]),
                "selector.pseudo": syn_entry(sy["keyword"]),
                "string": syn_entry(sy["string"]),
                "string.escape": syn_entry(sy["constant"], const_style),
                "string.regex": syn_entry(sy["regexp"]),
                "string.special": syn_entry(sy["regexp"]),
                "string.special.symbol": syn_entry(sy["constant"], const_style),
                "tag": syn_entry(sy["tag"]),
                "text.literal": syn_entry(sy["string"]),
                "title": syn_entry(sy["heading"], None, 700),
                "type": syn_entry(sy["type"]),
                "variable": syn_entry(sy["variable"]),
                "variable.parameter": syn_entry(sy["parameter"]),
                "variable.special": syn_entry(sy["variableLanguage"], "italic"),
                "variant": syn_entry(sy["constant"]),
                "diff.plus": syn_entry(st["added"]),
                "diff.minus": syn_entry(st["deleted"]),
            },
        },
    }


def validate_all(
    spec: dict[str, Any],
    vscode_themes: list[tuple[dict[str, Any], dict[str, Any]]],
    zed_doc: dict[str, Any],
) -> list[str]:
    errors: list[str] = []

    if len(zed_doc["themes"]) != 4:
        errors.append(f"Zed theme count expected 4, got {len(zed_doc['themes'])}")

    for (v, vs), zt in zip(vscode_themes, zed_doc["themes"]):
        name = v["name"]
        c = vs["colors"]
        ebg = c["editor.background"]
        tbg = c["terminal.background"]

        if zt["name"] != name or zt["appearance"] != v["type"]:
            errors.append(f"[{name}] Zed variant name/appearance mismatch")

        if c["editorGutter.background"] != ebg:
            errors.append(f"[{name}] editorGutter.background != editor.background")

        if zt["style"]["editor.gutter.background"] != zt["style"]["editor.background"]:
            errors.append(f"[{name}] Zed gutter != editor.background")

        ui_pairs = [
            ("editor.fg / editor.bg", c["editor.foreground"], ebg, None),
            ("foreground / sideBar.bg", c["foreground"], c["sideBar.background"], None),
            ("button.fg / button.bg", c["button.foreground"], c["button.background"], None),
            (
                "button.fg / button.hoverBg",
                c["button.foreground"],
                c["button.hoverBackground"],
                None,
            ),
            (
                "button.secFg / button.secBg",
                c["button.secondaryForeground"],
                c["button.secondaryBackground"],
                None,
            ),
            (
                "button.secFg / button.secHoverBg",
                c["button.secondaryForeground"],
                c["button.secondaryHoverBackground"],
                None,
            ),
            (
                "statusBar.fg / statusBar.bg",
                c["statusBar.foreground"],
                c["statusBar.background"],
                None,
            ),
            ("tab.activeFg / tab.activeBg", c["tab.activeForeground"], c["tab.activeBackground"], None),
            (
                "list.activeFg / list.activeBg",
                c["list.activeSelectionForeground"],
                c["list.activeSelectionBackground"],
                None,
            ),
            ("input.fg / input.bg", c["input.foreground"], c["input.background"], None),
            (
                "input.placeholder / input.bg",
                c["input.placeholderForeground"],
                c["input.background"],
                None,
            ),
            (
                "peekViewTitleLabel / peekViewTitle.bg",
                c["peekViewTitleLabel.foreground"],
                c["peekViewTitle.background"],
                None,
            ),
        ]
        for label, fg, bg, base in ui_pairs:
            ratio = contrast_ratio(fg, bg, base)
            if ratio < 4.5:
                errors.append(f"[{name}] UI {label} ({fg} on {bg}) = {ratio:.2f}:1 (< 4.5)")

        ln_ratio = contrast_ratio(c["editorLineNumber.foreground"], ebg)
        if ln_ratio < 3.0:
            errors.append(f"[{name}] lineNumber ({c['editorLineNumber.foreground']} on {ebg}) = {ln_ratio:.2f}:1 (< 3.0)")

        # Scrollbar hover opacity must exceed resting opacity
        if alpha_value(c["scrollbarSlider.hoverBackground"]) <= alpha_value(c["scrollbarSlider.background"]):
            errors.append(f"[{name}] scrollbarSlider.hoverBackground alpha <= resting alpha")

        # Terminal ANSI colors (VS Code & Zed)
        ansi_names = ["Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White"]
        same_bright_count = 0
        for an in ansi_names:
            norm = c[f"terminal.ansi{an}"]
            bright = c[f"terminal.ansiBright{an}"]
            if norm.lower() == bright.lower():
                same_bright_count += 1
            for tag, col in ((f"ansi{an}", norm), (f"ansiBright{an}", bright)):
                ratio = contrast_ratio(col, tbg)
                if ratio < 4.5:
                    errors.append(f"[{name}] VS Code terminal.{tag} ({col} on {tbg}) = {ratio:.2f}:1 (< 4.5)")
            z_norm = zt["style"][f"terminal.ansi.{an.lower()}"]
            z_bright = zt["style"][f"terminal.ansi.bright_{an.lower()}"]
            for tag, col in ((f"ansi.{an.lower()}", z_norm), (f"ansi.bright_{an.lower()}", z_bright)):
                ratio = contrast_ratio(col, zt["style"]["terminal.background"])
                if ratio < 4.5:
                    errors.append(f"[{name}] Zed terminal.{tag} ({col}) = {ratio:.2f}:1 (< 4.5)")
        if same_bright_count == len(ansi_names):
            errors.append(f"[{name}] All normal and bright ANSI colors are identical")

        # Token colors on editor.background and blended lineHighlightBackground
        lbg = c["editor.lineHighlightBackground"]
        eff_lbg = blend(lbg, ebg) if len(lbg.lstrip("#")) == 8 else lbg
        for tc in vs["tokenColors"]:
            fg = tc["settings"].get("foreground")
            if not fg:
                continue
            r1 = contrast_ratio(fg, ebg)
            r2 = contrast_ratio(fg, eff_lbg)
            if r1 < 4.5:
                errors.append(f"[{name}] Token '{tc['name']}' ({fg}) on bg ({ebg}) = {r1:.2f}:1 (< 4.5)")
            if r2 < 4.5:
                errors.append(f"[{name}] Token '{tc['name']}' ({fg}) on activeLine ({eff_lbg}) = {r2:.2f}:1 (< 4.5)")

        # Semantic token consistency
        sem = vs["semanticTokenColors"]
        for key in ("namespace", "class", "struct", "interface", "enum", "typeParameter"):
            if sem[key] != sem["type"]:
                errors.append(f"[{name}] semanticTokenColors.{key} ({sem[key]}) != type ({sem['type']})")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate VS Code & Zed themes.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate contrast, schemas, and verify generated files are up to date without writing.",
    )
    args = parser.parse_args()

    spec = json.loads(PALETTES_PATH.read_text(encoding="utf-8"))
    vscode_themes = [(v, build_vscode_theme(v)) for v in spec["variants"]]
    zed_doc = {
        "$schema": "https://zed.dev/schema/themes/v0.2.0.json",
        "name": spec["family"],
        "author": spec["author"],
        "themes": [build_zed_variant(v) for v in spec["variants"]],
    }

    errors = validate_all(spec, vscode_themes, zed_doc)
    errors += icons.validate(spec, ROOT)
    if errors:
        print(f"Validation FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    outputs: list[tuple[pathlib.Path, str]] = []
    for v, vs in vscode_themes:
        outputs.append((ROOT / v["vscode_file"], json.dumps(vs, indent=2, ensure_ascii=False) + "\n"))
    outputs.append((ROOT / spec["zed_file"], json.dumps(zed_doc, indent=2, ensure_ascii=False) + "\n"))
    outputs += icons.text_outputs(spec, ROOT)
    font_path = icons.paths(spec, ROOT)["font"]
    orphans = icons.stale_svgs(spec, ROOT, [path for path, _ in outputs])
    try:
        font = icons.build_font(spec)
        font_stale = not font_path.exists() or icons.font_signature(font_path.read_bytes()) != icons.font_signature(font)
    except ImportError:
        font, font_stale = None, False

    if args.check:
        stale = []
        for path, expected in outputs:
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                stale.append(str(path.relative_to(ROOT)))
        stale += [f"{path.relative_to(ROOT)} (orphan)" for path in orphans]
        if font is None:
            print("WARNING: fontTools is not installed; the product icon font was not checked.", file=sys.stderr)
        elif font_stale:
            stale.append(str(font_path.relative_to(ROOT)))
        if stale:
            print("Generated theme files are out of date:", file=sys.stderr)
            for s in stale:
                print(f"  - {s}", file=sys.stderr)
            return 1
        print(f"OK: {spec['family']} ({len(spec['variants'])} variants + icon themes) passed all WCAG contrast, schema, and sync checks.")
        return 0

    if font is None:
        print("fontTools is required to build the product icon font: pip install fonttools", file=sys.stderr)
        return 1
    for path, content in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    for path in orphans:
        path.unlink()
    if font_stale:
        font_path.write_bytes(font)
    print(
        f"Built & validated {spec['family']} ({len(spec['variants'])} VS Code themes + 1 Zed family, "
        f"{len(icons.file_icon_layers())} file icons, {len(icons.product_icon_theme(spec)['iconDefinitions'])} product icons)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
