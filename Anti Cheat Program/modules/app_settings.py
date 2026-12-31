class Settings:
    MENU_WIDTH = 240
    TIME_ANIMATION = 500  # Milliseconds

    # The style of the selected menu button, with a red line on its left side.
    # Without a selector, the tooltip of the button would get this style too
    MENU_SELECTED_STYLESHEET = """
    QPushButton {
        border-left: 22px solid qlineargradient(
            spread:pad, x1:0.034, y1:0, x2:0.216, y2:0,
            stop:0.499 rgba(255, 0, 78, 255), stop:0.5 rgba(85, 170, 255, 0)
        );
        background-color: rgb(40, 44, 52);
    }
    """
