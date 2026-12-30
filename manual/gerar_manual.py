"""Gera o manual oficial em PDF do HUB Técnico.

Uso:  pip install reportlab pillow
      python gerar_manual.py
Saída: HUB-Tecnico-Manual.pdf (nesta pasta)
"""
import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Circle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, PageBreak, Image, Table, TableStyle,
                                KeepTogether, HRFlowable, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "HUB-Tecnico-Manual.pdf")
ICONE = os.path.join(AQUI, "..", "icone.png")

ROXO = colors.HexColor("#8b5cf6")
ROXO_ESC = colors.HexColor("#7c3aed")
FUNDO = colors.HexColor("#121218")
LATERAL = colors.HexColor("#17171f")
CARD = colors.HexColor("#1c1c26")
BORDA = colors.HexColor("#2a2a38")
CAMPO = colors.HexColor("#262633")
TEXTO = colors.HexColor("#ececf1")
FRACO = colors.HexColor("#b8b8cc")

W, H = A4

def estilo(nome, **kw):
    base = dict(fontName="Helvetica", textColor=TEXTO, leading=15, fontSize=10.5,
                alignment=TA_LEFT, spaceAfter=6)
    base.update(kw)
    return ParagraphStyle(nome, **base)

S = {
    "h1": estilo("h1", fontName="Helvetica-Bold", fontSize=19, leading=23,
                 spaceBefore=4, spaceAfter=10),
    "h2": estilo("h2", fontName="Helvetica-Bold", fontSize=13.5, leading=17,
                 textColor=ROXO, spaceBefore=14, spaceAfter=6),
    "p": estilo("p"),
    "li": estilo("li", leftIndent=14, bulletIndent=4, spaceAfter=4),
    "passo": estilo("passo", leftIndent=22, spaceAfter=7),
    "nota": estilo("nota", textColor=FRACO, fontSize=9.5, leading=13.5),
    "cel": estilo("cel", fontSize=9.5, leading=12.5, spaceAfter=0),
    "celb": estilo("celb", fontName="Helvetica-Bold", fontSize=9.5, leading=12.5,
                   spaceAfter=0),
    "toc1": estilo("toc1", fontName="Helvetica-Bold", fontSize=12, leading=20),
}

class Doc(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph):
            st = flowable.style.name
            if st in ("h1", "h2"):
                texto = flowable.getPlainText()
                nivel = 0 if st == "h1" else 1
                chave = "sec-%s" % abs(hash(texto))
                self.canv.bookmarkPage(chave)
                self.canv.addOutlineEntry(texto, chave, nivel, False)
                self.notify("TOCEntry", (nivel, texto, self.page, chave))

