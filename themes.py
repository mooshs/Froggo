"""Local browser chrome themes; no changes to website content or engine settings."""
CLASSIC_STYLE = '''
QMainWindow {background:#c0c0c0; color:#000000; font-family:Tahoma, "Microsoft Sans Serif", Arial; font-size:12px;}
QMenuBar {background:#c0c0c0; color:#000000; border-bottom:1px solid #808080; spacing:0px; padding:1px;}
QMenuBar::item {background:transparent; padding:4px 8px; margin:0px;}
QMenuBar::item:selected {background:#0a246a; color:#ffffff;}
QMenu {background:#c0c0c0; color:#000000; border:1px solid #808080;}
QMenu::item {padding:4px 24px 4px 24px;}
QMenu::item:selected {background:#0a246a; color:#ffffff;}
QToolBar {background:#d4d0c8; border-top:1px solid #ffffff; border-left:1px solid #ffffff; border-right:1px solid #808080; border-bottom:1px solid #808080; spacing:2px; padding:2px;}
QToolBar::separator {width:6px;}
QToolButton {background:#d4d0c8; color:#000000; border:1px solid transparent; padding:2px 5px; margin:0px; min-height:22px;}
QToolButton:hover {border-top:1px solid #ffffff; border-left:1px solid #ffffff; border-right:1px solid #808080; border-bottom:1px solid #808080;}
QToolButton:pressed {border-top:1px solid #808080; border-left:1px solid #808080; border-right:1px solid #ffffff; border-bottom:1px solid #ffffff;}
QLineEdit, QComboBox, QPlainTextEdit {background:#ffffff; color:#000000; border-top:1px solid #808080; border-left:1px solid #808080; border-right:1px solid #ffffff; border-bottom:1px solid #ffffff; padding:2px; selection-background-color:#0a246a; selection-color:#ffffff;}
QTabWidget::pane {border:1px solid #808080; background:#ffffff; top:-1px;}
QTabBar::tab {background:#d4d0c8; color:#000000; border:1px solid #808080; border-bottom:none; padding:4px 12px; min-width:80px; margin-right:1px;}
QTabBar::tab:selected {background:#ffffff; position:relative; top:1px;}
QStatusBar {background:#d4d0c8; color:#000000; border-top:1px solid #808080;}
QStatusBar QLabel {border-top:1px solid #808080; border-left:1px solid #808080; border-right:1px solid #ffffff; border-bottom:1px solid #ffffff; padding:1px 6px; min-width:100px;}
QLabel#toolbarLabel {padding:0 4px; color:#000000;}
'''

# Palettes: window, panel, foreground, accent, accent text, highlight edge,
# shadow edge, input background, selected tab background.
PALETTES = {
    'Classic IE': ('#c0c0c0','#d4d0c8','#000000','#0a246a','#ffffff','#ffffff','#808080','#ffffff','#ffffff'),
    'Half-Life': ('#292a25','#3d4035','#f0e6ca','#ed8c22','#171812','#777766','#161812','#22241e','#4b4d3e'),
    'Black Mesa': ('#20252a','#303940','#e5edf0','#e5ac43','#141a1c','#65747b','#11161a','#151b20','#424c53'),
    'Midnight': ('#191b24','#292d3b','#e0e4f2','#a3b9f7','#14192a','#50566a','#10121a','#1a1d28','#373c4d'),
    'Windows XP': ('#ece9d8','#dbe7f6','#18345c','#316ac5','#ffffff','#ffffff','#8099bf','#ffffff','#f5f8ff'),
    'Portal': ('#20262d','#303b43','#e3eef3','#28b6e7','#10232c','#647986','#11181d','#141c22','#42515b'),
    'Modern Dark': ('#1c1b22','#2b2a33','#fbfbfe','#00b4d8','#101015','#4d4b56','#45434f','#1c1b22','#42414d'),
    'Modern Light': ('#e9e9ef','#f9f9fb','#24232b','#0060df','#ffffff','#ffffff','#c8c7d0','#ffffff','#ffffff'),
    'Vista Aero': ('#c4dce9','#dcecf6','#102638','#176293','#ffffff','#ffffff','#698ca5','#ffffff','#f5fcff'),
    'Windows 7': ('#dbeafa','#eaf3fc','#162d48','#206bb4','#ffffff','#ffffff','#89a8c8','#ffffff','#fff5d6'),
    'Windows 98': ('#c0c0c0','#c0c0c0','#000000','#000080','#ffffff','#ffffff','#808080','#ffffff','#e4e4e4'),
}
DEFAULT_THEME = 'Classic IE'

