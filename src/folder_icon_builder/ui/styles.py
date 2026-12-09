APP_STYLE = """
QWidget {
    background: #1a2332;
    color: #e8eef7;
    font-family: "Segoe UI", "IBM Plex Sans", "DejaVu Sans", sans-serif;
    font-size: 13px;
}
QMainWindow, QDialog {
    background: #141c28;
}
QLabel#Brand {
    font-family: "Segoe UI Semibold", "IBM Plex Sans", sans-serif;
    font-size: 22px;
    color: #f4f7fb;
    letter-spacing: 0.5px;
}
QLabel#Subtitle {
    color: #93a4b8;
    font-size: 12px;
}
QListWidget, QTreeWidget, QPlainTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: #0f1621;
    border: 1px solid #2b3a4f;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #0f766e;
}
QListWidget::item:selected, QTreeWidget::item:selected {
    background: #0f766e;
    color: white;
}
QPushButton {
    background: #243447;
    border: 1px solid #35506c;
    border-radius: 6px;
    padding: 6px 12px;
}
QPushButton:hover {
    background: #2d4058;
}
QPushButton:pressed {
    background: #1b2a3c;
}
QPushButton#Primary {
    background: #0d9488;
    border: 1px solid #0f766e;
    color: white;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background: #14b8a6;
}
QPushButton#Danger {
    background: #7f1d1d;
    border: 1px solid #991b1b;
}
QTabWidget::pane {
    border: 1px solid #2b3a4f;
    border-radius: 8px;
    top: -1px;
    background: #182232;
}
QTabBar::tab {
    background: #121a26;
    border: 1px solid #2b3a4f;
    padding: 7px 14px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background: #182232;
    border-bottom-color: #182232;
    color: #5eead4;
}
QGroupBox {
    border: 1px solid #2b3a4f;
    border-radius: 8px;
    margin-top: 12px;
    padding: 10px 8px 8px 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #93a4b8;
}
QCheckBox, QRadioButton {
    spacing: 8px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #2b3a4f;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 14px;
    margin: -5px 0;
    background: #14b8a6;
    border-radius: 7px;
}
QStatusBar {
    background: #0f1621;
    color: #93a4b8;
}
QSplitter::handle {
    background: #2b3a4f;
}
"""
