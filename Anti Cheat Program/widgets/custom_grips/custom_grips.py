from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QSizeGrip, QWidget

GRIP_SIZE = 10
MAX_WIDTH = 16777215
TRANSPARENT = "background: transparent"


class CustomGrip(QWidget):
    def __init__(self, parent, position, disable_color=False):
        super().__init__(parent)
        self.window_widget = parent
        self.wi = Widgets()

        setup_functions = {
            Qt.TopEdge: self.setup_top,
            Qt.BottomEdge: self.setup_bottom,
            Qt.LeftEdge: self.setup_left,
            Qt.RightEdge: self.setup_right,
        }

        # The frames that are visible for this position
        frames = setup_functions[position]()

        if disable_color:
            for frame in frames:
                frame.setStyleSheet(TRANSPARENT)

    # SETUP
    # ////////////////////////
    def setup_top(self):
        self.wi.top(self)
        self.setGeometry(0, 0, self.window_widget.width(), GRIP_SIZE)
        self.setMaximumHeight(GRIP_SIZE)

        self.left_corner = QSizeGrip(self.wi.top_left)
        self.right_corner = QSizeGrip(self.wi.top_right)
        self.wi.top.mouseMoveEvent = self.resize_top

        return [self.wi.top_left, self.wi.top_right, self.wi.top]

    def setup_bottom(self):
        window = self.window_widget

        self.wi.bottom(self)
        self.setGeometry(0, window.height() - GRIP_SIZE, window.width(), GRIP_SIZE)
        self.setMaximumHeight(GRIP_SIZE)

        self.left_corner = QSizeGrip(self.wi.bottom_left)
        self.right_corner = QSizeGrip(self.wi.bottom_right)
        self.wi.bottom.mouseMoveEvent = self.resize_bottom

        return [self.wi.bottom_left, self.wi.bottom_right, self.wi.bottom]

    def setup_left(self):
        self.wi.left(self)
        self.setGeometry(0, GRIP_SIZE, GRIP_SIZE, self.window_widget.height())
        self.setMaximumWidth(GRIP_SIZE)
        self.wi.leftgrip.mouseMoveEvent = self.resize_left

        return [self.wi.leftgrip]

    def setup_right(self):
        window = self.window_widget

        self.wi.right(self)
        self.setGeometry(window.width() - GRIP_SIZE, GRIP_SIZE, GRIP_SIZE, window.height())
        self.setMaximumWidth(GRIP_SIZE)
        self.wi.rightgrip.mouseMoveEvent = self.resize_right

        return [self.wi.rightgrip]

    # RESIZE THE WINDOW
    # ////////////////////////
    # bottom() and right() are the last pixel inside of the window, so they're one too low
    def resize_top(self, event):
        window = self.window_widget
        height = max(window.minimumHeight(), window.height() - event.pos().y())

        geometry = window.geometry()
        geometry.setTop(geometry.bottom() - height + 1)
        window.setGeometry(geometry)
        event.accept()

    def resize_bottom(self, event):
        window = self.window_widget
        height = max(window.minimumHeight(), window.height() + event.pos().y())

        window.resize(window.width(), height)
        event.accept()

    def resize_left(self, event):
        window = self.window_widget
        width = max(window.minimumWidth(), window.width() - event.pos().x())

        geometry = window.geometry()
        geometry.setLeft(geometry.right() - width + 1)
        window.setGeometry(geometry)
        event.accept()

    def resize_right(self, event):
        window = self.window_widget
        width = max(window.minimumWidth(), window.width() + event.pos().x())

        window.resize(width, window.height())
        event.accept()

    def resizeEvent(self, event):
        """Keep the frames the same size as the side of the window"""
        side_height = self.height() - GRIP_SIZE * 2

        if hasattr(self.wi, "container_top"):
            self.wi.container_top.setGeometry(0, 0, self.width(), GRIP_SIZE)
        elif hasattr(self.wi, "container_bottom"):
            self.wi.container_bottom.setGeometry(0, 0, self.width(), GRIP_SIZE)
        elif hasattr(self.wi, "leftgrip"):
            self.wi.leftgrip.setGeometry(0, 0, GRIP_SIZE, side_height)
        elif hasattr(self.wi, "rightgrip"):
            self.wi.rightgrip.setGeometry(0, 0, GRIP_SIZE, side_height)


