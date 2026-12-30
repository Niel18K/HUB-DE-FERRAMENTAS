"""Configurações lembradas entre aberturas do HUB Técnico.

Guardadas em hub_config.json ao lado do executável (empacotado) ou na
raiz do projeto (rodando pelo .py) — nunca dentro do pacote temporário
do PyInstaller (_MEIPASS), que some ao fechar o programa.
"""

import json
import os
import sys


def pasta_programa():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ARQUIVO_CONFIG = os.path.join(pasta_programa(), "hub_config.json")


def carregar():
    """Lê o hub_config.json; qualquer problema devolve dicionário vazio."""
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as arq:
            dados = json.load(arq)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar(dados):
    """Grava o hub_config.json sem derrubar o programa se não der."""
    try:
        with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as arq:
            json.dump(dados, arq, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False
