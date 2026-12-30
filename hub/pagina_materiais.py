"""Tela de Materiais no HUB: programação e fechamento a partir da planilha
de aderência da obra (aba CONSOLIDADO). A lógica fica em
ferramentas/materiais.py (a mesma do programa isolado de teste)."""

import os
import sys
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ferramentas import materiais
from hub import configuracoes
from hub.widgets import CaixaLog, Trabalhador, cabecalho, card

# Campos do cabeçalho que se repetem de obra para obra e são lembrados.
CAMPOS_LEMBRADOS = ("municipio", "setor", "encarregado", "solicitante")

FILTRO_PLANILHA = "Planilhas do Excel (*.xlsx *.xlsm)"


def _abrir_pasta(caminho_arquivo):
    pasta = os.path.dirname(os.path.abspath(caminho_arquivo))
    try:
        if sys.platform.startswith("win"):
            os.startfile(pasta)  # noqa: S606 - abrir pasta no Explorer
        elif sys.platform == "darwin":
            os.system(f'open "{pasta}"')
        else:
            os.system(f'xdg-open "{pasta}" >/dev/null 2>&1 &')
    except Exception:
        pass


class PaginaMateriais(QWidget):
    def __init__(self):
        super().__init__()
        self.entrada = None
        self.trabalhador = None
        self.ultima_saida = ""
        self.config = configuracoes.carregar()
        # Arrastar e soltar a planilha de aderência direto na aba.
        self.setAcceptDrops(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho(
            "Materiais",
            "A partir da planilha de aderência da obra: gera a requisição "
            "(programação) ou a lista de baixa/estorno (fechamento), "
            "separando críticos de miscelânea.",
        ))

        # --- planilha de entrada ---
        frame, dentro = card("1. Planilha de entrada (aderência)")
        linha = QHBoxLayout()
        self.campo_entrada = QLineEdit()
        self.campo_entrada.setReadOnly(True)
        self.campo_entrada.setPlaceholderText("Selecione ou arraste a planilha de aderência da obra…")
        btn_entrada = QPushButton("📄 Selecionar entrada")
        btn_entrada.clicked.connect(self._selecionar_entrada)
        linha.addWidget(self.campo_entrada, 1)
        linha.addWidget(btn_entrada)
        dentro.addLayout(linha)
        self.lbl_resumo = QLabel("Nenhuma planilha carregada ainda.")
        self.lbl_resumo.setWordWrap(True)
        dentro.addWidget(self.lbl_resumo)
        layout.addWidget(frame)

        # --- modo ---
        frame, dentro = card("2. O que gerar")
        # Fechamento e o uso principal: vem primeiro e ja marcado.
        self.radio_fechamento = QRadioButton(
            "🧾 FECHAMENTO — baixa/estorno (obrigatórios .M/.S/.D e críticos)")
        self.radio_fechamento.setChecked(True)
        self.radio_programacao = QRadioButton(
            "📋 PROGRAMAÇÃO — requisição de materiais (sem .D)")
        self.radio_programacao.toggled.connect(self._modo_mudou)
        dentro.addWidget(self.radio_fechamento)
        dentro.addWidget(self.radio_programacao)
        self.lbl_previa = QLabel("")
        self.lbl_previa.setWordWrap(True)
        dentro.addWidget(self.lbl_previa)
        layout.addWidget(frame)

        # --- modelo da requisição (só programação) ---
        self.frame_modelo, dentro = card("3. Modelo da requisição (só na programação)")
        linha = QHBoxLayout()
        self.campo_modelo = QLineEdit()
        self.campo_modelo.setReadOnly(True)
        self.campo_modelo.setPlaceholderText(
            "Planilha modelo com as abas REQUISIÇÃO, ENVIO e Banco de Dados…")
        btn_modelo = QPushButton("📄 Selecionar modelo")
        btn_modelo.clicked.connect(self._selecionar_modelo)
        modelo_lembrado = self.config.get("modelo_requisicao", "")
        if modelo_lembrado and os.path.isfile(modelo_lembrado):
            self.campo_modelo.setText(modelo_lembrado)
        linha.addWidget(self.campo_modelo, 1)
        linha.addWidget(btn_modelo)
        dentro.addLayout(linha)
        layout.addWidget(self.frame_modelo)

        # --- reservas por máscara ---
        frame, dentro = card("4. Reservas por máscara do PEP")
        formulario = QFormLayout()
        formulario.setSpacing(8)
        self.campos_reserva = {}
        for mascara in ("I", "M", "S", "D"):
            campo = QLineEdit()
            campo.setPlaceholderText(f"Reserva do {materiais.MASCARAS[mascara]}")
            self.campos_reserva[mascara] = campo
            formulario.addRow(materiais.MASCARAS[mascara] + ":", campo)
        dentro.addLayout(formulario)
        layout.addWidget(frame)

        # --- cabeçalho da requisição (só programação) ---
        self.frame_cabecalho, dentro = card("5. Cabeçalho da requisição (só na programação)")
        formulario = QFormLayout()
        formulario.setSpacing(8)
        self.campos_cabecalho = {}
        for chave, rotulo, dica in (
            ("projeto", "Projeto (OS/OC/PROJETO):", ""),
            ("descricao", "Descrição do projeto:", ""),
            ("municipio", "Município:", ""),
            ("setor", "Setor executor:", ""),
            ("data_retirada", "Data de retirada:", "DD/MM/AAAA"),
            ("encarregado", "Encarregado da equipe:", ""),
            ("solicitante", "Solicitante:", ""),
        ):
            campo = QLineEdit()
            if dica:
                campo.setPlaceholderText(dica)
            if chave in CAMPOS_LEMBRADOS:
                campo.setText(str(self.config.get(f"cabecalho_{chave}", "") or ""))
            self.campos_cabecalho[chave] = campo
            formulario.addRow(rotulo, campo)
        dentro.addLayout(formulario)
        layout.addWidget(self.frame_cabecalho)

        # --- críticos extras ---
        frame, dentro = card("6. Códigos críticos extras (além de UC, da lista padrão, ELO, PINO e CRUZETA)")
        self.texto_criticos = QPlainTextEdit()
        self.texto_criticos.setPlainText(materiais.carregar_criticos())
        self.texto_criticos.setMaximumHeight(110)
        self.texto_criticos.textChanged.connect(self._criticos_mudaram)
        dentro.addWidget(self.texto_criticos)
        linha = QHBoxLayout()
        btn_salvar = QPushButton("💾 Salvar críticos")
        btn_salvar.clicked.connect(self._salvar_criticos)
        linha.addWidget(btn_salvar)
        linha.addStretch(1)
        dentro.addLayout(linha)
        layout.addWidget(frame)

        # --- executar ---
        self.lbl_status = QLabel("Pronto para trabalhar.")
        layout.addWidget(self.lbl_status)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        layout.addWidget(self.barra)

        self.btn_gerar = QPushButton("🚀 GERAR PLANILHA")
        self.btn_gerar.setObjectName("principal")
        self.btn_gerar.clicked.connect(self._gerar)
        layout.addWidget(self.btn_gerar)

        self.btn_abrir_pasta = QPushButton("📂 Abrir pasta da última planilha gerada")
        self.btn_abrir_pasta.setEnabled(False)
        self.btn_abrir_pasta.clicked.connect(self._abrir_ultima_pasta)
        layout.addWidget(self.btn_abrir_pasta)

        frame, dentro = card("Log do processo")
        self.log = CaixaLog("> Selecione a planilha de aderência para começar.")
        dentro.addWidget(self.log)
        layout.addWidget(frame, 1)

        self._modo_mudou()

    # ------------------------------------------------------------------ modo
    def _modo(self):
        return "programacao" if self.radio_programacao.isChecked() else "fechamento"

    def _modo_mudou(self):
        programacao = self._modo() == "programacao"
        self.frame_modelo.setVisible(programacao)
        self.frame_cabecalho.setVisible(programacao)
        self._atualizar_reservas()
        self._atualizar_previa()

    def _criticos_mudaram(self):
        # Críticos extras mudam a movimentação do .I no fechamento.
        self._atualizar_reservas()
        self._atualizar_previa()

    def _mascaras_com_movimentacao(self):
        criticos = materiais.ler_criticos_texto(self.texto_criticos.toPlainText())
        return materiais.mascaras_com_movimentacao(
            self.entrada, self._modo(), criticos)

    def _atualizar_reservas(self):
        """Reserva só libera na máscara com movimentação nesta obra/modo.

        As demais ficam VISÍVEIS, mas bloqueadas (cinzentas), para a
        pessoa enxergar todas as máscaras sem preencher o que não usa.
        O .D continua bloqueado na programação (exclusivo do fechamento).
        """
        com_movimento = self._mascaras_com_movimentacao()
        for mascara, campo in self.campos_reserva.items():
            liberada = mascara in com_movimento
            campo.setEnabled(liberada)
            if liberada:
                campo.setToolTip("Esta máscara tem material para movimentar.")
            elif not self.entrada:
                campo.setToolTip("Selecione a planilha de entrada primeiro.")
            elif self._modo() == "programacao" and mascara == "D":
                campo.setToolTip(".D (sucata) nunca entra na programação.")
            else:
                campo.setToolTip("Sem movimentação nesta máscara nesta obra.")

    def _atualizar_previa(self):
        if not self.entrada:
            self.lbl_previa.setText("")
            return
        try:
            if self._modo() == "programacao":
                itens, excluidos_d = materiais.itens_programacao(self.entrada)
                por_mascara = Counter(i["mascara"] or "?" for i in itens)
                detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                     for m in ("I", "M", "S") if por_mascara.get(m))
                texto = f"Prévia: {len(itens)} materiais a requisitar ({detalhe})."
                if excluidos_d:
                    texto += f" {excluidos_d} do .D ficam de fora (só no fechamento)."
            else:
                criticos = materiais.ler_criticos_texto(
                    self.texto_criticos.toPlainText())
                itens, _avisos = materiais.itens_fechamento(self.entrada, criticos)
                por_operacao = Counter(i["operacao"] for i in itens)
                por_classe = Counter(i["classificacao"] for i in itens)
                por_mascara = Counter(i["mascara"] or "?" for i in itens)
                detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                     for m in ("I", "M", "S", "D") if por_mascara.get(m))
                texto = (
                    f"Prévia: {len(itens)} linhas ({detalhe}) — "
                    f"BAIXA {por_operacao.get('BAIXA', 0)}, "
                    f"ESTORNO {por_operacao.get('ESTORNO', 0)}; "
                    f"CRÍTICO {por_classe.get('CRÍTICO', 0)}, "
                    f"MISCELÂNEA {por_classe.get('MISCELÂNEA', 0)}."
                )
            self.lbl_previa.setText(texto)
        except Exception:
            self.lbl_previa.setText("")

    # --------------------------------------------------------------- seleção
    def _selecionar_entrada(self):
        pasta = self.config.get("pasta_entrada", "")
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar a planilha de aderência",
            pasta if os.path.isdir(pasta) else "", FILTRO_PLANILHA)
        if caminho:
            self._carregar_entrada(caminho)

    def _carregar_entrada(self, caminho):
        try:
            self.entrada = materiais.carregar_entrada(caminho)
        except materiais.ErroMateriais as erro:
            QMessageBox.warning(self, "Planilha de entrada", str(erro))
            return
        self.config["pasta_entrada"] = os.path.dirname(os.path.abspath(caminho))
        configuracoes.salvar(self.config)
        self.campo_entrada.setText(caminho)
        resumo = materiais.resumo_entrada(self.entrada)
        self.lbl_resumo.setText(resumo)
        self.log.acrescentar(f"Entrada carregada: {os.path.basename(caminho)}\n{resumo}")

        # Pré-preenche projeto/descrição com o que veio da aderência.
        itens = self.entrada["itens"]
        projeto = Counter(i["pep3"] for i in itens if i["pep3"]).most_common(1)
        if projeto and not self.campos_cabecalho["projeto"].text().strip():
            self.campos_cabecalho["projeto"].setText(projeto[0][0])
        descricao = Counter(i["descricao_projeto"] for i in itens
                            if i["descricao_projeto"]).most_common(1)
        if descricao and not self.campos_cabecalho["descricao"].text().strip():
            self.campos_cabecalho["descricao"].setText(descricao[0][0])
        self._atualizar_reservas()
        self._atualizar_previa()

    # Arrastar e soltar: aceita .xlsx/.xlsm solto em qualquer ponto da aba.
    def dragEnterEvent(self, evento):
        urls = evento.mimeData().urls() if evento.mimeData() else []
        if any(u.toLocalFile().lower().endswith((".xlsx", ".xlsm")) for u in urls):
            evento.acceptProposedAction()
        else:
            evento.ignore()

    def dropEvent(self, evento):
        for url in evento.mimeData().urls():
            caminho = url.toLocalFile()
            if caminho.lower().endswith((".xlsx", ".xlsm")):
                self._carregar_entrada(caminho)
                evento.acceptProposedAction()
                return
        evento.ignore()

    def _selecionar_modelo(self):
        pasta = os.path.dirname(self.campo_modelo.text().strip())
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar o modelo da requisição",
            pasta if os.path.isdir(pasta) else "", FILTRO_PLANILHA)
        if caminho:
            self.campo_modelo.setText(caminho)
            self.config["modelo_requisicao"] = caminho
            configuracoes.salvar(self.config)

    def _salvar_criticos(self):
        try:
            materiais.salvar_criticos(self.texto_criticos.toPlainText())
        except OSError as erro:
            QMessageBox.warning(self, "Críticos", f"Não consegui salvar:\n{erro}")
            return
        self.log.acrescentar(f"Críticos salvos em {materiais.ARQUIVO_CRITICOS}")
        self._atualizar_previa()

    # ------------------------------------------------------------- geração
    def _texto_previa_confirmacao(self, modo, criticos):
        """Resumo do que vai ser gerado, para confirmar antes de salvar."""
        if modo == "programacao":
            itens, excluidos_d = materiais.itens_programacao(self.entrada)
            por_mascara = Counter(i["mascara"] or "?" for i in itens)
            detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                 for m in ("I", "M", "S") if por_mascara.get(m))
            texto = (f"Requisição com {len(itens)} materiais ({detalhe}), "
                     "quantidades exatas da QTD_REQUISITAR.")
            if excluidos_d:
                texto += (f"\n{excluidos_d} materiais do .D ficam de fora "
                          "(exclusivo do fechamento).")
            return texto, itens
        itens, avisos = materiais.itens_fechamento(self.entrada, criticos)
        por_mascara = Counter(i["mascara"] or "?" for i in itens)
        por_operacao = Counter(i["operacao"] for i in itens)
        por_classe = Counter(i["classificacao"] for i in itens)
        detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                             for m in ("I", "M", "S", "D") if por_mascara.get(m))
        texto = (
            f"Fechamento com {len(itens)} linhas ({detalhe}): "
            f"BAIXA {por_operacao.get('BAIXA', 0)}, "
            f"ESTORNO {por_operacao.get('ESTORNO', 0)}; "
            f"CRÍTICO {por_classe.get('CRÍTICO', 0)}, "
            f"MISCELÂNEA {por_classe.get('MISCELÂNEA', 0)}."
        )
        if avisos:
            texto += f"\n{len(avisos)} aviso(s) de conferência vão para o log."
        return texto, itens

    def _gerar(self):
        if not self.entrada:
            QMessageBox.warning(self, "Atenção",
                                "Selecione primeiro a planilha de aderência.")
            return
        modo = self._modo()
        reservas = {m: campo.text().strip()
                    for m, campo in self.campos_reserva.items()}
        cabecalho = {chave: campo.text().strip()
                     for chave, campo in self.campos_cabecalho.items()}
        modelo = self.campo_modelo.text().strip()
        criticos_texto = self.texto_criticos.toPlainText()
        try:
            materiais.salvar_criticos(criticos_texto)
        except OSError:
            pass
        criticos = materiais.ler_criticos_texto(criticos_texto)
        entrada = self.entrada

        # Prévia com confirmação antes de gerar qualquer arquivo.
        try:
            previa, itens = self._texto_previa_confirmacao(modo, criticos)
        except Exception as erro:
            QMessageBox.warning(self, "Prévia", f"Não consegui montar a prévia:\n{erro}")
            return
        if not itens:
            QMessageBox.warning(
                self, "Nada para gerar",
                "Nenhum material para movimentar neste modo nesta obra.")
            return
        resposta = QMessageBox.question(
            self, "Confirmar geração",
            previa + "\n\nGerar a planilha assim?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if resposta != QMessageBox.Yes:
            self.log.acrescentar("Geração cancelada na prévia.")
            return

        # Aviso de reserva faltando: não gera sem preencher, a menos que
        # a pessoa confirme explicitamente que quer gerar mesmo assim.
        mascaras_usadas = sorted({i["mascara"] for i in itens if i["mascara"]})
        sem_reserva = [m for m in mascaras_usadas if not reservas.get(m)]
        permitir_sem_reserva = False
        if sem_reserva:
            nomes = ", ".join(materiais.MASCARAS[m] for m in sem_reserva)
            resposta = QMessageBox.warning(
                self, "Reserva faltando",
                f"Falta digitar a reserva de: {nomes}.\n\n"
                "Sem a reserva, essas linhas saem com a reserva em branco.\n"
                "Quer gerar mesmo assim?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if resposta != QMessageBox.Yes:
                self.log.acrescentar(
                    f"Geração cancelada: falta a reserva de {nomes}.")
                return
            permitir_sem_reserva = True

        # Nome sugerido com o PEP da obra, na última pasta de saída.
        nome_sugerido = materiais.nome_arquivo_sugerido(entrada, modo)
        pasta_saida = self.config.get("pasta_saida", "")
        destino_sugerido = (os.path.join(pasta_saida, nome_sugerido)
                            if os.path.isdir(pasta_saida) else nome_sugerido)
        saida, _ = QFileDialog.getSaveFileName(
            self, "Salvar a planilha gerada", destino_sugerido, FILTRO_PLANILHA)
        if not saida:
            return
        if not saida.lower().endswith((".xlsx", ".xlsm")):
            saida += ".xlsx"

        # Lembrar escolhas para a próxima abertura.
        self.config["pasta_saida"] = os.path.dirname(os.path.abspath(saida))
        if modelo:
            self.config["modelo_requisicao"] = modelo
        for chave in CAMPOS_LEMBRADOS:
            self.config[f"cabecalho_{chave}"] = cabecalho.get(chave, "")
        configuracoes.salvar(self.config)

        self.btn_gerar.setEnabled(False)
        self.barra.setValue(0)
        self.lbl_status.setText("Gerando planilha…")
        self.log.acrescentar(f"Gerando ({modo}) → {saida}")

        def trabalho(trabalhador):
            if modo == "programacao":
                resultado = materiais.gerar_programacao(
                    entrada, modelo, saida, reservas, cabecalho,
                    on_log=trabalhador.log.emit,
                    on_progresso=trabalhador.progresso.emit,
                    permitir_sem_reserva=permitir_sem_reserva)
            else:
                resultado = materiais.gerar_fechamento(
                    entrada, saida, reservas, criticos,
                    on_log=trabalhador.log.emit,
                    on_progresso=trabalhador.progresso.emit,
                    permitir_sem_reserva=permitir_sem_reserva)
            return {"modo": modo, "saida": saida, "resultado": resultado}

        self.trabalhador = Trabalhador(trabalho)
        # Mesmo padrão seguro do compactador: métodos da página +
        # QueuedConnection explícita, nunca lambda tocando widget
        # a partir da thread do trabalhador (causa do crash antigo).
        fila = Qt.QueuedConnection
        self.trabalhador.log.connect(self.log.acrescentar, fila)
        self.trabalhador.progresso.connect(self._progresso, fila)
        self.trabalhador.status.connect(self.lbl_status.setText, fila)
        self.trabalhador.terminou.connect(self._terminou, fila)
        self.trabalhador.falhou.connect(self._falhou, fila)
        self.trabalhador.iniciar()

    def _abrir_ultima_pasta(self):
        if self.ultima_saida:
            _abrir_pasta(self.ultima_saida)

    def _progresso(self, pct):
        self.barra.setValue(int(pct))

    def _terminou(self, pacote):
        self.btn_gerar.setEnabled(True)
        self.lbl_status.setText("Pronto para trabalhar.")
        resultado = pacote["resultado"]
        if pacote["modo"] == "programacao":
            por_mascara = resultado["por_mascara"]
            detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                 for m in ("I", "M", "S") if por_mascara.get(m))
            mensagem = (f"Requisição gerada com {resultado['linhas']} materiais "
                        f"({detalhe}).")
            if resultado["excluidos_d"]:
                mensagem += (f"\n{resultado['excluidos_d']} materiais do .D ficaram "
                             "de fora (exclusivo do fechamento).")
            if resultado["linhas_inseridas"]:
                mensagem += (f"\nA folha foi estendida em "
                             f"{resultado['linhas_inseridas']} linhas, mantendo as fórmulas.")
        else:
            por_operacao = resultado["por_operacao"]
            por_classe = resultado["por_classificacao"]
            mensagem = (
                f"Fechamento gerado com {resultado['linhas']} linhas: "
                f"BAIXA {por_operacao.get('BAIXA', 0)}, "
                f"ESTORNO {por_operacao.get('ESTORNO', 0)}; "
                f"CRÍTICO {por_classe.get('CRÍTICO', 0)}, "
                f"MISCELÂNEA {por_classe.get('MISCELÂNEA', 0)}."
            )
            for aviso in resultado.get("avisos", []):
                self.log.acrescentar(f"⚠️ {aviso}")
        self.ultima_saida = pacote["saida"]
        self.btn_abrir_pasta.setEnabled(True)
        pasta = os.path.dirname(os.path.abspath(pacote["saida"]))
        self.log.acrescentar(
            "✅ RESUMO FINAL\n"
            f"{mensagem}\n"
            f"Arquivo: {os.path.basename(pacote['saida'])}\n"
            f"Pasta: {pasta}\n"
            "Use o botão \"Abrir pasta da última planilha gerada\" "
            "para ver o arquivo.")
        QMessageBox.information(
            self, "Planilha gerada",
            mensagem + f"\n\nArquivo: {os.path.basename(pacote['saida'])}\n"
            f"Pasta: {pasta}")

    def _falhou(self, erro):
        # O programa NÃO fecha: erro visível no log e em janela, botão liberado.
        self.btn_gerar.setEnabled(True)
        self.lbl_status.setText("Pronto para trabalhar.")
        ultima = erro.strip().splitlines()[-1] if erro.strip() else erro
        self.log.acrescentar(f"❌ Erro: {ultima}")
        # Erro esperado (reserva faltando, modelo errado…) vem como
        # ErroMateriais com mensagem amigável na última linha.
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Warning if "ErroMateriais" in erro
                      else QMessageBox.Critical)
        caixa.setWindowTitle("Não consegui gerar")
        caixa.setText(ultima.split(": ", 1)[-1] if "ErroMateriais" in erro
                      else "A geração parou com erro, mas o programa continua aberto.\n"
                           "O detalhe completo ficou no log da tela.")
        caixa.setDetailedText(erro)
        caixa.exec()
