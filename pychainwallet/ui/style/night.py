"""night theme. Dark background, blue accents."""

from textual.theme import Theme

THEME_NAME = "night"

NIGHT = Theme(
    name=THEME_NAME,
    primary="#3E88F7",
    secondary="#FFFFFF",
    accent="#3E88F7",
    foreground="#FFFFFF",
    background="#000000",
    surface="#1C1C1D",
    panel="#1D1D1D",
    warning="#CD7800",
    error="#EB5545",
    success="#30CF30",
    dark=True,
    variables={
        "text": "#FFFFFF",
        "text-muted": "#98989E",
        "text-disabled": "#8F8F8F",
        "button-color-foreground": "#FFFFFF",
        "footer-key-foreground": "#FFFFFF",
        "footer-key-background": "#3A3A3C",
        "footer-description-foreground": "#98989E",
        "footer-item-background": "#1D1D1D",
        "input-cursor-background": "#3E88F7",
        "input-cursor-foreground": "#FFFFFF",
        "input-selection-background": "#3E88F7 35%",
    },
)
