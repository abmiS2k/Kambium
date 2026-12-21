BASE = """
QWidget { color:@{ink}; font-size:@{body_size}px; selection-background-color:@{accent}; selection-color:white }
QMainWindow,QWidget#form,QWidget#left,QWidget#reader,QStatusBar {background:@{canvas}}
QWidget#top {background:#faf4e6; border-bottom:1px solid #dedacc}
QLabel#word {font-family:"Georgia","Times New Roman","Liberation Serif"; font-size:34px; font-weight:500; color:#093820}
QLabel#heading {font-family:"Georgia","Times New Roman","Liberation Serif"; font-size:26px; color:#123f2b}
QLabel#meta,QLabel#source {color:@{muted}; font-size:12px}
QLabel#filename {font-size:15px; font-weight:600}
QPushButton,QLineEdit,QComboBox,QSpinBox,QPlainTextEdit {background:@{canvas}; border:1px solid @{line}; border-radius:7px; padding:7px 10px}
QPushButton {font-weight:500; min-height:16px}
QPushButton:hover,QPushButton#flat:hover {background:#edf3eb;border-color:#9fb9a6}
QPushButton:pressed {background:#d6e7da}
QPushButton#flat {background:transparent;border:1px solid transparent}
QPushButton#primary,QPushButton:checked {background:@{accent};color:@{paper};border-color:@{accent}}
QPushButton#primary:hover,QPushButton:checked:hover {background:#206342}
QPushButton:disabled {color:#8d978f}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus {border-color:#589472}
QPushButton::menu-indicator {image:none;width:0}
QPushButton#primary,QPushButton#search,QLineEdit#query {padding:10px 15px; font-size:14px}
QLineEdit#query {background:@{paper}; padding-left:9px}
QComboBox::drop-down {border:0; width:21px}
QScrollBar:vertical {width:10px;background:#edf0ea}
QScrollBar::handle:vertical {background:#b3c3b6;border-radius:4px;min-height:28px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QListWidget#files {background:transparent; outline:0; border:none}
QSplitter::handle {background:#dfe2d9}
QScrollArea#canvas {border:none;border-top:1px solid #d7dcd4;background:#e8ebe5}
QScrollArea#canvas > QWidget > QWidget {background:#e8ebe5}
QStatusBar {border-top:1px solid #e1e4db;color:#50675b}
QStatusBar::item {border:0}
QCheckBox {spacing:6px}
QProgressBar {border:0;background:#e4ebe3;max-height:7px;border-radius:3px}
QProgressBar::chunk {background:#157047;border-radius:3px}
QWidget#form {background:@{canvas}}
QWidget#form QListWidget::item {padding:8px}
QWidget#form QPushButton#primary:disabled {background:#dee6df;color:#53695a;border-color:#d2dbd0}
QWidget#form QPushButton#danger {background:#963d2c;color:@{paper};border:1px solid #963d2c}
QWidget#form QPushButton#danger:disabled {background:#efece6;color:#867b72;border-color:#ded9d0}
QToolTip {background:#153e2b;color:@{paper};padding:4px}


QWidget#rail{background:qlineargradient(x1:0,y1:0,x2:0.8,y2:1,stop:0 @{rail},stop:1 @{rail_end})}
#rail QLabel{color:#fff9e9;background:transparent}
#rail QLabel#brand{font: bold 27px @{heading};color:#fff8e6}
#rail QLabel#caption{font-size:11px;letter-spacing:1.5px;color:#a2beaf;font-weight:600;padding:12px 9px 3px}
#rail QPushButton{color:#e3eee7;text-align:left;background:transparent;border:0;padding:10px 13px;font-size:14px}
#rail QPushButton:checked{background:@{paper}; background:rgba(255,255,255,30);font-weight:600;color:white}
#rail QPushButton:hover{background:rgba(255,255,255,20)}
#rail QListWidget{background:transparent;border:0;outline:0;color:#ddebde;font-size:14px}
#rail QListWidget::item{border-radius:7px;padding:8px 12px}
#rail QListWidget::item:hover,#rail QListWidget::item:selected{background:rgba(255,255,255,26);color:white}
#rail QScrollBar:vertical{background:transparent;width:5px}
#rail QScrollBar::handle:vertical{background:#719785}
QLabel#pageTitle{font:bold 32px @{heading};color:@{ink}}
QLabel#subTitle{font:bold 22px @{heading};color:@{ink}}
QLabel#subtitle{font-size:14px;font-weight:600;color:@{ink}}
QLabel#muted{color:@{muted};font-size:@{body_size}px}
QWidget#desk{background:@{canvas}}
QWidget#left,QWidget#reader{background:white}
QFrame#card{background:@{paper};border:1px solid @{line};border-radius:@{radius}px}
QLabel#tile{background:#edf4ed;border-radius:11px}
QPushButton#tab{background:transparent;border:none;border-radius:0;color:#67776e;padding:10px 6px;border-bottom:2px solid #e4e9e4}
QPushButton#tab:checked{color:@{accent};border-bottom:2px solid @{accent};font-weight:650}
QPushButton#tab:hover{background:#f1f6f1}
QPushButton#tab:disabled{color:#909991}
QLineEdit#query{font-size:16px;border:1px solid #afc1b5;background:#fafbf9;padding:8px 11px;border-radius:@{radius}px}
QLineEdit#query:focus{border-color:#367155}
QFrame#filters{background:#fbfcfa;border:1px solid #d7e2d9;border-radius:@{radius}px}
#filters QPushButton{text-align:left;padding:7px 10px;background:transparent;border:none}
#filters QPushButton:checked,#filters QPushButton:hover{color:#164e34;background:#e3efe5}
QPushButton#plain{background:transparent;color:#40544a;border:0;padding:6px;border-radius:6px}
QPushButton#plain:hover{background:#edf3ec}
QPushButton#plain:disabled{color:#939b95}
QPushButton#plain:checked{background:@{tint};color:@{accent}}
QWidget#toolbar{background:#f8faf8;border-top:1px solid #e6eae5;border-bottom:1px solid #dde2db}
QScrollArea#canvas{background:#e9ebe8}
QScrollArea#desk{border:0}
QScrollArea#calculation{background:transparent;border:none}
QComboBox{background:@{paper};border-radius:8px;padding:7px 26px 7px 10px}
#guide QLabel#kicker{color:#48735c;font-size:11px;letter-spacing:1.7px;font-weight:600}
#guide QLabel#body{color:#536258;font-size:15px}
#guide QLabel#guideTitle{font:bold 28px @{heading}}
QStatusBar{background:#f8faf7}


QLabel#flowStep,QLabel#activeStep{font-size:14px;padding:9px 0 12px;color:@{muted};border-bottom:2px solid @{line}}
QLabel#activeStep{color:@{accent};border-color:@{accent};font-weight:600}
QFrame#option,QFrame#chosen{background:@{paper};border-radius:13px;border:1px solid @{line}}
QFrame#option:hover{border-color:#6b9982}
QFrame#chosen{background:@{tint};border-color:#4e896c}
QPushButton#scopeChoice{min-width:205px;font-size:15px;font-weight:600;text-align:left;padding:18px 12px;background:transparent;border:0}
QPushButton#method{background:@{paper};color:#50665a;padding:11px}
QPushButton#method:checked{background:@{tint};border:1px solid #428266;color:#164832;font-weight:600}
QCheckBox#job{font-size:15px;font-weight:600;spacing:10px}
QPushButton#primary:disabled{background:#e3ebe5;color:#68766d;border-color:#e3ebe5}
QLabel#eyebrow{color:#557664;font-weight:600;letter-spacing:1px;font-size:11px}
QListWidget#records{background:@{paper};border:1px solid @{line};border-radius:@{radius}px;padding:8px;outline:0}
QListWidget#records::item{border-radius:7px;padding:12px 14px;font-size:14px}
QListWidget#records::item:hover{background:#f3f7f3}
QListWidget#records::item:selected{background:@{tint};color:#123e2c;font-weight:600}
QPlainTextEdit#review{border:0;background:#f5f7f3;padding:9px}
QWidget#form{background:@{canvas}}
QWidget#form QLineEdit,QWidget#form QPlainTextEdit{background:@{paper};padding:10px;border:1px solid #d6e0d8}
QWidget#form QTableView,QWidget#form QTreeWidget{background:@{paper};border:1px solid #dae4dc;border-radius:9px}
QWidget#form QHeaderView::section{background:#eef4ee;padding:9px;border:0}


QPushButton#scopeChoice:checked,QPushButton#scopeChoice:checked:hover{color:@{accent};background:transparent;border:none}
QPushButton#scopeChoice:disabled{color:#829288}
QPushButton#method:checked:hover{background:#d9ebdd;color:#114631}
QLabel#flowStep,QLabel#activeStep{border:0;border-bottom:2px solid @{line}}
QLabel#activeStep{border-bottom:2px solid @{accent}}
QFrame#form QLabel#formError{color:@{warning};border-left:3px solid @{warning};padding:5px 10px}
QFrame#form QPushButton[footer="true"] {min-height:20px;padding:9px 15px;font-size:14px}
QFrame#form QComboBox,QFrame#form QSpinBox#portInput {min-height:21px;padding:9px 10px}
QLabel#flowTitle{font-size:15px;color:#213d31;font-weight:600}
"""