def fundo(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(FUNDO)
    canvas.rect(0, 0, W, H, stroke=0, fill=1)
    if doc.page > 1:
        canvas.setFillColor(ROXO)
        canvas.rect(0, H - 8, W, 8, stroke=0, fill=1)
        canvas.setFillColor(FRACO)
        canvas.setFont("Helvetica", 8.5)
        canvas.drawString(18 * mm, 12 * mm, "HUB Técnico — Manual de uso")
        canvas.drawRightString(W - 18 * mm, 12 * mm, "Página %d" % doc.page)
    canvas.restoreState()

# ---------------------------------------------------------------- mockups
def _txt(d, x, y, s, tam=8, cor=TEXTO, bold=False):
    d.add(String(x, y, s, fontName="Helvetica-Bold" if bold else "Helvetica",
                 fontSize=tam, fillColor=cor))

def _caixa(d, x, y, w, h, fill=CARD, stroke=BORDA, r=6):
    d.add(Rect(x, y, w, h, fillColor=fill, strokeColor=stroke, strokeWidth=0.7))

def _campo(d, x, y, w, rotulo, valor=""):
    _txt(d, x, y + 16, rotulo, 7, FRACO)
    _caixa(d, x, y, w, 14, fill=CAMPO, stroke=colors.HexColor("#4a4a63"), r=3)
    if valor:
        _txt(d, x + 5, y + 4.5, valor, 7.5)

def _botao(d, x, y, w, texto, principal=False):
    _caixa(d, x, y, w, 17, fill=ROXO if principal else CAMPO,
           stroke=ROXO if principal else BORDA, r=4)
    _txt(d, x + 8, y + 5.5, texto, 7.5, colors.white if principal else TEXTO, True)

def _chamada(d, x, y, n):
    d.add(Circle(x, y, 8, fillColor=ROXO, strokeColor=colors.white, strokeWidth=1))
    d.add(String(x - (2.2 if n < 10 else 4.4), y - 2.8, str(n),
                 fontName="Helvetica-Bold", fontSize=8, fillColor=colors.white))

def mockup(aba_ativa, titulo, descricao, cards, botao, chamadas):
    """Desenha a janela do programa: sidebar + cards + botão + log."""
    larg, alt = 470, 300
    d = Drawing(larg, alt)
    _caixa(d, 0, 0, larg, alt, fill=FUNDO, stroke=BORDA, r=8)
    # sidebar
    d.add(Rect(0, 0, 108, alt, fillColor=LATERAL, strokeColor=None))
    d.add(Line(108, 0, 108, alt, strokeColor=BORDA, strokeWidth=0.7))
    _txt(d, 14, alt - 30, "HUB", 15, TEXTO, True)
    _txt(d, 14, alt - 43, "Ferramentas de evidência", 6.5, FRACO)
    itens = ["Wikiloc", "Compactar arquivos", "Materiais", "PG (em breve)"]
    y = alt - 72
    for item in itens:
        if item == aba_ativa:
            # Selecionado sem bloco de fundo: só a barra roxa à esquerda.
            _caixa(d, 8, y - 5, 3, 20, fill=ROXO, stroke=ROXO, r=1)
            _txt(d, 16, y + 1, item, 7.5, colors.HexColor("#c4b5fd"), True)
        else:
            _txt(d, 14, y + 1, item, 7.5, FRACO if "breve" in item else TEXTO)
        y -= 26
    # área principal
    x0 = 122
    _txt(d, x0, alt - 30, titulo, 13, TEXTO, True)
    _txt(d, x0, alt - 43, descricao, 6.8, FRACO)
    y = alt - 58
    for titulo_card, linhas in cards:
        h_card = 22 + 26 * len(linhas)
        y -= h_card
        _caixa(d, x0, y, larg - x0 - 12, h_card)
        _txt(d, x0 + 10, y + h_card - 15, titulo_card, 8, TEXTO, True)
        ly = y + h_card - 42
        for rotulo, valor in linhas:
            _campo(d, x0 + 10, ly, larg - x0 - 32, rotulo, valor)
            ly -= 26
        y -= 8
    y -= 22
    _botao(d, x0, y, larg - x0 - 12, botao, principal=True)
    y -= 34
    _caixa(d, x0, y, larg - x0 - 12, 26, fill=colors.HexColor("#14141c"))
    _txt(d, x0 + 8, y + 15, "Log do processo", 7, FRACO, True)
    _txt(d, x0 + 8, y + 5, "> Sistema pronto.", 7, FRACO)
    for (cx, cy, n) in chamadas:
        _chamada(d, cx, cy, n)
    return d

def legenda(itens):
    linhas = []
    for n, texto in itens:
        linhas.append([Paragraph("<b>%d</b>" % n, S["cel"]),
                       Paragraph(texto, S["cel"])])
    t = Table(linhas, colWidths=[10 * mm, 150 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CARD),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDA),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t

def tabela(cabecalho, linhas, larguras):
    dados = [[Paragraph("<b>%s</b>" % c, S["celb"]) for c in cabecalho]]
    for linha in linhas:
        dados.append([Paragraph(c, S["cel"]) for c in linha])
    t = Table(dados, colWidths=larguras, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ROXO_ESC),
        ("BACKGROUND", (0, 1), (-1, -1), CARD),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDA),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t