# The frames that are dragged to resize the window
class Widgets:
    def top(self, Form):
        if not Form.objectName():
            Form.setObjectName("Form")
        self.container_top = QFrame(Form)
        self.container_top.setObjectName("container_top")
        self.container_top.setGeometry(QRect(0, 0, 500, 10))
        self.container_top.setMinimumSize(QSize(0, 10))
        self.container_top.setMaximumSize(QSize(MAX_WIDTH, GRIP_SIZE))
        self.container_top.setFrameShape(QFrame.NoFrame)
        self.container_top.setFrameShadow(QFrame.Raised)
        self.top_layout = QHBoxLayout(self.container_top)
        self.top_layout.setSpacing(0)
        self.top_layout.setObjectName("top_layout")
        self.top_layout.setContentsMargins(0, 0, 0, 0)
        self.top_left = QFrame(self.container_top)
        self.top_left.setObjectName("top_left")
        self.top_left.setMinimumSize(QSize(10, 10))
        self.top_left.setMaximumSize(QSize(10, 10))
        self.top_left.setCursor(QCursor(Qt.SizeFDiagCursor))
        self.top_left.setStyleSheet("background-color: rgb(33, 37, 43);")
        self.top_left.setFrameShape(QFrame.NoFrame)
        self.top_left.setFrameShadow(QFrame.Raised)
        self.top_layout.addWidget(self.top_left)
        self.top = QFrame(self.container_top)
        self.top.setObjectName("top")
        self.top.setCursor(QCursor(Qt.SizeVerCursor))
        self.top.setStyleSheet("background-color: rgb(85, 255, 255);")
        self.top.setFrameShape(QFrame.NoFrame)
        self.top.setFrameShadow(QFrame.Raised)
        self.top_layout.addWidget(self.top)
        self.top_right = QFrame(self.container_top)
        self.top_right.setObjectName("top_right")
        self.top_right.setMinimumSize(QSize(10, 10))
        self.top_right.setMaximumSize(QSize(10, 10))
        self.top_right.setCursor(QCursor(Qt.SizeBDiagCursor))
        self.top_right.setStyleSheet("background-color: rgb(33, 37, 43);")
        self.top_right.setFrameShape(QFrame.NoFrame)
        self.top_right.setFrameShadow(QFrame.Raised)
        self.top_layout.addWidget(self.top_right)

    def bottom(self, Form):
        if not Form.objectName():
            Form.setObjectName("Form")
        self.container_bottom = QFrame(Form)
        self.container_bottom.setObjectName("container_bottom")
        self.container_bottom.setGeometry(QRect(0, 0, 500, 10))
        self.container_bottom.setMinimumSize(QSize(0, 10))
        self.container_bottom.setMaximumSize(QSize(MAX_WIDTH, GRIP_SIZE))
        self.container_bottom.setFrameShape(QFrame.NoFrame)
        self.container_bottom.setFrameShadow(QFrame.Raised)
        self.bottom_layout = QHBoxLayout(self.container_bottom)
        self.bottom_layout.setSpacing(0)
        self.bottom_layout.setObjectName("bottom_layout")
        self.bottom_layout.setContentsMargins(0, 0, 0, 0)
        self.bottom_left = QFrame(self.container_bottom)
        self.bottom_left.setObjectName("bottom_left")
        self.bottom_left.setMinimumSize(QSize(10, 10))
        self.bottom_left.setMaximumSize(QSize(10, 10))
        self.bottom_left.setCursor(QCursor(Qt.SizeBDiagCursor))
        self.bottom_left.setStyleSheet("background-color: rgb(33, 37, 43);")
        self.bottom_left.setFrameShape(QFrame.NoFrame)
        self.bottom_left.setFrameShadow(QFrame.Raised)
        self.bottom_layout.addWidget(self.bottom_left)
        self.bottom = QFrame(self.container_bottom)
        self.bottom.setObjectName("bottom")
        self.bottom.setCursor(QCursor(Qt.SizeVerCursor))
        self.bottom.setStyleSheet("background-color: rgb(85, 170, 0);")
        self.bottom.setFrameShape(QFrame.NoFrame)
        self.bottom.setFrameShadow(QFrame.Raised)
        self.bottom_layout.addWidget(self.bottom)
        self.bottom_right = QFrame(self.container_bottom)
        self.bottom_right.setObjectName("bottom_right")
        self.bottom_right.setMinimumSize(QSize(10, 10))
        self.bottom_right.setMaximumSize(QSize(10, 10))
        self.bottom_right.setCursor(QCursor(Qt.SizeFDiagCursor))
        self.bottom_right.setStyleSheet("background-color: rgb(33, 37, 43);")
        self.bottom_right.setFrameShape(QFrame.NoFrame)
        self.bottom_right.setFrameShadow(QFrame.Raised)
        self.bottom_layout.addWidget(self.bottom_right)

    def left(self, Form):
        if not Form.objectName():
            Form.setObjectName("Form")
        self.leftgrip = QFrame(Form)
        self.leftgrip.setObjectName("left")
        self.leftgrip.setGeometry(QRect(0, 10, 10, 480))
        self.leftgrip.setMinimumSize(QSize(10, 0))
        self.leftgrip.setCursor(QCursor(Qt.SizeHorCursor))
        self.leftgrip.setStyleSheet("background-color: rgb(255, 121, 198);")
        self.leftgrip.setFrameShape(QFrame.NoFrame)
        self.leftgrip.setFrameShadow(QFrame.Raised)

    def right(self, Form):
        if not Form.objectName():
            Form.setObjectName("Form")
        Form.resize(500, 500)
        self.rightgrip = QFrame(Form)
        self.rightgrip.setObjectName("right")
        self.rightgrip.setGeometry(QRect(0, 0, 10, 500))
        self.rightgrip.setMinimumSize(QSize(10, 0))
        self.rightgrip.setCursor(QCursor(Qt.SizeHorCursor))
        self.rightgrip.setStyleSheet("background-color: rgb(255, 0, 127);")
        self.rightgrip.setFrameShape(QFrame.NoFrame)
        self.rightgrip.setFrameShadow(QFrame.Raised)
