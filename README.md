# HUB de Ferramentas

Programa único de PC (Python + PySide6) com as ferramentas de evidência num menu
lateral só, no visual escuro com roxo do protótipo aprovado:

- **Wikiloc** — baixa as fotos dos pontos de interesse da rota, carimba data,
  coordenadas, município e PEP, numera por ponto e calcula o km da obra.
- **Compactar arquivos** — corta/comprime fotos e vídeos das obras e gera ZIPs
  de até 9,5 MB (pastas separadas por cômodo ou tudo junto).
- **Materiais** e **PG** — aparecem no menu como "Em breve".

A lógica de processamento é a mesma dos programas originais (Tkinter); só a
interface mudou. Cada ferramenta mora no seu módulo, então as próximas entram
sem mexer nas que já funcionam.

## Estrutura

```
main.py                     janela do HUB (menu lateral + troca de telas)
hub/tema.py                 cores e estilo (escuro + roxo)
hub/widgets.py              card, caixa de log e trabalhador em thread
hub/pagina_wikiloc.py       tela do Wikiloc
hub/pagina_compactador.py   tela do Compactador
ferramentas/wikiloc.py      lógica original do Wikiloc (sem Tkinter)
ferramentas/compactador.py  lógica original do Compactador (sem Tkinter)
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

Se quiser ícone no .exe, coloque um `icone.ico` nesta pasta e troque
`icon=None` por `icon="icone.ico"` no `HUB.spec`.
