"""PNG markup without changing the source website."""
from PySide6.QtCore import Qt,QRect,QLineF
from PySide6.QtGui import QColor,QPainter,QPen,QShortcut,QKeySequence
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QPushButton,
    QScrollArea,QWidget,QColorDialog,QDialogButtonBox,QInputDialog)


class Canvas(QWidget):
    def __init__(self,image,mode):
        super().__init__()
        self.image=image
        self.mode=mode
        self.setFixedSize(image.size())
        self.setCursor(Qt.CrossCursor)
        self.shapes=[]
        self.start=None
        self.color=QColor('#ef3939')

    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton:
            return
        pos=event.position().toPoint()
        if self.mode.currentText()=='Text':
            text,ok=QInputDialog.getText(self,'Text','Caption')
            if ok and text:
                self.shapes.append(('Text',pos,text,self.color))
                self.update()
            return
        self.start=self.end=pos

    def mouseMoveEvent(self,event):
        if self.start is not None:
            self.end=event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self,event):
        if self.start is not None:
            self.shapes.append((self.mode.currentText(),self.start,event.position().toPoint(),self.color))
            self.start=None
            self.update()

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.drawImage(0,0,self.image)
        for shape in self.shapes:
            self.draw(painter,*shape)
        if self.start is not None:
            self.draw(painter,self.mode.currentText(),self.start,self.end,self.color)
        painter.end()

    @staticmethod
    def draw(painter,mode,start,end,color):
        painter.setPen(QPen(color,4))
        if mode=='Text':
            font=painter.font()
            font.setPixelSize(22)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(start,end)
        elif mode=='Arrow':
            painter.drawLine(start,end)
            for offset in (-28,28):
                line=QLineF(end,start)
                line.setLength(16)
                line.setAngle(line.angle()+offset)
                painter.drawLine(line)
        elif mode=='Cover':
            painter.fillRect(QRect(start,end).normalized(),Qt.black)
        else:
            painter.drawRect(QRect(start,end).normalized())

    def undo(self):
        if self.shapes:
            self.shapes.pop()
            self.update()

    def flatten(self):
        painter=QPainter(self.image)
        for shape in self.shapes:
            self.draw(painter,*shape)
        painter.end()


def annotate(parent,image):
    d=QDialog(parent)
    d.resize(900,640)
    d.setWindowTitle('Annotate screenshot')
    layout=QVBoxLayout(d)
    tools=QHBoxLayout()
    layout.addLayout(tools)
    mode=QComboBox()
    mode.addItems(['Rectangle','Arrow','Text','Cover'])
    tools.addWidget(mode)
    canvas=Canvas(image,mode)
    def choose():
        color=QColorDialog.getColor(canvas.color,d)
        if color.isValid():
            canvas.color=color
    for label,fn in [('Color',choose),('Undo',canvas.undo)]:
        button=QPushButton(label)
        button.clicked.connect(fn)
        tools.addWidget(button)
    QShortcut(QKeySequence.Undo,d,activated=canvas.undo)
    scroll=QScrollArea()
    scroll.setWidget(canvas)
    layout.addWidget(scroll)
    buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    layout.addWidget(buttons)
    accepted=d.exec()
    if accepted:
        canvas.flatten()
    d.deleteLater()
    return bool(accepted)