def normalize_theme(name):
    return name if isinstance(name,str) and name in PALETTES else DEFAULT_THEME

def stylesheet(name):
    name = normalize_theme(name)
    if name in MODERN_THEMES:
        return modern_stylesheet(name)
    window,panel,fg,accent,accent_text,light,shadow,field,selected = PALETTES[name]
    # Substitute simultaneously so palette values cannot accidentally cascade.
    import re
    colors={'#c0c0c0':window,'#d4d0c8':panel,'#000000':fg,'#0a246a':accent,'#ffffff':light,'#808080':shadow}
    result=re.sub('|'.join(colors),lambda m:colors[m.group()],CLASSIC_STYLE)
    # Explicit field and selected-state colors, independent of bevel colors.
    result += f"""
QDialog, QMessageBox, QInputDialog {{background:{window}; color:{fg};}}
QLabel, QCheckBox, QRadioButton, QGroupBox {{color:{fg};}}
QMenuBar::item:selected, QMenu::item:selected {{background:{accent};color:{accent_text};}}
QLineEdit, QComboBox, QPlainTextEdit, QComboBox QAbstractItemView {{background:{field};color:{fg};selection-background-color:{accent};selection-color:{accent_text};}}
QTabWidget::pane {{background:{field};}}
QTabBar::tab:selected {{background:{selected};color:{fg};}}
QTabBar::tab:hover, QToolButton:hover {{color:{fg};border-color:{accent};}}
QPushButton {{background:{panel};color:{fg};border:1px solid {shadow};border-top-color:{light};border-left-color:{light};padding:5px 12px;}}
QPushButton:hover, QPushButton:focus {{border:1px solid {accent};}}
QPushButton:pressed {{background:{selected};}}
QPushButton:disabled, QMenu::item:disabled, QToolButton:disabled {{color:{shadow};}}
QStatusBar {{color:{fg};}}
"""
    if name in ('Vista Aero','Windows 7'):
        edge = '#78adc8' if name == 'Vista Aero' else '#aecbed'
        gloss = '#a2d1ed' if name == 'Vista Aero' else '#d5e7fa'
        result += f'''
QMenuBar,QToolBar {{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:0.48 {panel},stop:0.50 {gloss},stop:1 {window});border:0;border-bottom:1px solid {edge};padding:2px;}}
QToolButton {{border-radius:4px;padding:3px;border:1px solid transparent;}}
QToolButton:hover {{background:#effaff;border:1px solid {edge};}}
QTabBar::tab {{border:1px solid {edge};border-top-left-radius:6px;border-top-right-radius:6px;padding:5px 10px;background:{gloss};}}
QTabBar::tab:selected {{background:{selected};border-bottom-color:{selected};}}
QLineEdit {{border:1px solid {shadow};border-radius:3px;padding:3px;}}
'''
    if name in ('Half-Life','Black Mesa'):
        result += f"QToolBar {{border-bottom:2px solid {accent};}} QTabBar::tab:selected {{border-top:2px solid {accent};}} QStatusBar QLabel {{color:{accent};}}"
    result += f"QListWidget,QTreeWidget,QTableWidget,QTextEdit,QSpinBox {{background:{field};color:{fg};selection-background-color:{accent};selection-color:{accent_text};}} QHeaderView::section {{background:{panel};color:{fg};padding:4px;}} QTabBar::tab {{color:{fg};}}"
    if name=='Windows XP':
        result += "QMenuBar,QToolBar {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f6f9fe,stop:1 #b7cdec);} QTabBar::tab:selected {border-top:3px solid #e9a334;}"
    if name=='Portal':
        result += "QToolBar {border-bottom:2px solid #28b6e7;} QTabBar::tab:selected {border-top:2px solid #f59a38;}"
    return result


# A separate visual language, rather than a recolored beveled classic theme.
from pathlib import Path
MODERN_THEMES = ('Modern Dark', 'Modern Light')
ICON_ROOT = Path(__file__).resolve().parent / 'icons'
MODERN_ICONS = ('back','forward','stop','refresh','home','menu','plus','close')

def modern_icon(name, icon):
    if name not in MODERN_THEMES or icon not in MODERN_ICONS:
        raise ValueError('Unknown modern theme or icon')
    return ICON_ROOT / ('dark' if name == 'Modern Dark' else 'light') / (icon + '.svg')