COMPONENTS = """
QScrollArea#route,QScrollArea#route > QWidget > QWidget {background:@{canvas};border:none}
QFrame#form,QFrame#guide {background:@{paper};border-radius:@{radius}px;border:1px solid @{line}}
QFrame#form QLabel {background:transparent}
QFrame#form QLineEdit,QFrame#form QComboBox {min-height:21px}
QFrame#form QSpinBox#portInput {background:@{paper};border:1px solid #d6e0d8;border-radius:7px;padding:8px 10px}
QFrame#form QSpinBox#portInput:focus {border-color:@{accent}}
QFrame#selection {background:@{paper};border:1px solid @{line};border-radius:@{radius}px}
QListView#options {outline:none;border:0;background:@{paper}}
QListView#options::item {border-radius:6px;padding:9px 12px;min-height:18px}
QListView#options::item:hover {background:#f2f6f1}
QListView#options::item:selected {background:@{tint};color:@{accent};font-weight:600}
QTreeWidget#folders,QTableView,QTreeView#places {background:@{paper};border:1px solid @{line};border-radius:@{radius}px;outline:none;alternate-background-color:#f7f9f6;selection-background-color:@{tint};selection-color:@{accent}}
QTreeWidget#folders {padding:6px}
QTreeWidget#folders::item,QTreeView#places::item{height:36px;border:0;padding:0 4px}
QTreeWidget#folders::item:hover,QTreeView#places::item:hover,QTableView::item:hover{background:#f2f6f1}
QTreeWidget#folders::item:selected,QTreeView#places::item:selected,QTableView::item:selected{background:@{tint};color:@{accent}}
QTableView::item {padding:0 9px;border:0;border-bottom:1px solid #eff2ee}
QHeaderView::section {padding:11px 9px;border:0;border-bottom:1px solid @{line};background:#f1f5ef;color:@{muted};font-weight:600;font-size:12px}
QPushButton#segment {background:@{paper};border:1px solid @{line};padding:8px 10px;border-radius:7px;color:@{muted}}
QPushButton#segment:hover {background:#f2f6f1}
QPushButton#segment:checked {background:@{tint};color:@{accent};border-color:#b5d1be}
QPushButton#segment:disabled {color:#89928a}
QComboBox:focus,QLineEdit:focus,QPlainTextEdit:focus {border:1px solid #629779}
QComboBox::down-arrow{image:none}
QPushButton#danger {color:#963d2c}
QPushButton#danger:disabled {color:#aca8a2}
"""
