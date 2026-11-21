# SHORTS — compilações de humor (Nunes Sem Filtro / NunesHqH)

> **Direitos:** antes de publicar, você precisa ter autorização para usar os vídeos e as músicas de
> terceiros. A ferramenta **não** verifica direitos autorais; não ter música ou aviso **não** quer dizer
> que o vídeo está livre. Nada é publicado automaticamente.

## Pastas
```
SHORTS/
  molduras/          nunes_sem_filtro.png, nuneshqh.png (cópias; os PNGs originais ficam em Downloads)
  baixados/          ORIGINAIS (nunca apagados). Você também pode jogar vídeos aqui manualmente.
  revisao/           cópias aguardando sua revisão + *_quadros.jpg + LEIA_revisao.md
  aprovados/         vídeos aprovados
  prontos/Nunes_Sem_Filtro/  compilacao_NN_Nunes_Sem_Filtro_720x1280.mp4
  prontos/NunesHqH/          compilacao_NN_NunesHqH_720x1280.mp4
  historico/         videos.json (origem e status de cada vídeo) e compilacoes.json (o que já foi usado)
```
Na nuvem do Claude Code a pasta é `shorts/` dentro deste repositório. No Android (Termux) é
`/sdcard/SHORTS` (aparece como "SHORTS" no gerenciador de arquivos).

## Fluxo
| Você escreve ao Claude | O que roda |
|---|---|
| "Baixe até 42 vídeos deste perfil: LINK" | `python3 shorts.py baixar LINK --max 42` e depois `triagem` |
| "Aprove todos" / "aprove X e Y" / "rejeite Z" | `aprovar todos` / `aprovar X Y` / `rejeitar Z` |
| "Crie a compilação #1 com os aprovados" | `python3 shorts.py compilar` (gera as duas versões) |
| "Próxima compilação" | `compilar` de novo: só usa vídeos ainda não usados |
| versão 1080x1920 | `compilar --resolucao 1080` |

Regras da compilação: soma vídeos aprovados e ainda não usados até chegar a ~70 s. O último vídeo entra
**inteiro**, mesmo que passe de 1:10. Nenhum vídeo tem a duração cortada. Se faltar material para 70 s, a
ferramenta para e avisa (`--permitir-curta` força uma compilação menor). O histórico só é gravado depois
que as duas versões são geradas e verificadas (abrem, têm áudio, duração certa, imagem não preta).

Enquadramento: o vídeo é posto abaixo do cabeçalho da moldura e escalado para **preencher** a área
(sem faixas pretas, sem distorcer). O que sobra é cortado só nas bordas, centralizado, e o relatório diz
quanto foi cortado em cada vídeo (horizontal perde as laterais; vertical 9:16 perde um pouco de cima e
de baixo, porque a área abaixo do cabeçalho é mais "larga" que 9:16). Vídeo sem áudio recebe silêncio.
Ajustes de imagem são leves (contraste +3%, saturação +5%, nitidez mínima). Aumentar a resolução
**não** melhora a qualidade real do original.

## Regras do canal: brigas e xingamentos
- **Briga não entra.** Se o título/descrição/hashtag fala de briga, o vídeo é rejeitado na hora.
  Se a FALA sugere briga ("separa", "solta ele", "para de bater"...), ele fica com ALERTA. O Claude
  olha os 12 quadros de cada vídeo (`*_quadros.jpg`) e rejeita os que mostram briga:
  `rejeitar NOME --motivo "briga"`. Quadros podem não pegar uma briga muito rápida: a palavra final é sua.
- **Xingamento leva "piii".** Na triagem o áudio é transcrito (faster-whisper, modelo `small`, offline
  depois do 1º download) com o tempo de cada palavra. Palavrões (porra, caralho, desgraça, merda,
  tomar no cu, vai se foder, filho da puta, puta que pariu, fdp, pqp...) são silenciados e cobertos por
  um bip de 1 kHz na compilação. O original em `baixados/` não é alterado.
  Limites: gírias novas, fala embolada, gritaria ou música alta podem escapar. A transcrição de cada
  vídeo fica em `revisao/*_fala.txt` e os bips em `LEIA_revisao.md` para você conferir.
  Palavrão escrito na TELA (legenda do vídeo original) não é coberto.
- Nudez, sangue, machucados e perigo: alerta pelo texto + revisão visual dos quadros; nada é dado como
  "liberado" automaticamente.

## Instalar no Android (Termux)
1. Instale o **Termux pelo F-Droid** (a versão da Play Store está desatualizada).
2. No Termux:
   ```
   termux-setup-storage          # toque em "Permitir" no aviso de armazenamento
   pkg update && pkg install python ffmpeg python-pillow
   pip install yt-dlp faster-whisper   # faster-whisper pode não instalar no Termux; aí os
                                       # xingamentos ficam como "áudio não transcrito"
   mkdir -p ~/storage/shared/SHORTS && cp shorts.py ~/storage/shared/SHORTS/
   cd ~/storage/shared/SHORTS
   python3 shorts.py verificar
   python3 shorts.py molduras    # procura os PNGs em Download (nome com "semfiltro" e "hqh")
   ```
3. Se `molduras` não identificar os PNGs, renomeie-os para algo como `moldura_semfiltro.png` e
   `moldura_hqh.png` e rode de novo.

Limitações: TikTok e Instagram mudam com frequência e podem bloquear listagem de perfil, pedir login
ou limitar o ritmo. A ferramenta não usa senha, cookies nem contorna bloqueios; o que falhar aparece na
lista de falhas, e você pode baixar manualmente o que tiver autorização e colocar em `baixados/`.
O Instagram costuma exigir login para listar perfis, então espere mais falhas lá.
