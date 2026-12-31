def create_selected_menu_style(background_color):
    """The style of the selected menu button, with a red line on its left side"""
    return f"""
    border-left: 22px solid qlineargradient(
        spread:pad, x1:0.034, y1:0, x2:0.216, y2:0,
        stop:0.499 rgba(255, 0, 78, 255), stop:0.5 rgba(85, 170, 255, 0)
    );
    background-color: {background_color};
    """


class Settings:
    ENABLE_CUSTOM_TITLE_BAR = True
    MENU_WIDTH = 240
    TIME_ANIMATION = 500  # Milliseconds

    MENU_SELECTED_STYLESHEET = create_selected_menu_style("rgb(40, 44, 52)")