def modern_stylesheet(name):
    window,panel,fg,accent,accent_text,light,shadow,field,selected = PALETTES[name]
    hover = '#383743' if name == 'Modern Dark' else '#e4e4ec'
    muted = '#b9b7c3' if name == 'Modern Dark' else '#62616d'
    disabled = '#817f8a' if name == 'Modern Dark' else '#91909b'
    close = modern_icon(name,'close').as_posix().replace('"','\\"')
    return f"""
QWidget {{font-family:"Segoe UI", Arial; font-size:13px; color:{fg};}}
QMainWindow, QDialog, QMessageBox, QInputDialog {{background:{window};}}
QMenuBar {{background:{window}; border:0; padding:1px 4px; spacing:1px;}}
QMenuBar::item {{background:transparent; border-radius:5px; padding:2px 6px;}}
QMenuBar::item:selected {{background:{hover}; color:{fg};}}
QMenu {{background:{panel}; border:1px solid {shadow}; border-radius:9px; padding:6px;}}
QMenu::item {{padding:7px 26px 7px 12px; border-radius:5px;}}
QMenu::item:selected {{background:{hover}; color:{fg};}}
QMenu::separator {{height:1px; background:{shadow}; margin:5px 7px;}}
QToolBar {{background:{panel}; border:0; spacing:1px; padding:2px 4px;}}
QToolBar::separator {{background:{shadow}; width:1px; margin:3px 2px;}}
QToolButton {{background:transparent; border:1px solid transparent; border-radius:6px; padding:2px 4px; min-height:18px;}}
QToolButton:hover {{background:{hover};}}
QToolButton:pressed, QToolButton:checked {{background:{selected};}}
QToolButton:focus, QPushButton:focus {{border:1px solid {accent};}}
QToolButton#appMenuButton::menu-indicator {{image:none; width:0px;}}
QToolButton#newTabButton {{padding:1px; margin:2px; min-height:18px;}}
QLabel#toolbarLabel {{color:{muted}; padding:0 2px;}}
QLineEdit, QComboBox, QPlainTextEdit, QTextEdit, QSpinBox {{background:{field}; color:{fg}; border:1px solid {shadow}; border-radius:6px; padding:5px 8px; selection-background-color:{accent}; selection-color:{accent_text};}}
QLineEdit#addressBar, QLineEdit#searchBar {{border-radius:8px; padding:3px 8px; min-height:18px;}}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus {{border:1px solid {accent};}}
QComboBox QAbstractItemView, QListWidget, QTreeWidget, QTableWidget {{background:{field}; color:{fg}; border:1px solid {shadow}; selection-background-color:{accent}; selection-color:{accent_text};}}
QHeaderView::section {{background:{panel}; color:{fg}; border:0; padding:6px;}}
QTabWidget::pane {{border:0; background:{panel};}}
QTabBar {{background:{window};}}
QTabBar::tab {{background:transparent; color:{fg}; border:1px solid transparent; border-radius:7px; margin:2px 1px; padding:4px 8px; min-width:75px;}}
QTabBar::tab:selected {{background:{selected}; border-color:{shadow};}}
QTabBar::tab:!selected:hover {{background:{hover};}}
QTabBar::close-button {{image:url("{close}"); width:16px; height:16px; border-radius:4px;}}
QTabBar::close-button:hover {{background:{hover};}}
QPushButton {{background:{panel}; color:{fg}; border:1px solid {shadow}; border-radius:6px; padding:6px 13px;}}
QPushButton:hover {{background:{hover};}}
QPushButton:pressed {{background:{selected};}}
QPushButton:disabled, QMenu::item:disabled, QToolButton:disabled {{color:{disabled};}}
QStatusBar {{background:{panel}; color:{muted}; border:0;}}
QStatusBar::item {{border:0;}}
QStatusBar QLabel {{color:{muted}; border:0; padding:3px 7px;}}
QGroupBox {{border:1px solid {shadow}; border-radius:7px; margin-top:10px;}}
QGroupBox::title {{subcontrol-origin:margin; left:9px; padding:0 2px;}}
QScrollBar:vertical {{background:{window}; width:12px; margin:0;}}
QScrollBar:horizontal {{background:{window}; height:12px; margin:0;}}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{background:{shadow}; border-radius:5px; min-height:25px; min-width:25px;}}
QScrollBar::add-line, QScrollBar::sub-line {{width:0; height:0;}}
QScrollBar::add-page, QScrollBar::sub-page {{background:transparent;}}
QToolTip {{background:{panel}; color:{fg}; border:1px solid {shadow}; padding:4px;}}
"""
