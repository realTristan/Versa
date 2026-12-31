from .app_settings import Settings, create_selected_menu_style

BACKGROUND_COLOR = "#6272a4"
SELECTED_COLOR = "#566388"
LINK_COLOR = "#ff79c6"

BACKGROUND_STYLE = f"background-color: {BACKGROUND_COLOR};"
SCROLL_BAR_STYLE = f"""
    QScrollBar:vertical {{ background: {BACKGROUND_COLOR}; }}
    QScrollBar:horizontal {{ background: {BACKGROUND_COLOR}; }}
"""


class AppFunctions:
    def setThemeHack(self):
        """Set the colors that a theme file can't change. Widgets that don't exist are skipped"""
        Settings.MENU_SELECTED_STYLESHEET = create_selected_menu_style(SELECTED_COLOR)

        styles = {
            "pushButton": BACKGROUND_STYLE,
            "plainTextEdit": BACKGROUND_STYLE,
            "tableWidget": SCROLL_BAR_STYLE,
            "scrollArea": SCROLL_BAR_STYLE,
            "comboBox": BACKGROUND_STYLE,
            "horizontalScrollBar": BACKGROUND_STYLE,
            "verticalScrollBar": BACKGROUND_STYLE,
            "commandLinkButton": f"color: {LINK_COLOR};",
        }

        for name, style in styles.items():
            widget = getattr(self.ui, name, None)

            if widget is not None:
                widget.setStyleSheet(style)
