"""Tela do Wikiloc no HUB. Mesmos campos do programa original:
links (um por linha ou mensagens do WhatsApp), pasta de destino, data, município,
PEP e opção de começar a contagem em 000. A lógica fica em ferramentas/wikiloc.py."""

import os
import queue
import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ferramentas import wikiloc
from hub.widgets import CaixaLog, Trabalhador, cabecalho, card


class PaginaWikiloc(QWidget):
    def __init__(self):
        super().__init__()
        self.trabalhador = None
        self.fila_log = queue.Queue()
        self._stdout_original = sys.stdout
        self._stderr_original = sys.stderr

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho(
            "Wikiloc",
            "Baixa as fotos dos pontos de interesse da rota e carimba data, "
            "coordenadas, município e PEP no canto inferior direito de cada imagem.",
        ))

        # --- links ---
        frame, dentro = card("Links das trilhas do Wikiloc")
        dentro.addWidget(QLabel("Um por linha; pode colar mensagens do WhatsApp:"))
        self.txt_urls = QTextEdit()
        self.txt_urls.setPlaceholderText("Cole aqui o(s) link(s) da(s) trilha(s)...")
        self.txt_urls.setFixedHeight(90)
        dentro.addWidget(self.txt_urls)
        layout.addWidget(frame)

        # --- destino + carimbo ---
        frame, dentro = card("Destino e carimbo da imagem")
        linha = QHBoxLayout()
        self.campo_pasta = QLineEdit(os.path.join(os.path.expanduser("~"), "Downloads", "WIKILOC"))
        self.campo_pasta.setReadOnly(True)
        btn_pasta = QPushButton("Procurar...")
        btn_pasta.clicked.connect(self._escolher_pasta)
        linha.addWidget(QLabel("Pasta para salvar as fotos:"))
        linha.addWidget(self.campo_pasta, 1)
        linha.addWidget(btn_pasta)
        dentro.addLayout(linha)

        linha = QHBoxLayout()
        self.campo_data = QLineEdit(datetime.now().strftime("%d/%m/%Y"))
        self.campo_municipio = QLineEdit()
        self.campo_pep = QLineEdit()
        for rotulo, campo in (("Data da realização (DD/MM/AAAA):", self.campo_data),
                              ("Município / Local:", self.campo_municipio),
                              ("PEP (opcional):", self.campo_pep)):
            coluna = QVBoxLayout()
            coluna.addWidget(QLabel(rotulo))
            coluna.addWidget(campo)
            linha.addLayout(coluna, 1)
        dentro.addLayout(linha)

        self.chk_zero = QCheckBox("Começar a contagem dos arquivos em 000 (padrão é 001)")
        dentro.addWidget(self.chk_zero)
        layout.addWidget(frame)

        # --- executar ---
        self.btn_iniciar = QPushButton("INICIAR DOWNLOAD")
        self.btn_iniciar.setObjectName("principal")
        self.btn_iniciar.clicked.connect(self._iniciar)
        layout.addWidget(self.btn_iniciar)

        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        self.barra.setFormat("Pronto")
        layout.addWidget(self.barra)

        frame, dentro = card("Log do processo")
        self.log = CaixaLog("> Sistema pronto. Cole os links e clique em INICIAR DOWNLOAD.")
        dentro.addWidget(self.log)
        layout.addWidget(frame, 1)

        # Navegador local (pasta "Navegador" ao lado do programa), como no original
        navegador_local = wikiloc.configurar_navegador_local()
        if navegador_local:
            self.log.acrescentar(f"🌐 Usando os navegadores da pasta: {navegador_local}")

        # Todo print() da lógica cai na fila e é despejado no log pela janela
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._despejar_fila)
        self.timer.start(100)

    # ------------------------------------------------------------------ ações
    def _escolher_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta para salvar as fotos",
                                                 self.campo_pasta.text())
        if pasta:
            self.campo_pasta.setText(pasta)

    def _despejar_fila(self):
        try:
            while True:
                self.log.acrescentar(self.fila_log.get_nowait())
        except queue.Empty:
            pass

    def _iniciar(self):
        urls = wikiloc.extrair_urls_wikiloc(self.txt_urls.toPlainText())
        if not urls:
            QMessageBox.warning(self, "Atenção",
                                "Insira o link de pelo menos uma trilha do Wikiloc.")
            return
        self.txt_urls.setPlainText("\n".join(urls))
        self.btn_iniciar.setEnabled(False)
        self.btn_iniciar.setText(f"PROCESSANDO {len(urls)} TRILHA(S)... ACOMPANHE O LOG ABAIXO")
        self.barra.setRange(0, 0)  # indeterminada: o total de fotos só aparece no caminho
        self.barra.setFormat("Processando...")

        pasta = self.campo_pasta.text()
        iniciar_zero = self.chk_zero.isChecked()
        data, municipio, pep = (self.campo_data.text(), self.campo_municipio.text(),
                                self.campo_pep.text())

        def trabalho(_trabalhador):
            # print() da lógica -> caixa de log desta janela (igual ao original)
            sys.stdout = wikiloc.RedirecionadorLog(self.fila_log, sys.__stdout__)
            sys.stderr = wikiloc.RedirecionadorLog(self.fila_log, sys.__stderr__)
            try:
                return wikiloc.processar_lista(urls, pasta, iniciar_zero, data, municipio, pep)
            finally:
                sys.stdout = self._stdout_original
                sys.stderr = self._stderr_original

        self.trabalhador = Trabalhador(trabalho)
        self.trabalhador.terminou.connect(self._terminou, Qt.QueuedConnection)
        self.trabalhador.falhou.connect(self._falhou, Qt.QueuedConnection)
        self.trabalhador.iniciar()

    def _restaurar_botao(self):
        self.btn_iniciar.setEnabled(True)
        self.btn_iniciar.setText("INICIAR DOWNLOAD")
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        self.barra.setFormat("Pronto")

    def _terminou(self, resultados):
        self._despejar_fila()
        self._restaurar_botao()
        QMessageBox.information(self, "Sucesso", wikiloc.montar_mensagem_final(resultados))

    def _falhou(self, erro):
        self._despejar_fila()
        self._restaurar_botao()
        ultima = erro.strip().splitlines()[-1] if erro.strip() else erro
        self.log.acrescentar(f"❌ Erro inesperado: {ultima}")
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Critical)
        caixa.setWindowTitle("Erro no processamento")
        caixa.setText("O processo parou com erro, mas o programa continua aberto.\n"
                      "O detalhe completo ficou no log da tela.")
        caixa.setDetailedText(erro)
        caixa.exec()