def aviso(texto):
    t = Table([[Paragraph(texto, S["cel"])]], colWidths=[160 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#241b3a")),
        ("BOX", (0, 0), (-1, -1), 0.9, ROXO),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t

P = lambda t: Paragraph(t, S["p"])
H1 = lambda t: Paragraph(t, S["h1"])
H2 = lambda t: Paragraph(t, S["h2"])
LI = lambda t: Paragraph(t, S["li"], bulletText="•")
PASSO = lambda n, t: Paragraph("<b>%d.</b>&nbsp;&nbsp;%s" % (n, t), S["passo"])

def conteudo():
    el = []
    # ---------------- capa ----------------
    el.append(Spacer(1, 42 * mm))
    if os.path.isfile(ICONE):
        img = Image(ICONE, width=38 * mm, height=38 * mm)
        img.hAlign = "CENTER"
        el.append(img)
        el.append(Spacer(1, 10 * mm))
    el.append(Paragraph("HUB Técnico", estilo("capa", fontName="Helvetica-Bold",
                        fontSize=40, leading=44, alignment=TA_CENTER)))
    el.append(Paragraph("Manual de uso", estilo("capa2", fontSize=17, leading=21,
                        textColor=ROXO, alignment=TA_CENTER, spaceBefore=4)))
    el.append(Spacer(1, 8 * mm))
    el.append(Paragraph("Wikiloc &nbsp;•&nbsp; Compactador de arquivos &nbsp;•&nbsp; Materiais",
                        estilo("capa3", fontSize=11.5, textColor=FRACO,
                               alignment=TA_CENTER)))
    el.append(Spacer(1, 26 * mm))
    el.append(Paragraph("Versão 1.1 — dezembro de 2026",
                        estilo("capa4", fontSize=10.5, textColor=FRACO,
                               alignment=TA_CENTER)))
    el.append(PageBreak())

    # ---------------- índice ----------------
    el.append(H1("Índice"))
    el.append(P("Toque ou clique num item para ir direto à seção. O PDF também "
                "tem marcadores na lateral do leitor."))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"],
                       estilo("toc2", fontSize=10.5, leading=16, leftIndent=16,
                              textColor=FRACO)]
    toc.dotsMinLevel = 0
    el.append(toc)
    el.append(PageBreak())

    # ---------------- 1 o que é ----------------
    el.append(H1("1. O que é o HUB Técnico"))
    el.append(P("O HUB Técnico é um programa único de computador que junta as "
                "ferramentas do trabalho de evidência e de materiais num menu "
                "lateral só. Em vez de abrir um programa para cada tarefa, você "
                "abre o HUB Técnico e escolhe a ferramenta no menu da esquerda."))
    el.append(tabela(
        ["Ferramenta", "Para que serve"],
        [["<b>Wikiloc</b>", "Baixa as fotos dos pontos de interesse da rota e "
          "carimba data, coordenadas, município e PEP no canto inferior "
          "direito de cada imagem. Organiza as fotos por ponto e calcula o "
          "km da obra."],
         ["<b>Compactar arquivos</b>", "Corta e comprime fotos e vídeos das "
          "obras e gera ZIPs de até 9,5 MB, prontos para a pasta de "
          "evidências de 10 MB."],
         ["<b>Materiais</b>", "A partir da planilha de aderência da obra, "
          "gera a requisição de materiais (programação) ou a lista de "
          "baixa/estorno (fechamento), separando críticos de miscelânea."],
         ["<b>PG</b>", "Em breve: coletar as evidências e separar as pastas "
          "por PG, o número da placa amarela do poste."]],
        [38 * mm, 122 * mm]))
    el.append(Spacer(1, 4 * mm))
    el.append(P("O programa abre direto na janela, sem janela preta de CMD, e "
                "mostra o ícone próprio na barra de tarefas do Windows."))

    # ---------------- 2 baixar e abrir ----------------
    el.append(H1("2. Como baixar e abrir"))
    el.append(H2("Baixando a versão mais nova"))
    el.append(PASSO(1, "Entre no repositório do programa no GitHub e abra a "
                       "aba <b>Actions</b>."))
    el.append(PASSO(2, "Clique na execução mais recente do <b>Gerar executavel "
                       "Windows</b>. O sinal verde indica que deu tudo certo. "
                       "O build leva cerca de 2 minutos."))
    el.append(PASSO(3, "Role até o final da página, na parte <b>Artifacts</b>, "
                       "e baixe o <b>HUB-windows</b>."))
    el.append(PASSO(4, "Extraia o arquivo baixado. Dentro vem a pasta do "
                       "programa, com o <b>HUB.exe</b> e os arquivos ao lado."))
    el.append(H2("Abrindo o programa"))
    el.append(PASSO(1, "Abra a pasta extraída e dê dois cliques em "
                       "<b>HUB.exe</b>."))
    el.append(PASSO(2, "A janela abre direto, sem CMD. O ícone do HUB "
                       "Técnico aparece na barra de tarefas."))
    el.append(aviso("<b>Importante:</b> mantenha todos os arquivos da pasta "
                    "juntos. O HUB.exe precisa dos arquivos ao lado para "
                    "funcionar. Se for mover ou copiar o programa, mova a "
                    "pasta inteira, nunca só o executável."))
    el.append(Spacer(1, 3 * mm))
    el.append(P("Se o Windows mostrar um aviso do SmartScreen dizendo que "
                "protegeu o computador, é porque o programa é novo e ainda não "
                "tem assinatura digital. Clique em <b>Mais informações</b> e "
                "depois em <b>Executar assim mesmo</b> para abrir."))

    # ---------------- 3 visão geral ----------------
    el.append(PageBreak())
    el.append(H1("3. Visão geral da tela"))
    el.append(mockup("Wikiloc", "Wikiloc",
                     "Baixa as fotos da rota e carimba cada imagem.",
                     [("Links das trilhas do Wikiloc",
                       [("Um por linha; pode colar mensagens do WhatsApp:",
                         "https://www.wikiloc.com/...")]),
                      ("Destino e carimbo da imagem",
                       [("Pasta para salvar as fotos:", "Downloads\\WIKILOC"),
                        ("Data / Município / PEP:", "29/12/2026")])],
                     "INICIAR DOWNLOAD",
                     [(54, 228, 1), (300, 205, 2), (300, 118, 3),
                      (300, 90, 4), (300, 56, 5)]))
    el.append(Spacer(1, 3 * mm))
    el.append(legenda([
        (1, "<b>Menu lateral:</b> troca de ferramenta. O item roxo é a aba "
            "aberta no momento."),
        (2, "<b>Área principal:</b> os campos da ferramenta, agrupados em "
            "cards numerados na ordem de preenchimento."),
        (3, "<b>Campos de escrita:</b> fundo mais claro e borda visível; o "
            "campo em uso ganha borda roxa."),
        (4, "<b>Botão principal roxo:</b> inicia o trabalho da aba."),
        (5, "<b>Log do processo:</b> mostra tudo o que o programa está "
            "fazendo, passo a passo. A barra de progresso fica logo acima "
            "do botão ou do log."),
    ]))
    el.append(P("Enquanto uma ferramenta processa, o botão principal fica "
                "desativado e a barra de progresso anda. Se der algum erro, "
                "ele aparece no log e numa janelinha com detalhes — o "
                "programa <b>não fecha</b> por causa de erro de processamento."))

    # ---------------- 4 wikiloc ----------------
    el.append(PageBreak())
    el.append(H1("4. Aba Wikiloc"))
    el.append(P("Baixa as fotos dos pontos de interesse da rota (as bandeirinhas "
                "amarelas e câmeras do Wikiloc), carimba cada foto e organiza "
                "tudo por ponto, já com o km da obra calculado."))
    el.append(mockup("Wikiloc", "Wikiloc",
                     "Baixa as fotos da rota e carimba cada imagem.",
                     [("Links das trilhas do Wikiloc",
                       [("Um por linha; pode colar mensagens do WhatsApp:",
                         "https://www.wikiloc.com/...")]),
                      ("Destino e carimbo da imagem",
                       [("Pasta para salvar as fotos:", "Downloads\\WIKILOC"),
                        ("Data da realização (DD/MM/AAAA):", "29/12/2026"),
                        ("Município / Local:   •   PEP (opcional):",
                         "Santana do Ipanema")])],
                     "INICIAR DOWNLOAD",
                     [(300, 205, 1), (300, 140, 2), (300, 52, 3)]))
    el.append(Spacer(1, 3 * mm))
    el.append(legenda([
        (1, "<b>Links das trilhas:</b> um link por linha. Pode colar a "
            "mensagem do WhatsApp inteira, o programa acha o link no meio "
            "do texto."),
        (2, "<b>Destino e carimbo:</b> pasta onde as fotos serão salvas "
            "(padrão: Downloads\\WIKILOC) e os dados do carimbo."),
        (3, "<b>INICIAR DOWNLOAD:</b> começa o processo. Acompanhe pelo log."),
    ]))
    el.append(H2("Passo a passo"))
    el.append(PASSO(1, "Cole o(s) link(s) da(s) trilha(s) no primeiro card, "
                       "um por linha."))
    el.append(PASSO(2, "Confira a <b>pasta para salvar as fotos</b>. Para "
                       "trocar, clique em <b>Procurar...</b>"))
    el.append(PASSO(3, "Preencha a <b>data da realização</b> (já vem com a "
                       "data de hoje), o <b>município/local</b> e o <b>PEP</b> "
                       "(opcional). Esses dados entram no carimbo."))
    el.append(PASSO(4, "Se quiser a contagem dos arquivos começando em 000 "
                       "em vez de 001, marque a caixinha correspondente."))
    el.append(PASSO(5, "Clique em <b>INICIAR DOWNLOAD</b>. O Chrome abre "
                       "sozinho para acessar o Wikiloc."))
    el.append(PASSO(6, "Se aparecer a <b>verificação humana do Cloudflare</b> "
                       "no Chrome, resolva na janela do navegador. O programa "
                       "espera você terminar e continua sozinho."))
    el.append(PASSO(7, "Acompanhe pelo log até terminar. As fotos ficam na "
                       "pasta escolhida, <b>organizadas por ponto</b> da rota, "
                       "numeradas dentro de cada ponto."))
    el.append(H2("O carimbo e os arquivos gerados"))
    el.append(P("Cada foto recebe, no <b>canto inferior direito</b>, o carimbo "
                "com as <b>coordenadas</b> do ponto, o <b>município</b>, o "
                "<b>PEP</b> e a <b>data</b>."))
    el.append(LI("<b>KM_TOTAL.txt</b> — o km total da obra, calculado sem "
                 "repetir trechos."))
    el.append(LI("<b>RESUMO_GERAL.txt</b> — o resumo do processamento, salvo "
                 "na pasta escolhida."))
    el.append(P("O Wikiloc usa o Google Chrome instalado no computador, com "
                "um perfil próprio do programa. Não feche a janela do Chrome "
                "enquanto ele trabalha."))

    # ---------------- 5 compactador ----------------
    el.append(PageBreak())
    el.append(H1("5. Aba Compactar arquivos"))
    el.append(P("Corta e comprime as fotos e os vídeos das obras e gera ZIPs "
                "de até <b>9,5 MB</b> cada, para caber com folga no limite de "
                "<b>10 MB</b> da pasta de evidências."))
    el.append(mockup("Compactar arquivos", "Compactar arquivos",
                     "ZIPs de até 9,5 MB para a pasta de evidências.",
                     [("Modo base para adicionar obras",
                       [("Modo escolhido:", "PASTAS SEPARADAS (ZIPs por cômodo)")]),
                      ("Fila de obras personalizada",
                       [("Caminho da obra  •  Modo escolhido",
                         "C:\\Obras\\Obra 123")]),
                      ("Pasta de destino",
                       [("Destino dos ZIPs:", "Downloads\\zips_gerados")])],
                     "INICIAR PROCESSAMENTO",
                     [(300, 205, 1), (300, 150, 2), (300, 95, 3), (300, 52, 4)]))
    el.append(Spacer(1, 3 * mm))
    el.append(legenda([
        (1, "<b>Modo base:</b> vale para as obras que você adicionar em "
            "seguida. O círculo roxo mostra o modo selecionado."),
        (2, "<b>Fila de obras:</b> cada obra adicionada, com o modo dela. "
            "Botões Adicionar obra, Trocar modo, Remover e Limpar."),
        (3, "<b>Pasta de destino:</b> onde os ZIPs serão gerados. Padrão: "
            "Downloads\\zips_gerados."),
        (4, "<b>INICIAR PROCESSAMENTO:</b> processa a fila inteira."),
    ]))
    el.append(H2("Os dois modos"))
    el.append(tabela(
        ["Modo", "O que faz"],
        [["<b>Pastas separadas</b>", "Cria ZIPs por cômodo: cada subpasta da "
          "obra vira seu próprio conjunto de ZIPs de até 9,5 MB."],
         ["<b>Tudo junto</b>", "Junta a obra inteira e cria ZIPs sequenciais "
          "de até 9,5 MB, um atrás do outro."]],
        [42 * mm, 118 * mm]))
    el.append(H2("Passo a passo"))
    el.append(PASSO(1, "Escolha o <b>modo base</b>: pastas separadas ou tudo "
                       "junto."))
    el.append(PASSO(2, "Clique em <b>Adicionar obra</b> e selecione a pasta "
                       "da obra. Repita para quantas obras quiser; cada uma "
                       "entra na fila com o modo base do momento."))
    el.append(PASSO(3, "Para mudar o modo de uma obra já na fila, selecione "
                       "a linha dela e clique em <b>Trocar modo</b>. "
                       "<b>Remover</b> tira a obra selecionada e <b>Limpar</b> "
                       "esvazia a fila."))
    el.append(PASSO(4, "Confira a <b>pasta de destino</b>. Para trocar, "
                       "clique em <b>Alterar destino</b>."))
    el.append(PASSO(5, "Clique em <b>INICIAR PROCESSAMENTO</b> e acompanhe "
                       "pela barra de progresso e pelo log."))
    el.append(PASSO(6, "Ao terminar, a pasta de destino abre sozinha com os "
                       "ZIPs gerados e o <b>relatório</b> do processamento."))
    el.append(P("Vídeos são cortados e comprimidos automaticamente e as "
                "fotos são reduzidas, sempre mirando ZIPs de até 9,5 MB. Os "
                "arquivos originais não são alterados."))

    # ---------------- 6 materiais ----------------
    el.append(PageBreak())
    el.append(H1("6. Aba Materiais"))
    el.append(P("A partir da planilha de <b>aderência</b> da obra, gera a "
                "<b>requisição de materiais</b> (programação) ou a <b>lista "
                "de baixa/estorno</b> (fechamento), separando os materiais "
                "críticos da miscelânea. A tela é numerada de 1 a 6, na ordem "
                "de preenchimento."))
    el.append(mockup("Materiais", "Materiais",
                     "Requisição (programação) ou baixa/estorno (fechamento).",
                     [("1. Planilha de entrada (aderência)",
                       [("Arquivo selecionado:", "N02287644_INV_RT.xlsx")]),
                      ("2. O que gerar",
                       [("Modo:", "PROGRAMAÇÃO — requisição (sem .D)")]),
                      ("4. Reservas por máscara do PEP",
                       [(".I INVEST  •  .M MEDIÇÃO  •  .S PADRÃO  •  .D SUCATA",
                         "5925456")])],
                     "GERAR PLANILHA",
                     [(300, 205, 1), (300, 150, 2), (300, 95, 3), (300, 52, 4)]))
    el.append(Spacer(1, 3 * mm))
    el.append(legenda([
        (1, "<b>Planilha de entrada:</b> a aderência da obra. Só a aba "
            "CONSOLIDADO importa."),
        (2, "<b>O que gerar:</b> programação ou fechamento. A prévia mostra "
            "quantas linhas serão geradas."),
        (3, "<b>Reservas por máscara:</b> um número de reserva para cada "
            "máscara com movimentação. Máscara sem movimentação fica "
            "visível, mas bloqueada."),
        (4, "<b>GERAR PLANILHA:</b> mostra a prévia para confirmar, pede "
            "onde salvar (já sugere o nome com o PEP da obra) e gera."),
    ]))
    el.append(H2("As máscaras do PEP"))
    el.append(P("O PEP da obra tem submáscaras, indicadas pelo sufixo. Cada "
                "máscara é uma frente separada e tem sua própria reserva:"))
    el.append(tabela(
        ["Sufixo", "Significado", "Observação"],
        [["<b>.I</b>", "INVEST", "Entra na programação e no fechamento. "
          "No fechamento pode ficar com não aderentes, mas os críticos "
          "sempre movimentam. TIPO no fechamento: <b>ODI</b>."],
         ["<b>.M</b>", "MEDIÇÃO", "Obrigatório no fechamento, incluindo "
          "miscelânea. TIPO: <b>ODM</b>."],
         ["<b>.S</b>", "PADRÃO FINANCIADO", "Obrigatório no fechamento, "
          "incluindo miscelânea. TIPO: <b>ODS</b>."],
         ["<b>.D</b>", "SUCATA", "<b>Nunca</b> entra na requisição de "
          "programação. No fechamento é obrigatório. TIPO: <b>ODD</b>."]],
        [22 * mm, 48 * mm, 90 * mm]))
    el.append(H2("Começando: a planilha de entrada"))
    el.append(PASSO(1, "No card <b>1</b>, clique em <b>Selecionar entrada</b> "
                       "e escolha a planilha de aderência da obra — ou "
                       "<b>arraste o arquivo</b> para qualquer ponto da aba. "
                       "A última pasta usada fica lembrada."))
    el.append(PASSO(2, "Confira o <b>resumo</b> que aparece: total de "
                       "materiais, quantos estão não aderentes, as máscaras "
                       "encontradas e a aderência de COM e de UC. Só a aba "
                       "<b>CONSOLIDADO</b> é usada; as outras abas são "
                       "conferência."))
    el.append(PASSO(3, "No card <b>2</b>, escolha <b>PROGRAMAÇÃO</b> ou "
                       "<b>FECHAMENTO</b>. A prévia mostra o que será gerado."))
    el.append(PASSO(4, "No card <b>4</b>, digite a <b>reserva de cada "
                       "máscara com movimentação</b>. As máscaras sem "
                       "movimentação nesta obra ficam <b>visíveis, mas "
                       "bloqueadas</b> (cinzentas), e na programação o .D "
                       "fica sempre bloqueado. Se faltar uma reserva "
                       "necessária, o programa avisa antes de gerar."))
    el.append(H2("Programação: gerando a requisição"))
    el.append(P("Use antes de executar a obra, para pedir o material que "
                "falta. Entram <b>todos os materiais com QTD_REQUISITAR maior "
                "que zero</b>, na quantidade exata dessa coluna, sem o .D."))
    el.append(PASSO(1, "No card <b>3</b>, clique em <b>Selecionar modelo</b> "
                       "e escolha a planilha modelo da requisição, aquela com "
                       "as abas REQUISIÇÃO, ENVIO e Banco de Dados."))
    el.append(PASSO(2, "No card <b>5</b>, preencha o <b>cabeçalho da "
                       "requisição</b>: projeto, descrição do projeto, "
                       "município, setor executor, data de retirada, "
                       "encarregado da equipe e solicitante. Projeto e "
                       "descrição já vêm preenchidos a partir da aderência."))
    el.append(PASSO(3, "Clique em <b>GERAR PLANILHA</b>, confira a "
                       "<b>prévia</b> (itens por máscara) e confirme. O nome "
                       "do arquivo já vem sugerido com o PEP da obra. O "
                       "modelo e o cabeçalho repetido (município, setor, "
                       "encarregado e solicitante) ficam lembrados para a "
                       "próxima obra."))
    el.append(P("O programa preenche a aba <b>ENVIO</b> e o cabeçalho numa "
                "cópia do modelo, <b>mantendo todas as fórmulas</b> da folha "
                "de requisição e o Banco de Dados intactos. Se a obra tiver "
                "material demais para a folha, ele estende as linhas "
                "copiando as fórmulas. Depois de gerar, apague na mão o que "
                "não for necessário e ajuste quantidades se precisar — o "
                "programa entrega tudo, o corte final é seu."))
    el.append(H2("Fechamento: gerando a baixa/estorno"))
    el.append(P("Use depois de executar a obra, para acertar o material. O "
                "programa compara o <b>projetado</b> (TOMBADO PROJ) com o "
                "<b>baixado</b> (ATENDIDO SAP). As máscaras <b>.M, .S e .D "
                "são todas obrigatórias</b>, incluindo a miscelânea: nada "
                "delas pode ficar não aderente, então movimentam sempre que "
                "há diferença. O <b>.I</b> pode ficar com não aderentes, mas "
                "os <b>críticos do .I sempre movimentam</b>; a miscelânea do "
                ".I só entra quando está não aderente:"))
    el.append(tabela(
        ["Situação", "Operação gerada"],
        [["Projetado <b>menor</b> que o baixado (sobrou material)",
          "<b>ESTORNO</b> do excedente — devolve fisicamente ao "
          "almoxarifado."],
         ["Projetado <b>maior</b> que o baixado (faltou material)",
          "<b>BAIXA</b> da diferença — baixa mais material na obra."]],
        [72 * mm, 88 * mm]))
    el.append(Spacer(1, 3 * mm))
    el.append(P("Na <b>sucata (.D, TIPO ODD)</b> o projetado vem "
                "<b>negativo</b> (-4, -5...), porque o sistema entende que "
                "ela está saindo da obra — na prática é baixa. Projetado "
                "<b>-5</b> com atendido <b>0</b> gera <b>BAIXA 5</b>; "
                "projetado <b>-5</b> com atendido <b>7</b> gera "
                "<b>ESTORNO 2</b>; projetado -1 com atendido -1 já está "
                "aderente e não movimenta. A coluna <b>TIPO</b> de cada "
                "linha segue a máscara: .I <b>ODI</b>, .M <b>ODM</b>, .S "
                "<b>ODS</b>, .D <b>ODD</b>."))
    el.append(P("O <b>depósito</b> de cada linha segue a regra: sucata (.D) "
                "vai para <b>SI99</b>, equipamento como transformador vai "
                "para <b>SI19</b> e todo o restante vai para <b>SI01</b>. "
                "As reservas são as que você digitou no card 4, uma por "
                "máscara, incluindo o .D."))
    el.append(H2("Críticos e miscelânea"))
    el.append(P("Na lista de fechamento, cada material sai marcado como "
                "<b>CRÍTICO</b> ou <b>MISCELÂNEA</b>. Crítico é o material "
                "que precisa ser baixado ou devolvido para manter a "
                "aderência; miscelânea não tem prioridade de retorno. São "
                "críticos:"))
    el.append(LI("Todo material <b>UC</b> (unidade de cadastro), sempre."))
    el.append(LI("Os <b>componentes menores obrigatórios</b> da lista "
                 "padrão do programa, mesmo sendo COM — por exemplo caixa "
                 "de medição, disjuntor, lacres, isoladores, armação "
                 "secundária e a <b>placa de identificação 175110016</b>."))
    el.append(LI("<b>Qualquer ELO</b> fusível, reconhecido automaticamente "
                 "pela descrição, mesmo que o código não esteja na lista."))
    el.append(LI("Todo material começando com <b>PINO</b> (pino de "
                 "isolador: PINO ISO, PINO ISOL...) e todo material "
                 "<b>CRUZ</b> ou <b>CRUZETA</b>, também reconhecidos "
                 "automaticamente pela descrição."))
    el.append(LI("Os códigos que você acrescentar no card <b>6, Códigos "
                 "críticos extras</b>, um por linha. Clique em <b>Salvar "
                 "críticos</b> para guardar; eles ficam no arquivo "
                 "<b>criticos.txt</b>, ao lado do programa, e valem para as "
                 "próximas obras."))
    el.append(P("Para gerar, clique em <b>GERAR PLANILHA</b>, confira a "
                "<b>prévia</b> (linhas por máscara, baixas, estornos, "
                "críticos e miscelânea), confirme e escolha onde salvar — "
                "o nome já vem sugerido com o PEP da obra. Ao terminar, o "
                "log mostra o <b>resumo final</b> com arquivo e pasta, e o "
                "botão <b>Abrir pasta da última planilha gerada</b> leva "
                "direto ao arquivo."))

    # ---------------- 7 FAQ ----------------
    el.append(PageBreak())
    el.append(H1("7. Perguntas frequentes e problemas comuns"))
    faqs = [
        ("O programa não abre, ou abre e fecha na hora.",
         "Confira se a pasta está completa: o HUB.exe precisa dos arquivos "
         "ao lado. Se você copiou só o executável, volte à pasta extraída do "
         "HUB-windows e abra por lá. Se mesmo assim não abrir, procure o "
         "arquivo ERRO_PROGRAMA.txt na pasta do programa: o erro fica "
         "salvo nele."),
        ("O Windows mostrou um aviso azul ao abrir.",
         "É o SmartScreen, porque o programa ainda não tem assinatura "
         "digital. Clique em Mais informações e depois em Executar assim "
         "mesmo."),
        ("O Wikiloc parou no meio e o Chrome está aberto.",
         "Provavelmente é a verificação humana do Cloudflare. Resolva na "
         "janela do Chrome que o programa continua sozinho. Não feche o "
         "Chrome durante o download."),
        ("Deu erro no meio do processamento. Perdi tudo?",
         "Não. O erro aparece no log e numa janelinha com detalhes, e o "
         "programa continua aberto. Leia a última linha do log: ela diz o "
         "que aconteceu. Corrija e clique em iniciar de novo."),
        ("Selecionei a planilha errada em Materiais.",
         "É só clicar em Selecionar entrada de novo e escolher a certa. O "
         "resumo atualiza na hora. Se a planilha não tiver a aba "
         "CONSOLIDADO, o programa avisa e não gera nada."),
        ("Faltou digitar uma reserva.",
         "O programa avisa antes de gerar. Preencha a reserva de cada "
         "máscara com movimentação no card 4 — as bloqueadas (cinzentas) "
         "não precisam. Sem reserva, a linha sai sem número e o setor "
         "não consegue baixar o material."),
        ("Onde ficam os arquivos gerados?",
         "Wikiloc: na pasta escolhida na tela (padrão Downloads\\WIKILOC), "
         "com KM_TOTAL.txt e RESUMO_GERAL.txt. Compactador: na pasta de "
         "destino (padrão Downloads\\zips_gerados), que abre sozinha ao "
         "terminar. Materiais: onde você mandou salvar ao gerar."),
        ("Como atualizo o programa?",
         "Baixe o HUB-windows mais recente na aba Actions do GitHub, como "
         "no capítulo 2, e substitua a pasta antiga pela nova. Seu "
         "criticos.txt e o hub_config.json (pasta, modelo e cabeçalho "
         "lembrados) ficam ao lado do programa: copie os dois para a "
         "pasta nova para manter seus códigos extras e suas escolhas."),
    ]
    for pergunta, resposta in faqs:
        el.append(H2(pergunta))
        el.append(P(resposta))

    # ---------------- 8 glossário ----------------
    el.append(H1("8. Glossário"))
    el.append(tabela(
        ["Termo", "Significado"],
        [["<b>PEP</b>", "Código do projeto/obra no sistema. O PEP de nível 4 "
          "traz o sufixo da máscara (.I, .M, .S, .D)."],
         ["<b>Máscara</b>", "A frente do PEP indicada pelo sufixo: .I "
          "INVEST, .M MEDIÇÃO, .S PADRÃO FINANCIADO, .D SUCATA. Cada uma "
          "tem sua reserva."],
         ["<b>UC</b>", "Unidade de cadastro. Material UC é sempre crítico."],
         ["<b>COM</b>", "Componente menor. Só é crítico se estiver na lista "
          "de obrigatórios, for ELO, PINO ou CRUZETA, ou estiver nos seus códigos extras."],
         ["<b>Aderência</b>", "O quanto o material baixado bate com o "
          "projetado. Não aderente é o que sobrou ou faltou."],
         ["<b>Reserva</b>", "O número da reserva de onde os materiais serão "
          "baixados. Muda conforme a máscara do PEP."],
         ["<b>Baixa</b>", "Baixar material na obra: o almoxarifado entrega "
          "e o material entra no projeto."],
         ["<b>Estorno</b>", "Estornar material da obra para devolver "
          "fisicamente ao almoxarifado."],
         ["<b>Crítico</b>", "Material que precisa ser baixado ou devolvido "
          "para manter a aderência da obra."],
         ["<b>Miscelânea</b>", "Material sem prioridade de retorno; não "
          "segura a aderência."]],
        [34 * mm, 126 * mm]))
    el.append(Spacer(1, 6 * mm))
    el.append(P("HUB Técnico — manual de uso, versão 1.1, dezembro de 2026."))
    return el

def main():
    doc = Doc(SAIDA, pagesize=A4,
              leftMargin=18 * mm, rightMargin=18 * mm,
              topMargin=16 * mm, bottomMargin=16 * mm,
              title="HUB Técnico — Manual de uso",
              author="HUB Técnico")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                  id="normal")
    doc.addPageTemplates([PageTemplate(id="pagina", frames=[frame],
                                       onPage=fundo)])
    doc.multiBuild(conteudo())
    print("Gerado:", SAIDA)

if __name__ == "__main__":
    main()
