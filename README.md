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

## Como usar

Precisa do Python instalado. Depois é só:

```bash
pip install -r requirements.txt
python main.py
```

1. Clica em **Escolher arquivo** e pega um `.mid`
2. Abre o piano do jogo e deixa ele em foco
3. Aperta **F6** e relaxa

> No Windows, se as teclas não pegarem dentro do jogo, abre o terminal **como administrador**. Resolve 90% dos casos.

## O mapa de teclas

Já vem configurado pro layout clássico do Virtual Piano / Roblox (3 oitavas e meia, com `Shift` nas teclas pretas). Se o seu jogo usar um teclado diferente, é só editar o [config/keymap.json](config/keymap.json) — é um JSON simples, tipo `"C4": "t"`. Nota fora do alcance ele transpõe sozinho.

## Aviso: MIDI "pesado" soa horrível

Aprendi na marra: se você baixar um MIDI de arranjo completo (bateria, baixo, 10 instrumentos), o programa tenta apertar uma porrada de teclas ao mesmo tempo e vira uma zona total kkkk.

Por isso tem o [tools/simplify_midi.py](tools/simplify_midi.py), que corta a gordura e deixa só melodia + baixo:

```bash
python tools/simplify_midi.py "songs/musica.mid"
```

Ele cospe um `_piano.mid` limpinho do lado do original. Ou então procura por MIDI "piano solo", que já vem enxuto.

## Por baixo do capô

Python com CustomTkinter na interface, `mido` pra ler os MIDIs e a lib `keyboard` pra simular as teclas. O player roda numa thread separada pra interface não travar nunca. O código tá todo organizado em `src/` (core, ui, utils) caso alguém queira fuçar ou mandar PR.

Coisas que ainda quero fazer um dia: playlist, biblioteca de músicas, gravar o que eu toco e detectar o teclado do jogo automaticamente.

---

feito nas horas vagas. se quebrar, abre uma issue 🐛
