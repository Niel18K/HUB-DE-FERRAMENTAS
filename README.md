# HUB Técnico

Programa único de PC (Python + PySide6) com as ferramentas de evidência num menu
lateral só, no visual escuro com roxo do protótipo aprovado:

- **Wikiloc** — baixa as fotos dos pontos de interesse da rota, carimba data,
  coordenadas, município e PEP, numera por ponto e calcula o km da obra.
- **Compactar arquivos** — corta/comprime fotos e vídeos das obras e gera ZIPs
  de até 9,5 MB (pastas separadas por cômodo ou tudo junto).
- **Materiais** — a partir da planilha de aderência da obra (aba CONSOLIDADO,
  selecionada ou arrastada para a aba), gera a requisição de materiais
  (**programação**, preenchendo a aba ENVIO e o cabeçalho numa cópia do
  modelo, mantendo as fórmulas e o Banco de Dados; o .D/sucata nunca entra)
  ou a lista de baixa/estorno (**fechamento**, projetado x baixado, depósito
  SI99/SI19/SI01, coluna TIPO conforme a máscara: .I ODI, .M ODM, .S ODS,
  .D ODD). Críticos: UC sempre, lista padrão de componentes menores
  obrigatórios, qualquer ELO, PINO e CRUZETA (pela descrição) e os códigos
  extras do `criticos.txt` (ao lado do programa).
  - **Obrigatoriedade por máscara no fechamento:** .M, .S e .D são todos
    obrigatórios, incluindo miscelânea — movimentam sempre que há diferença
    entre projetado e baixado, mesmo se a situação vier ADERENTE (linha
    zerada não é gerada). O .I pode ficar com não aderentes, mas os críticos
    do .I sempre movimentam; a miscelânea do .I só entra quando está
    NÃO ADERENTE.
  - **Sucata (.D/ODD):** o projetado vem negativo (-4, -5...). Projetado -5
    com atendido 0 gera BAIXA 5; projetado -5 com atendido 7 gera ESTORNO 2;
    projetado -1 com atendido -1 já está aderente e não movimenta (a
    comparação é em módulo dos dois lados).
  - A tela mostra prévia e pede confirmação antes de gerar, avisa se faltar
    reserva de máscara com movimentação (os campos das máscaras sem
    movimentação ficam visíveis, mas bloqueados), sugere o nome do arquivo
    com o PEP da obra e lembra pasta, modelo e cabeçalho repetido no
    `hub_config.json` ao lado do programa.
- **PG** — aparece no menu como "Em breve".

A lógica de processamento é a mesma dos programas originais (Tkinter); só a
interface mudou. Cada ferramenta mora no seu módulo, então as próximas entram
sem mexer nas que já funcionam.

## Estrutura

```
main.py                     janela do HUB (menu lateral + troca de telas)
hub/tema.py                 cores e estilo (escuro + roxo)
hub/widgets.py              card, caixa de log e trabalhador em thread
hub/configuracoes.py        escolhas lembradas (hub_config.json)
manual/gerar_manual.py      fonte do manual em PDF (HUB-Tecnico-Manual.pdf)
hub/pagina_wikiloc.py       tela do Wikiloc
hub/pagina_compactador.py   tela do Compactador
hub/pagina_materiais.py     tela de Materiais
ferramentas/wikiloc.py      lógica original do Wikiloc (sem Tkinter)
ferramentas/compactador.py  lógica original do Compactador (sem Tkinter)
ferramentas/materiais.py    lógica de Materiais (programação e fechamento)
requirements.txt            dependências
HUB.spec                    receita do PyInstaller (modo pasta)
gerar_executavel.bat        atalho para gerar o .exe no Windows
```

## Rodar sem compilar (para testar)

```bat
python -m pip install -r requirements.txt
python main.py
```

Observações:

- O Wikiloc usa o **Google Chrome instalado** no computador (com perfil próprio
  do programa em `~/WikilocScraper_perfil_chrome`). Se não achar o Chrome, cai
  no Chromium do Playwright; nesse caso rode uma vez
  `python -m playwright install chromium` — ou coloque a pasta `Navegador` ao
  lado do programa, como você já fazia.
- O Compactador usa o ffmpeg que vem com o pacote `imageio-ffmpeg`; se ele não
  estiver instalado, tenta o `ffmpeg` do sistema.
- Se algo der erro ao abrir o .exe, o erro é salvo em `ERRO_PROGRAMA.txt` na
  pasta do programa (proteção que já existia no Wikiloc).
- **Sem CMD/console:** o executável é gerado com `console=False` no `HUB.spec`
  (o equivalente ao `--windowed`/`--noconsole`), então nenhuma janela preta
  aparece ao abrir. Durante o processamento também não pisca console: o ffmpeg
  do Compactador e a abertura do Chrome no Wikiloc usam `CREATE_NO_WINDOW` no
  Windows. Todo o log aparece na caixa de log dentro da própria janela.

## Gerar o executável (PyInstaller, modo pasta)

Do jeito que você já faz: executável + vários arquivos dentro da pasta.

```bat
python -m pip install --upgrade -r requirements.txt pyinstaller
pyinstaller --noconfirm HUB.spec
```

ou simplesmente dê dois cliques em `gerar_executavel.bat`.

O resultado fica em `dist\HUB\HUB.exe`, com os arquivos ao lado. É essa pasta
`dist\HUB` inteira que você copia para onde quiser. O comando equivalente sem o
`.spec` seria:

```bat
pyinstaller --noconfirm --windowed --name HUB main.py
```

(sem `--onefile`, o PyInstaller já gera no modo pasta.)

O HUB já tem logomarca própria (`icone.ico` / `icone.png`), aplicada no
`.exe`, na janela e na barra de tarefas.
