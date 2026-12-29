"""Tema visual do HUB: escuro elegante, roxo só no item selecionado e nos botões principais.
Mesma direção do protótipo aprovado pelo Nataniel."""

ROXO = "#8b5cf6"
ROXO_ESCURO = "#7c3aed"
FUNDO = "#121218"
FUNDO_LATERAL = "#17171f"
CARD = "#1c1c26"
BORDA = "#2a2a38"
TEXTO = "#ececf1"
TEXTO_FRACO = "#9a9aad"

QSS = f"""
QMainWindow, QWidget {{ background: {FUNDO}; color: {TEXTO};
    font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }}
QFrame#lateral {{ background: {FUNDO_LATERAL}; border-right: 1px solid {BORDA}; }}
QLabel#tituloHub {{ font-size: 20px; font-weight: 700; }}
QLabel#subtituloHub {{ color: {TEXTO_FRACO}; font-size: 11px; }}
QLabel#tituloPagina {{ font-size: 20px; font-weight: 700; }}
QLabel#descricaoPagina {{ color: {TEXTO_FRACO}; }}
QLabel#tituloCard {{ font-size: 13px; font-weight: 700; }}
QPushButton#menu {{ text-align: left; padding: 10px 14px; border: none;
    border-radius: 8px; background: transparent; color: {TEXTO}; font-size: 13px; }}
QPushButton#menu:hover {{ background: #22222e; }}
QPushButton#menu:checked {{ background: {ROXO}; color: white; font-weight: 700; }}
QPushButton#menu:disabled {{ color: #5c5c6e; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDA}; border-radius: 12px; }}
QLineEdit, QTextEdit, QPlainTextEdit, QTableWidget {{
    background: #14141c; border: 1px solid {BORDA}; border-radius: 8px;
    padding: 7px 9px; color: {TEXTO}; selection-background-color: {ROXO_ESCURO}; }}
QLineEdit:focus, QTextEdit:focus {{ border: 1px solid {ROXO}; }}
QPlainTextEdit#log {{ font-family: Consolas, "Courier New", monospace; font-size: 12px; }}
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
QRadioButton, QCheckBox {{ spacing: 8px; padding: 3px 0; }}
QHeaderView::section {{ background: #22222e; color: {TEXTO_FRACO}; border: none;
    padding: 6px; font-weight: 700; }}
QTableWidget {{ gridline-color: {BORDA}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #333344; border-radius: 5px; }}
"""
