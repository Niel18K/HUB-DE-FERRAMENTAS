"""Tema visual do HUB: escuro elegante, roxo só no item selecionado e nos botões principais.
Mesma direção do protótipo aprovado pelo Nataniel."""

ROXO = "#8b5cf6"
ROXO_ESCURO = "#7c3aed"
ROXO_CLARO = "#c4b5fd"
FUNDO = "#121218"
FUNDO_LATERAL = "#17171f"
CARD = "#1c1c26"
BORDA = "#2a2a38"
TEXTO = "#ececf1"
TEXTO_FRACO = "#9a9aad"
# Campos de escrita: fundo mais claro que o card e borda bem visível,
# para não parecerem "apagados" (feedback do teste no PC).
CAMPO = "#262633"
CAMPO_BORDA = "#4a4a63"
PLACEHOLDER = "#b8b8cc"

QSS = f"""
QMainWindow, QWidget {{ background: {FUNDO}; color: {TEXTO};
    font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }}
/* Sem fundo atras das letras: rotulos e radios/checks transparentes,
   para nao parecer legenda destacada sobre a lateral/cards. */
QLabel, QRadioButton, QCheckBox {{ background: transparent; }}
QFrame#lateral {{ background: {FUNDO_LATERAL}; border-right: 1px solid {BORDA}; }}
QLabel#tituloHub {{ font-size: 20px; font-weight: 700; }}
QLabel#subtituloHub {{ color: {TEXTO_FRACO}; font-size: 11px; }}
QLabel#tituloPagina {{ font-size: 20px; font-weight: 700; }}
QLabel#descricaoPagina {{ color: {TEXTO_FRACO}; }}
QLabel#tituloCard {{ font-size: 13px; font-weight: 700; }}
/* Menu: emojis ficam, mas sem bloco de fundo atras do texto. O item
   selecionado se destaca pela barra roxa a esquerda e pelo texto. */
QPushButton#menu {{ text-align: left; padding: 10px 14px 10px 11px;
    border: none; border-left: 3px solid transparent; border-radius: 0;
    background: transparent; color: {TEXTO}; font-size: 13px; }}
QPushButton#menu:hover {{ background: transparent; color: white; }}
QPushButton#menu:checked {{ background: transparent; color: {ROXO_CLARO};
    font-weight: 700; border-left: 3px solid {ROXO}; }}
QPushButton#menu:disabled {{ color: #5c5c6e; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDA}; border-radius: 12px; }}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background: {CAMPO}; border: 1.5px solid {CAMPO_BORDA}; border-radius: 8px;
    padding: 8px 10px; color: {TEXTO}; selection-background-color: {ROXO_ESCURO};
    selection-color: white; }}
QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
    border: 1.5px solid #62627f; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 2px solid {ROXO}; background: #2b2b3d; }}
QLineEdit:read-only {{ background: #20202c; color: {TEXTO}; }}
QLineEdit::placeholder, QTextEdit::placeholder {{ color: {PLACEHOLDER}; }}
QTableWidget {{
    background: #1a1a26; border: 1.5px solid {CAMPO_BORDA}; border-radius: 8px;
    padding: 4px; color: {TEXTO}; gridline-color: {BORDA};
    selection-background-color: {ROXO_ESCURO}; selection-color: white; }}
QPlainTextEdit#log {{ font-family: Consolas, "Courier New", monospace; font-size: 12px;
    background: #171722; }}
QPushButton {{ background: #262633; border: 1px solid {BORDA}; border-radius: 8px;
    padding: 8px 14px; color: {TEXTO}; }}
QPushButton:hover {{ background: #2e2e3f; }}
QPushButton:disabled {{ color: #5c5c6e; background: #1a1a24; }}
QPushButton#principal {{ background: {ROXO}; border: none; color: white;
    font-weight: 700; font-size: 14px; padding: 12px; }}
QPushButton#principal:hover {{ background: {ROXO_ESCURO}; }}
QPushButton#principal:disabled {{ background: #3a3350; color: #a79fc0; }}
QProgressBar {{ background: #14141c; border: 1px solid {BORDA}; border-radius: 7px;
    height: 14px; text-align: center; color: {TEXTO}; font-size: 11px; }}
QProgressBar::chunk {{ background: {ROXO}; border-radius: 6px; }}
QRadioButton, QCheckBox {{ spacing: 9px; padding: 4px 0; color: {TEXTO}; }}
QRadioButton::indicator {{
    width: 18px; height: 18px; border-radius: 10px;
    border: 2px solid #8a8aa5; background: #262633; }}
QRadioButton::indicator:hover {{ border: 2px solid {ROXO_CLARO}; }}
QRadioButton::indicator:checked {{
    border: 2px solid {ROXO_CLARO};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {ROXO_CLARO}, stop:0.45 {ROXO}, stop:0.55 #262633, stop:1 #262633); }}
QRadioButton:checked {{ color: white; font-weight: 700; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 5px;
    border: 2px solid #8a8aa5; background: #262633; }}
QCheckBox::indicator:hover {{ border: 2px solid {ROXO_CLARO}; }}
QCheckBox::indicator:checked {{
    border: 2px solid {ROXO_CLARO}; background: {ROXO}; }}
QCheckBox:checked {{ color: white; font-weight: 700; }}
QHeaderView::section {{ background: #262633; color: {TEXTO}; border: none;
    padding: 7px; font-weight: 700; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #333344; border-radius: 5px; }}
QMessageBox {{ background: {CARD}; }}
QMessageBox QLabel {{ color: {TEXTO}; }}
"""
