from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QPushButton, QSizeGrip

from widgets import CustomGrip

from .app_settings import Settings

GRIP_SIZE = 10
WINDOW_MARGIN = 10
CLOSED_MENU_WIDTH = 60
DOUBLE_CLICK_DELAY = 250  # Milliseconds

SHADOW_RADIUS = 17
SHADOW_COLOR = QColor(0, 0, 0, 150)

RESTORE_ICON = ":/icons/images/icons/icon_restore.png"
MAXIMIZE_ICON = ":/icons/images/icons/icon_maximize.png"


# Every function takes the main window as the first argument
class UIFunctions:
    # MAXIMIZE/RESTORE
    # ///////////////////////////////////////////////////////////////
    def maximize_restore(self):
        if self.isMaximized():
            UIFunctions.restore(self)
        else:
            UIFunctions.maximize(self)

    def maximize(self):
        self.showMaximized()
        self.ui.appMargins.setContentsMargins(0, 0, 0, 0)
        self.ui.maximizeRestoreAppBtn.setToolTip("Restore")
        self.ui.maximizeRestoreAppBtn.setIcon(QIcon(RESTORE_ICON))
        UIFunctions.show_grips(self, False)

    def restore(self):
        margins = [WINDOW_MARGIN] * 4

        self.showNormal()
        self.resize(self.width() + 1, self.height() + 1)
        self.ui.appMargins.setContentsMargins(*margins)
        self.ui.maximizeRestoreAppBtn.setToolTip("Maximize")
        self.ui.maximizeRestoreAppBtn.setIcon(QIcon(MAXIMIZE_ICON))
        UIFunctions.show_grips(self, True)

    def show_grips(self, visible):
        grips = [
            self.ui.frame_size_grip,
            self.left_grip,
            self.right_grip,
            self.top_grip,
            self.bottom_grip,
        ]

        for grip in grips:
            grip.setVisible(visible)

    # TOGGLE MENU
    # ///////////////////////////////////////////////////////////////
    def toggleMenu(self):
        width = self.ui.leftMenuBg.width()

        if width == CLOSED_MENU_WIDTH:
            new_width = Settings.MENU_WIDTH
        else:
            new_width = CLOSED_MENU_WIDTH

        self.animation = QPropertyAnimation(self.ui.leftMenuBg, b"minimumWidth")
        self.animation.setDuration(Settings.TIME_ANIMATION)
        self.animation.setStartValue(width)
        self.animation.setEndValue(new_width)
        self.animation.setEasingCurve(QEasingCurve.InOutQuart)
        self.animation.start()

    # SELECT/DESELECT MENU
    # ///////////////////////////////////////////////////////////////
    def selectMenu(style):
        return style + Settings.MENU_SELECTED_STYLESHEET

    def deselectMenu(style):
        return style.replace(Settings.MENU_SELECTED_STYLESHEET, "")

    def is_selected(style):
        return Settings.MENU_SELECTED_STYLESHEET in style

    def resetStyle(self, selected_button):
        """Deselect every button except for the selected one"""
        for button in self.ui.topMenu.findChildren(QPushButton):
            if button.objectName() != selected_button:
                button.setStyleSheet(UIFunctions.deselectMenu(button.styleSheet()))

    # IMPORT THEMES FILES QSS/CSS
    # ///////////////////////////////////////////////////////////////
    def theme(self, path, use_custom_theme):
        if not use_custom_theme:
            return

        with open(path) as file:
            self.ui.styleSheet.setStyleSheet(file.read())

    # GUI DEFINITIONS
    # ///////////////////////////////////////////////////////////////
    def uiDefinitions(self):
        if Settings.ENABLE_CUSTOM_TITLE_BAR:
            UIFunctions.add_custom_title_bar(self)
        else:
            UIFunctions.hide_custom_title_bar(self)

        UIFunctions.add_shadow(self)

        self.sizegrip = QSizeGrip(self.ui.frame_size_grip)
        self.sizegrip.setStyleSheet("width: 20px; height: 20px; margin 0px; padding: 0px;")

        self.ui.minimizeAppBtn.clicked.connect(self.showMinimized)
        self.ui.maximizeRestoreAppBtn.clicked.connect(lambda: UIFunctions.maximize_restore(self))

    def add_custom_title_bar(self):
        def double_click_title(event):
            if event.type() == QEvent.MouseButtonDblClick:
                QTimer.singleShot(DOUBLE_CLICK_DELAY, lambda: UIFunctions.maximize_restore(self))

        def move_window(event):
            # A maximized window can't be moved
            if self.isMaximized():
                UIFunctions.restore(self)

            if event.buttons() == Qt.LeftButton:
                mouse_position = event.globalPosition().toPoint()
                self.move(self.pos() + mouse_position - self.dragPos)
                self.dragPos = mouse_position
                event.accept()

        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.ui.titleRightInfo.mouseDoubleClickEvent = double_click_title
        self.ui.titleRightInfo.mouseMoveEvent = move_window

        self.left_grip = CustomGrip(self, Qt.LeftEdge, True)
        self.right_grip = CustomGrip(self, Qt.RightEdge, True)
        self.top_grip = CustomGrip(self, Qt.TopEdge, True)
        self.bottom_grip = CustomGrip(self, Qt.BottomEdge, True)

    def hide_custom_title_bar(self):
        self.ui.appMargins.setContentsMargins(0, 0, 0, 0)
        self.ui.minimizeAppBtn.hide()
        self.ui.maximizeRestoreAppBtn.hide()
        self.ui.closeAppBtn.hide()
        self.ui.frame_size_grip.hide()

    def add_shadow(self):
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(SHADOW_RADIUS)
        self.shadow.setOffset(0, 0)
        self.shadow.setColor(SHADOW_COLOR)
        self.ui.bgApp.setGraphicsEffect(self.shadow)

    def resize_grips(self):
        if not Settings.ENABLE_CUSTOM_TITLE_BAR:
            return

        width = self.width()
        height = self.height()

        self.left_grip.setGeometry(0, GRIP_SIZE, GRIP_SIZE, height)
        self.right_grip.setGeometry(width - GRIP_SIZE, GRIP_SIZE, GRIP_SIZE, height)
        self.top_grip.setGeometry(0, 0, width, GRIP_SIZE)
        self.bottom_grip.setGeometry(0, height - GRIP_SIZE, width, GRIP_SIZE)
