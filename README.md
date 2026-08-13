# 🎹 Auto Piano Player

Fiz esse programa porque cansei de ficar tocando piano na mão naqueles joguinhos de piano do Roblox kk. A ideia é boba: você joga um arquivo `.mid` nele e o programa toca a música sozinho, apertando as teclas do teclado no tempo certo.

Serve pra qualquer piano de jogo que funcione por teclado (Roblox, Virtual Piano, esses aí).

## O que ele faz

- Lê arquivos MIDI e toca automaticamente
- Converte as notas pras teclas do piano do jogo
- Dá pra mudar a velocidade na hora (de 50% até 200%)
- Play, Pause, Stop e modo repetição
- Atalhos globais: **F6** toca, **F7** pausa, **F8** para — funcionam mesmo com o jogo na frente
- Interface escura decente, nada daquele tkinter cinza dos anos 2000
- Roda como **executável único no Windows** — não precisa instalar Python pra usar

## Como usar (jeito fácil — sem instalar Python)

Baixa o **`AutoPianoPlayer.exe`** na aba [Releases](../../releases) e dá dois cliques. Só isso. Não precisa de Python, nem de `pip`, nem de nada — tá tudo dentro do arquivo.

1. Abre o `AutoPianoPlayer.exe`
2. Clica em **Escolher arquivo** e pega um `.mid`
3. Abre o piano do jogo e deixa ele em foco
4. Aperta **F6** e relaxa

Algumas coisas que vale saber:

- Ele **pede permissão de administrador** ao abrir (aquela telinha azul do Windows). É de propósito: sem isso o Windows bloqueia as teclas simuladas em vários jogos.
- É **portátil**: as pastas `config/` e `logs/` são criadas do lado do `.exe`. Quer levar num pendrive? Leva a pasta inteira. Quer resetar tudo? Apaga a pasta `config/`.
- O **Windows Defender pode reclamar** na primeira vez ("Windows protegeu o computador"). É falso positivo, acontece com todo `.exe` gerado por PyInstaller que não é assinado digitalmente. Clica em *Mais informações → Executar assim mesmo*. Se preferir não confiar, gera o `.exe` você mesmo (seção abaixo) ou roda pelo código-fonte.

### Rodando pelo código-fonte (o jeito de sempre)

Se você já tem Python e prefere assim:

```bash
pip install -r requirements.txt
python main.py
```

## Gerando o .exe você mesmo

No Windows, dá dois cliques no **[`build.bat`](build.bat)**. Ele cria um ambiente virtual próprio, instala o que falta e larga o executável em `dist\AutoPianoPlayer.exe`. Na mão fica assim:

```bash
pip install -r requirements-build.txt
pyinstaller AutoPianoPlayer.spec --noconfirm --clean
```

Duas variáveis de ambiente ajustam o resultado:

| Variável | Efeito |
| --- | --- |
| `AUTOPIANO_ONEDIR=1` | Gera uma pasta com o `.exe` + DLLs soltas em vez de um arquivo único. Abre mais rápido (o modo único descompacta tudo a cada execução), mas é chato de distribuir. |
| `AUTOPIANO_UAC_ADMIN=0` | Não pede administrador ao abrir. Só use se as teclas já funcionarem no seu jogo sem elevação. |

Tem também um [workflow do GitHub Actions](.github/workflows/build-exe.yml) que compila numa máquina Windows a cada push: o `.exe` sai como artefato da execução e, se você criar uma tag `v1.0.0`, ele sobe direto pra release.

## O mapa de teclas

Já vem configurado pro layout clássico do Virtual Piano / Roblox (3 oitavas e meia, com `Shift` nas teclas pretas). Se o seu jogo usar um teclado diferente, é só editar o `config/keymap.json` — é um JSON simples, tipo `"C4": "t"`. Nota fora do alcance ele transpõe sozinho.

Rodando pelo código-fonte o arquivo é o [config/keymap.json](config/keymap.json) do repositório; usando o `.exe`, é o `config/keymap.json` que aparece do lado do executável na primeira vez que você abre.

## Aviso: MIDI "pesado" soa horrível

Aprendi na marra: se você baixar um MIDI de arranjo completo (bateria, baixo, 10 instrumentos), o programa tenta apertar uma porrada de teclas ao mesmo tempo e vira uma zona total kkkk.

Por isso o programa tem o **modo de arranjo** (Melodia / Equilibrado / Completo) direto na interface — ele ignora bateria, corta polifonia e centraliza as oitavas na hora de tocar. Quem usa o `.exe` já tá coberto por aí, é só trocar o modo e tocar de novo.

Quem roda pelo código-fonte tem também o [tools/simplify_midi.py](tools/simplify_midi.py), que faz a limpeza direto no arquivo:

```bash
python tools/simplify_midi.py "songs/musica.mid"
```

Ele cospe um `_piano.mid` limpinho do lado do original. Ou então procura por MIDI "piano solo", que já vem enxuto.

## Por baixo do capô

Python com CustomTkinter na interface, `mido` pra ler os MIDIs e a lib `keyboard` pra simular as teclas. O player roda numa thread separada pra interface não travar nunca. O código tá todo organizado em `src/` (core, ui, utils) caso alguém queira fuçar ou mandar PR.

O `.exe` é o mesmo projeto empacotado com PyInstaller: o interpretador Python e as bibliotecas vão embutidos no arquivo, e o [src/utils/paths.py](src/utils/paths.py) cuida de separar o que é recurso embutido (só leitura) do que é dado do usuário (gravável, ao lado do executável).

Coisas que ainda quero fazer um dia: playlist, biblioteca de músicas, gravar o que eu toco e detectar o teclado do jogo automaticamente.

---

feito nas horas vagas. se quebrar, abre uma issue 🐛
