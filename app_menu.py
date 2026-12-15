"""Window-bounded, single-panel navigation for the hamburger button."""
from PySide6.QtCore import Qt, QRect, QSize, QEvent
from PySide6.QtGui import QAction, QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QListWidget, QListWidgetItem,
    QMenu, QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout)
from themes import MODERN_THEMES, PALETTES

HINT = Qt.ItemDataRole.UserRole
DIVIDER = HINT + 1


class MenuRows(QStyledItemDelegate):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel

    def sizeHint(self, option, index):
        return QSize(1, self.panel.row_height + (7 if index.data(DIVIDER) else 0))

    def paint(self, painter, option, index):
        painter.save()
        rect = option.rect
        fg, muted, border, highlight, selected = self.panel.colors
        if index.data(DIVIDER):
            painter.setPen(border)
            painter.drawLine(rect.left()+8, rect.top()+3, rect.right()-8, rect.top()+3)
            rect = rect.adjusted(0, 7, 0, 0)
        enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
        active = enabled and bool(option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_Selected))
        if active:
            painter.setRenderHint(painter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(highlight)
            radius = 5 if self.panel.modern else 0
            painter.drawRoundedRect(rect.adjusted(0, 1, -1, -1), radius, radius)
        rect = rect.adjusted(10, 0, -11, 0)
        hint = index.data(HINT)
        if hint:
            painter.setPen(selected if active else muted)
            painter.drawText(rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, hint)
            rect.setRight(rect.right()-option.fontMetrics.horizontalAdvance(hint)-16)
        painter.setPen(selected if active else fg if enabled else muted)
        text = option.fontMetrics.elidedText(index.data(), Qt.TextElideMode.ElideRight, max(0,rect.width()))
        painter.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        painter.restore()


class AppMenu(QFrame):
    def __init__(self, browser):
        super().__init__(browser)
        self.hide()
        self.browser = browser
        self.setObjectName('frogMenu')
        self.setAccessibleName('Froggo menu')
        self.stack = []
        self.back = QPushButton()
        self.back.setAccessibleName('Back to previous menu')
        self.back.clicked.connect(self.go_back)
        self.rows = QListWidget()
        self.rows.setAccessibleName('Menu commands')
        self.rows.setMouseTracking(True)
        self.rows.setFrameShape(QFrame.Shape.NoFrame)
        self.rows.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rows.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.rows.setItemDelegate(MenuRows(self))
        self.rows.itemClicked.connect(self.choose)
        self.rows.installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6,6,6,6)
        layout.setSpacing(3)
        layout.addWidget(self.back)
        layout.addWidget(self.rows)
        self.setFocusProxy(self.rows)
        self.setMinimumSize(1,1)
        self.rows.setMinimumSize(0,0)

    def open_menu(self):
        if self.isVisible():
            self.hide()
            return
        self.stack.clear()
        name = self.browser.config['theme']
        self.modern = name in MODERN_THEMES
        _, bg, fg, accent, contrasting, _, border, _, hover = PALETTES[name]
        muted = '#b9b7c3' if name=='Modern Dark' else '#62616d' if self.modern else fg
        self.colors = tuple(map(QColor,(fg,muted,border,hover if self.modern else accent,
                                        fg if self.modern else contrasting)))
        self.setStyleSheet(f"""
            QFrame#frogMenu {{background:{bg}; border:1px solid {border};}}
            QListWidget {{background:{bg}; color:{fg}; border:0; padding:0;}}
            QPushButton {{background:{bg}; color:{fg}; text-align:left; padding:6px 9px; border:0;}}
            QPushButton:hover,QPushButton:focus {{background:{hover}; color:{fg};}}
        """)
        self.row_height = max(28,self.rows.fontMetrics().height()+11)
        self.display(self.browser.populate_app_menu())
        self.show()
        self.raise_()
        self.fit()
        self.rows.setFocus(Qt.FocusReason.PopupFocusReason)

    def display(self, entries, title='', row=-1):
        self.entries = entries
        self.title = title
        self.back.setVisible(bool(self.stack))
        self.back.setText('‹   '+title.replace('&','&&'))
        self.rows.clear()
        self.commands = []
        divider = False
        height = 0
        for entry in entries:
            if entry is None:
                divider = bool(self.commands)
                continue
            text, command = entry
            item = QListWidgetItem(text)
            hint = ''
            if isinstance(command, (list,QMenu)):
                hint = '›'
            elif isinstance(command,QAction):
                hint = command.shortcut().toString()
                if not command.isEnabled():
                    item.setFlags(Qt.ItemFlag.NoItemFlags)
                if command.isCheckable():
                    hint = '✓' if command.isChecked() else ''
            item.setData(HINT,hint)
            item.setData(DIVIDER,divider)
            item.setToolTip(text)
            self.rows.addItem(item)
            self.commands.append(command)
            height += self.row_height + (7 if divider else 0)
            divider = False
        self.rows.setCurrentRow(row)
        self.rows.scrollToTop()
        if row >= 0:
            self.rows.scrollToItem(self.rows.item(row))
        self.content_height = height+16+(self.back.sizeHint().height()+3 if self.stack else 0)
        self.fit()

    def fit(self):
        button = self.browser.app_menu_button
        anchor = button.mapToGlobal(button.rect().bottomLeft())
        screen = QGuiApplication.screenAt(anchor) or button.screen()
        bounds = QRect(self.browser.mapToGlobal(self.browser.rect().topLeft()),self.browser.size())
        bounds = bounds.intersected(screen.availableGeometry()).adjusted(4,4,-4,-4)
        if bounds.isEmpty():
            self.hide()
            return
        width = min(bounds.width(),max(264,self.rows.fontMetrics().horizontalAdvance('Customize buttons and shortcuts')+56))
        top = max(bounds.top(),anchor.y()+3)
        if bounds.bottom()-top < 4*self.row_height:
            top = bounds.top()
        height = min(self.content_height,bounds.bottom()-top+1,14*self.row_height)
        left = max(bounds.left(),min(anchor.x(),bounds.right()-width+1))
        local = self.browser.mapFromGlobal(bounds.topLeft())
        self.setGeometry(local.x()+left-bounds.left(),local.y()+top-bounds.top(),width,height)

    def choose(self,item):
        if not item or not item.flags() & Qt.ItemFlag.ItemIsEnabled:
            return
        command = self.commands[self.rows.row(item)]
        if isinstance(command,(list,QMenu)):
            entries = command
            if isinstance(command,QMenu):
                command.aboutToShow.emit()
                entries = menu_entries(command)
            if entries:
                self.stack.append((self.entries,self.title,self.rows.row(item)))
                self.display(entries,item.text(),0)
                self.rows.setFocus()
            return
        self.hide()
        if isinstance(command,QAction):
            command.trigger()
        else:
            command()

    def go_back(self):
        if self.stack:
            self.display(*self.stack.pop())
            self.rows.setFocus()
        else:
            self.hide()

    def eventFilter(self,obj,event):
        if obj is self.rows and event.type()==QEvent.Type.KeyPress:
            key=event.key()
            if key==Qt.Key.Key_Escape:
                self.hide()
                return True
            if key in (Qt.Key.Key_Left,Qt.Key.Key_Backspace):
                self.go_back()
                return True
            if key in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Space,Qt.Key.Key_Right):
                item=self.rows.currentItem()
                if item and (key!=Qt.Key.Key_Right or isinstance(self.commands[self.rows.row(item)],(list,QMenu))):
                    self.choose(item)
                return True
        return super().eventFilter(obj,event)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)


def menu_entries(menu):
    entries=[]
    for action in menu.actions():
        if not action.isVisible():
            continue
        if action.isSeparator():
            entries.append(None)
            continue
        label=action.text().replace('&&','\0').replace('&','').replace('\0','&')
        entries.append((label,action.menu() or action))
    return entries
