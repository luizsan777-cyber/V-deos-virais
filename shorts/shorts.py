#!/usr/bin/env python3
"""SHORTS — prepara compilações de humor para Nunes Sem Filtro e NunesHqH.

Roda em Linux (nuvem do Claude Code) e no Android via Termux (python + ffmpeg + yt-dlp).
Nunca apaga originais. Nunca publica nada.

Comandos:
  verificar                      testa ambiente (ffmpeg, yt-dlp, pastas, espaço, internet)
  molduras [--pasta DIR]         procura as 2 molduras PNG (Downloads) e copia para molduras/
  baixar URL [--max 42]          baixa vídeos públicos de um perfil/link (yt-dlp)
  triagem                        registra vídeos novos de baixados/ e copia para revisao/
  aprovar ID... | todos          move de revisao/ para aprovados/
  rejeitar ID...                 marca como rejeitado (arquivo continua em revisao/)
  compilar [--resolucao 720|1080] [--meta 70] [--permitir-curta]
  status                         resumo do histórico
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".3gp", ".avi"}
CANAIS = {
    "Nunes_Sem_Filtro": "nunes_sem_filtro.png",
    "NunesHqH": "nuneshqh.png",
}
AVISO_DIREITOS = (
    "ATENÇÃO: antes de publicar, você precisa ter autorização para usar os vídeos e as músicas "
    "de terceiros. Esta ferramenta NÃO verifica direitos autorais: a ausência de música ou de aviso "
    "não significa que o vídeo esteja livre de direitos."
)

# Palavras que levantam suspeita (título, descrição, hashtags). Só servem de ALERTA, nunca de liberação.
SUSPEITAS = {
    "briga/violência": ["briga", "porrada", "soco", "socos", "pancada", "luta", "espancad", "agress",
                        "fight", "punch", "brawl", "tapa", "voadora", "treta"],
    "xingamento": ["porra", "caralho", "merda", "fdp", "filho da puta", "puta", "cacete", "viado",
                   "arrombad", "fuck", "shit", "bitch", "palavrão"],
    "nudez": ["nude", "nudes", "nudez", "pelad", "sem roupa", "pelado", "+18", "18+", "nsfw", "onlyfans"],
    "sangue/machucado": ["sangue", "blood", "machuc", "ferid", "fratura", "quebrou o", "hospital",
                         "corte feio", "injury", "gore"],
    "perigo": ["acidente", "perigo", "perigoso", "atropel", "queda", "caiu de", "fogo", "incêndio",
               "explos", "arma", "faca", "tiro", "gun", "knife", "crash", "dangerous", "desafio perigoso"],
}


# ----------------------------------------------------------------------------- pastas
def base_dir() -> Path:
    if os.environ.get("SHORTS_DIR"):
        return Path(os.environ["SHORTS_DIR"]).expanduser()
    termux_shared = Path.home() / "storage" / "shared"
    if termux_shared.is_dir():  # Android/Termux com termux-setup-storage feito
        return termux_shared / "SHORTS"
    return Path(__file__).resolve().parent


B = base_dir()
P = {
    "molduras": B / "molduras",
    "baixados": B / "baixados",
    "revisao": B / "revisao",
    "aprovados": B / "aprovados",
    "prontos": B / "prontos",
    "historico": B / "historico",
}
REG = P["historico"] / "videos.json"
COMP = P["historico"] / "compilacoes.json"


def criar_pastas() -> None:
    for p in P.values():
        p.mkdir(parents=True, exist_ok=True)
    for canal in CANAIS:
        (P["prontos"] / canal).mkdir(parents=True, exist_ok=True)


def ler_json(path: Path, padrao):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return padrao


def gravar_json(path: Path, dados) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # gravação atômica: não corrompe o histórico se o celular fechar o app


def agora() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


# ----------------------------------------------------------------------------- ffprobe
def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def sondar(arquivo: Path) -> dict:
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(arquivo)])
    if r.returncode != 0:
        return {"ok": False, "erro": r.stderr.strip()[-300:]}
    j = json.loads(r.stdout)
    vs = [s for s in j.get("streams", []) if s.get("codec_type") == "video"
          and s.get("disposition", {}).get("attached_pic", 0) == 0]
    au = [s for s in j.get("streams", []) if s.get("codec_type") == "audio"]
    if not vs:
        return {"ok": False, "erro": "sem faixa de vídeo"}
    v = vs[0]
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = int(v.get("tags", {}).get("rotate", rot) or rot)
    if abs(rot) % 180 == 90:
        w, h = h, w
    dur = float(j.get("format", {}).get("duration") or v.get("duration") or 0)
    return {"ok": dur > 0 and w > 0, "duracao": round(dur, 3), "largura": w, "altura": h,
            "tem_audio": bool(au), "erro": "" if dur > 0 else "duração desconhecida"}


# ----------------------------------------------------------------------------- verificar
def cmd_verificar(_a) -> int:
    print(f"Pasta do projeto: {B}")
    android = Path("/system/build.prop").exists() or "com.termux" in os.environ.get("PREFIX", "")
    print(f"Rodando no Android/Termux: {'sim' if android else 'não'}")
    for t in ("python3", "ffmpeg", "ffprobe"):
        print(f"  {t}: {shutil.which(t) or 'NÃO ENCONTRADO'}")
    r = run([sys.executable, "-m", "yt_dlp", "--version"])
    print(f"  yt-dlp: {r.stdout.strip() if r.returncode == 0 else 'NÃO ENCONTRADO (pip install yt-dlp)'}")
    livre = shutil.disk_usage(B if B.exists() else B.parent).free / 1e9
    print(f"Espaço livre: {livre:.1f} GB {'(ok)' if livre > 3 else '(pouco! 42 vídeos + compilações pedem ~3 GB)'}")
    for nome in ("https://www.tiktok.com", "https://www.instagram.com"):
        r = run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "15", nome])
        cod = r.stdout.strip()
        print(f"  internet {nome}: {'OK (' + cod + ')' if cod not in ('', '000') else 'BLOQUEADO/SEM ACESSO'}")
    criar_pastas()
    faltam = [c for c, f in CANAIS.items() if not (P['molduras'] / f).exists()]
    print("Molduras:", "ok" if not faltam else f"faltando {faltam} — rode: shorts.py molduras")
    return 0


# ----------------------------------------------------------------------------- molduras
def cmd_molduras(a) -> int:
    """Procura PNGs 9:16 com cabeçalho opaco + área transparente. Copia (não move) para molduras/."""
    from PIL import Image

    pastas = [Path(a.pasta).expanduser()] if a.pasta else [
        Path.home() / "storage" / "downloads", Path("/sdcard/Download"),
        Path("/storage/emulated/0/Download"), Path.home() / "Downloads"]
    criar_pastas()
    candidatos = []
    for pasta in pastas:
        if pasta.is_dir():
            candidatos += sorted(pasta.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
    achou = {}
    for png in candidatos:
        try:
            im = Image.open(png)
            if im.mode != "RGBA" or abs(im.width / im.height - 9 / 16) > 0.01:
                continue
        except Exception:
            continue
        nome = png.name.lower()
        # Identificação pelo nome do arquivo; se não der, peça ao usuário para renomear.
        if ("semfiltro" in nome.replace("_", "").replace(" ", "") or "sem_filtro" in nome) and "Nunes_Sem_Filtro" not in achou:
            achou["Nunes_Sem_Filtro"] = png
        elif "hqh" in nome and "NunesHqH" not in achou:
            achou["NunesHqH"] = png
        else:
            print(f"  PNG 9:16 com transparência sem canal identificado: {png}")
    for canal, png in achou.items():
        destino = P["molduras"] / CANAIS[canal]
        shutil.copy2(png, destino)
        print(f"  {canal}: {png} -> {destino}")
    faltam = [c for c in CANAIS if not (P["molduras"] / CANAIS[c]).exists()]
    if faltam:
        print(f"Faltam molduras para {faltam}. Renomeie os PNGs com 'semfiltro' ou 'hqh' no nome, "
              f"ou copie manualmente para {P['molduras']} com os nomes {list(CANAIS.values())}.")
        return 1
    return 0


def limite_cabecalho(png: Path) -> tuple[float, Path]:
    """Retorna (fração da altura onde termina o cabeçalho, PNG limpo com área inferior 100% transparente)."""
    from PIL import Image

    im = Image.open(png).convert("RGBA")
    a = im.getchannel("A")
    w, h = im.size
    px = a.load()
    fim = h
    for y in range(h):
        media = sum(px[x, y] for x in range(0, w, 4)) / len(range(0, w, 4))
        if media < 64:
            fim = y
            break
    # zera "poeira" quase invisível (alpha 1-2) abaixo do cabeçalho
    limpo = im.copy()
    alpha = limpo.getchannel("A")
    alpha.paste(0, (0, fim, w, h))
    limpo.putalpha(alpha)
    tmp = Path(tempfile.gettempdir()) / f"shorts_moldura_{png.stem}.png"
    limpo.save(tmp)
    return fim / h, tmp


# ----------------------------------------------------------------------------- baixar
def cmd_baixar(a) -> int:
    criar_pastas()
    print(AVISO_DIREITOS)
    arquivo_ok = P["historico"] / "yt_dlp_arquivo.txt"  # evita baixar 2x o mesmo vídeo
    antes = set(p.name for p in P["baixados"].iterdir())
    cmd = [sys.executable, "-m", "yt_dlp", a.url,
           "--playlist-items", f"1:{a.max}", "--ignore-errors", "--no-overwrites",
           "--download-archive", str(arquivo_ok),
           "-f", "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b", "--merge-output-format", "mp4",
           "--write-info-json", "--no-write-playlist-metafiles",
           "-o", str(P["baixados"] / "%(extractor_key)s_%(uploader_id|uploader|NA)s_%(id)s.%(ext)s"),
           "--print", "after_move:OK|%(id)s|%(webpage_url)s|%(filepath)s",
           "--sleep-requests", "1", "--retries", "3"]
    print("Baixando (pode demorar)…")
    r = run(cmd)
    ok = [l.split("|", 3) for l in r.stdout.splitlines() if l.startswith("OK|")]
    erros = [l for l in r.stderr.splitlines() if l.startswith("ERROR")]
    reg = ler_json(REG, {})
    for _, vid, url, caminho in ok:
        nome = Path(caminho).name
        reg.setdefault(nome, {})
        reg[nome].update({"origem": url, "baixado_em": agora(), "perfil": a.url})
    gravar_json(REG, reg)
    print(f"\nPedidos: até {a.max} | baixados agora: {len(ok)} | erros: {len(erros)}")
    for e in erros[:50]:
        print("  FALHOU:", e[:220])
    if not ok and not erros:
        print("Nenhum vídeo novo (talvez todos já tenham sido baixados antes).")
    if any("login" in e.lower() or "cookies" in e.lower() for e in erros):
        print("A plataforma exigiu login. Não contorno bloqueios: baixe manualmente o que você tiver "
              f"autorização e coloque em {P['baixados']}.")
    novos = set(p.name for p in P["baixados"].iterdir()) - antes
    print(f"Arquivos novos em {P['baixados']}: {len([n for n in novos if Path(n).suffix in VIDEO_EXT])}")
    print("Próximo passo: shorts.py triagem")
    return 0 if ok else 1



# ----------------------------------------------------------------------------- xingamentos (piii)
import unicodedata

def _norm_frase(t: str) -> str:
    return " ".join(_norm(x) for x in t.split() if _norm(x))


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9*]", "", t)

# palavra inteira (normalizada, sem acento) -> casa por regex completo
XINGA_PALAVRAS = [
    r"porr(a|as|inha)", r"caralh\w*", r"krl", r"desgrac\w*", r"merd\w*", r"put(a|as|o|os|aria|eiro)",
    r"fod\w*", r"fud\w*", r"cu", r"cuzao\w*", r"cuzinho", r"buceta\w*", r"boceta\w*", r"bct",
    r"cacete", r"arrombad\w*", r"viad\w*", r"bosta\w*", r"fdp", r"pqp", r"vsf", r"tnc", r"vtnc",
    r"piroca\w*", r"corno\w*", r"vagabund\w*", r"piranha\w*", r"babaca\w*",
    r"otari\w*", r"escrot\w*", r"cusao", r"caceta", r"\w*\*+\w*",   # whisper às vezes escreve p***
]
# expressões de várias palavras: o trecho INTEIRO recebe piii
_CU = r"(cu|cul|cuh|ku|kul|koo|qu)"
# expressões de várias palavras (regex por palavra, tolerante a erros da transcrição): trecho INTEIRO leva piii
XINGA_FRASES = [[r"toma(r)?", r"n(o|u)", r"(seu)?", _CU], [r"toma(r)?", r"n(o|u)", _CU],
                [r"vai", r"(se|si|te|ti)", r"(f|ph)(o|u)de(r)?"], [r"filh(o|a)", r"(da|de)", r"puta"],
                [r"fi", r"(da|de)", r"puta"], [r"puta", r"que", r"(pariu|o pariu|pario)"],
                [r"puta", r"merda"], [r"n(o|u)", _CU], [r"no", r"seu", _CU]]
XINGA_FRASES = [[f for f in fr if f != r"(seu)?"] for fr in XINGA_FRASES]
_XRE = re.compile("^(" + "|".join(XINGA_PALAVRAS) + ")$")
# palavras faladas que sugerem briga (só alerta)
BRIGA_FALA = ["briga", "porrada", "soco", "socos", "bate", "bateu", "apanha", "apanhou", "separa", "solta ele",
              "solta", "para de bater", "chama a policia", "mata", "pancada"]

_MODELO = None

def transcrever(video: Path) -> tuple[list[dict] | None, str]:
    """Retorna (palavras com tempos, texto). None se o motor de transcrição não estiver disponível."""
    global _MODELO
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return None, ""
    if _MODELO is None:
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        _MODELO = WhisperModel(os.environ.get("SHORTS_WHISPER", "small"), device="cpu", compute_type="int8")
    import numpy as np
    # decodifica com o ffmpeg do sistema (evita incompatibilidades do PyAV)
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "f32le", "-"], capture_output=True)
    if r.returncode != 0:
        return None, ""
    audio = np.frombuffer(r.stdout, dtype=np.float32)
    if audio.size < 1600:
        return [], ""
    try:
        segs, _ = _MODELO.transcribe(audio, language="pt", word_timestamps=True, vad_filter=True,
                                     condition_on_previous_text=False)
        segs = list(segs)
    except Exception as e:
        print(f"    (transcrição falhou: {e}) — marcado como áudio não verificado")
        return None, ""
    palavras, texto = [], []
    for sg in segs:
        texto.append(sg.text.strip())
        for w in sg.words or []:
            palavras.append({"p": w.word.strip(), "i": round(w.start, 2), "f": round(w.end, 2)})
    return palavras, " ".join(texto)


def achar_xingamentos(palavras: list[dict]) -> list[dict]:
    n = [_norm(w["p"]) for w in palavras]
    marcas, usado = [], set()
    for frase in XINGA_FRASES:
        k = len(frase)
        for i in range(len(n) - k + 1):
            if all(re.fullmatch(fr, t) for fr, t in zip(frase, n[i:i + k])) and \
                    not any(j in usado for j in range(i, i + k)):
                marcas.append({"palavra": " ".join(w["p"] for w in palavras[i:i + k]),
                               "i": palavras[i]["i"], "f": palavras[i + k - 1]["f"]})
                usado.update(range(i, i + k))
    for i, t in enumerate(n):
        if i not in usado and t and _XRE.match(t):
            marcas.append({"palavra": palavras[i]["p"], "i": palavras[i]["i"], "f": palavras[i]["f"]})
    return sorted(marcas, key=lambda m: m["i"])

# ----------------------------------------------------------------------------- triagem
def folha_de_quadros(video: Path, dur: float, destino: Path) -> bool:
    """12 quadros (grade 4x3) para revisão visual de brigas etc. (por você ou pelo Claude)."""
    n = 12
    passo = max(dur / (n + 1), 0.1)
    vf = f"fps=1/{passo:.3f},scale=220:-2,tile=4x3:padding=4:color=black"
    r = run(["ffmpeg", "-y", "-v", "error", "-ss", f"{passo/2:.2f}", "-i", str(video), "-vf", vf,
             "-frames:v", "1", "-q:v", "4", str(destino)])
    return r.returncode == 0 and destino.exists()


def cmd_triagem(_a) -> int:
    criar_pastas()
    reg = ler_json(REG, {})
    novos = 0
    for v in sorted(P["baixados"].iterdir()):
        if v.suffix.lower() not in VIDEO_EXT or v.name.endswith(".part"):
            continue
        info = reg.get(v.name, {})
        if info.get("status"):
            continue
        s = sondar(v)
        meta = {}
        ij = v.with_suffix(".info.json")
        if ij.exists():
            try:
                meta = json.loads(ij.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        texto = " ".join(str(meta.get(k, "")) for k in ("title", "description", "fulltitle")).lower()
        texto += " " + " ".join(meta.get("tags") or []).lower()
        alertas = sorted({cat for cat, palavras in SUSPEITAS.items() if any(p in texto for p in palavras)})
        musica = " — ".join(x for x in (meta.get("track"), meta.get("artist")) if x)
        info.update({
            "origem": info.get("origem") or meta.get("webpage_url") or "manual (colocado na pasta)",
            "duracao": s.get("duracao"), "resolucao": f"{s.get('largura')}x{s.get('altura')}",
            "tem_audio": s.get("tem_audio"), "alertas_texto": alertas,
            "musica_informada": musica or "nenhuma informada (isso NÃO prova que não há música protegida)",
            "direitos": "não verificado",
            "registrado_em": agora(),
        })
        if not s["ok"]:
            info.update({"status": "erro", "motivo": s["erro"]})
            reg[v.name] = info
            print(f"  ERRO  {v.name}: {s['erro']}")
            continue
        # cópia para revisão; o original em baixados/ fica intacto
        shutil.copy2(v, P["revisao"] / v.name)
        folha_de_quadros(v, s["duracao"], P["revisao"] / f"{v.stem}_quadros.jpg")
        # áudio: transcrição com tempos de cada palavra -> xingamentos recebem piii na compilação
        info["bips"], info["fala"] = [], ""
        if s["tem_audio"]:
            palavras, texto = transcrever(v)
            if palavras is None:
                info["audio_verificado"] = False
            else:
                info["audio_verificado"] = True
                info["fala"] = texto
                info["bips"] = achar_xingamentos(palavras)
                (P["revisao"] / f"{v.stem}_fala.txt").write_text(texto + "\n", encoding="utf-8")
                tn = " " + _norm_frase(texto) + " "
                if any(" " + _norm_frase(b) + " " in tn for b in BRIGA_FALA):
                    alertas = sorted(set(alertas) | {"briga (pela fala)"})
        else:
            info["audio_verificado"] = True
        info["alertas_texto"] = alertas
        briga = any(a_.startswith("briga") for a_ in alertas)
        info["status"] = "revisao"
        info["triagem"] = ("revisão necessária — imagem NÃO analisada automaticamente (veja _quadros.jpg)"
                           + ("" if info.get("audio_verificado") else "; áudio NÃO transcrito"))
        if alertas:
            info["triagem"] = "ALERTA (" + ", ".join(alertas) + ") — " + info["triagem"]
        if briga and "briga/violência" in alertas:
            # regra do canal: briga não entra. Título/hashtag de briga -> rejeitado (arquivo continua em revisao/)
            info.update({"status": "rejeitado", "motivo": "briga (título/descrição/hashtag)",
                         "rejeitado_em": agora()})
        reg[v.name] = info
        novos += 1
        xs = ", ".join(b["palavra"] for b in info["bips"])
        print(f"  {v.name}: {s['duracao']:.1f}s {info['resolucao']} áudio={'sim' if s['tem_audio'] else 'NÃO'}"
              f"{'  ALERTA: ' + ', '.join(alertas) if alertas else ''}"
              f"{'  PIII: ' + xs if xs else ''}"
              f"{'  -> REJEITADO (briga)' if info['status'] == 'rejeitado' else ''}")
    gravar_json(REG, reg)
    gerar_relatorio_revisao(reg)
    print(f"\n{novos} vídeo(s) novos em {P['revisao']} — todos marcados como 'revisão necessária'.")
    print("Assista (ou veja os *_quadros.jpg) e depois: shorts.py aprovar <nome> ...  |  shorts.py aprovar todos")
    return 0


def gerar_relatorio_revisao(reg: dict) -> None:
    linhas = ["# Vídeos aguardando revisão", "", AVISO_DIREITOS, ""]
    for nome, i in sorted(reg.items()):
        if i.get("status") != "revisao":
            continue
        piii = ", ".join(f"{b['palavra']} ({b['i']}s)" for b in i.get("bips", []))
        if not piii:
            piii = "nenhum xingamento ouvido" if i.get("audio_verificado") else "áudio não transcrito"
        linhas.append(f"- **{nome}** — {i.get('duracao')}s, {i.get('resolucao')}, áudio: "
                      f"{'sim' if i.get('tem_audio') else 'não'}\n  - origem: {i.get('origem')}\n"
                      f"  - triagem: {i.get('triagem')}\n  - música informada: {i.get('musica_informada')}\n"
                      f"  - piii em: {piii}\n"
                      f"  - fala: {i.get('fala', '')[:300]}")
    rej = [(n, i) for n, i in sorted(reg.items()) if i.get("status") == "rejeitado"]
    if rej:
        linhas += ["", "# Rejeitados (não entram nas compilações; arquivos NÃO foram apagados)", ""]
        linhas += [f"- {n}: {i.get('motivo', '')}" for n, i in rej]
    (P["revisao"] / "LEIA_revisao.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def achar(reg: dict, ident: str) -> str | None:
    if ident in reg:
        return ident
    c = [n for n in reg if ident in n]
    return c[0] if len(c) == 1 else None


def cmd_aprovar(a) -> int:
    reg = ler_json(REG, {})
    alvos = [n for n, i in reg.items() if i.get("status") == "revisao"] if a.ids == ["todos"] else a.ids
    for ident in alvos:
        nome = achar(reg, ident)
        if not nome or reg[nome].get("status") != "revisao":
            print(f"  ignorado: {ident} (não está em revisão)")
            continue
        src = P["revisao"] / nome
        if src.exists():
            shutil.move(src, P["aprovados"] / nome)  # move a CÓPIA; o original segue em baixados/
        elif not (P["aprovados"] / nome).exists():
            shutil.copy2(P["baixados"] / nome, P["aprovados"] / nome)
        reg[nome].update({"status": "aprovado", "aprovado_em": agora()})
        print(f"  aprovado: {nome}")
    gravar_json(REG, reg)
    gerar_relatorio_revisao(reg)
    return 0


def cmd_rejeitar(a) -> int:
    reg = ler_json(REG, {})
    for ident in a.ids:
        nome = achar(reg, ident)
        if nome:
            reg[nome].update({"status": "rejeitado", "rejeitado_em": agora(),
                              "motivo": a.motivo or reg[nome].get("motivo", "rejeitado na revisão")})
            print(f"  rejeitado: {nome} (nenhum arquivo apagado)")
    gravar_json(REG, reg)
    gerar_relatorio_revisao(reg)
    return 0


# ----------------------------------------------------------------------------- compilar
def codificar_trecho(video: Path, info: dict, moldura: Path, frac: float, W: int, H: int, saida: Path,
                     crf: int) -> tuple[bool, str]:
    topo = int(round(frac * H / 2) * 2)
    AH = H - topo
    vf = (f"[0:v]scale={W}:{AH}:force_original_aspect_ratio=increase:flags=lanczos,"
          f"crop={W}:{AH},setsar=1,fps=30,"
          "eq=contrast=1.03:saturation=1.05,"          # ajuste leve de cor
          "unsharp=5:5:0.25:5:5:0.0[v];"              # nitidez bem suave
          f"color=c=black:s={W}x{H}:r=30[bg];"
          f"[bg][v]overlay=0:{topo}:shortest=1[b];"
          f"[1:v]scale={W}:{H}:flags=lanczos,format=rgba[m];"
          "[b][m]overlay=0:0:format=auto,format=yuv420p[out]")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-loop", "1", "-i", str(moldura)]
    if info["tem_audio"]:
        base = "[0:a]aresample=44100,aformat=sample_rates=44100:channel_layouts=stereo"
        bips = [(max(0.0, b["i"] - 0.06), b["f"] + 0.06) for b in info.get("bips", [])]
        if bips:  # piii: silencia a palavra e toca um tom de 1 kHz por cima
            cond = "+".join(f"between(t,{x:.2f},{y:.2f})" for x, y in bips)
            vf += (f";{base},volume=0:enable='{cond}'[a0];"
                   f"sine=f=1000:r=44100,aformat=sample_rates=44100:channel_layouts=stereo,"
                   f"volume=0.35,volume=0:enable='not({cond})'[tom];"
                   "[a0][tom]amix=inputs=2:duration=first:normalize=0[aout]")
        else:
            vf += f";{base}[aout]"
        amap = ["-map", "[aout]"]
    else:  # sem áudio: silêncio, para a compilação não quebrar
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        amap = ["-map", "2:a"]
    cmd += ["-filter_complex", vf, "-map", "[out]", *amap, "-t", f"{info['duracao']:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
            "-maxrate", "4M" if W == 720 else "8M", "-bufsize", "8M" if W == 720 else "16M", "-profile:v", "high",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-video_track_timescale", "30000", str(saida)]
    r = run(cmd)
    return r.returncode == 0, r.stderr.strip()[-400:]


def corte_percentual(w: int, h: int, W: int, AH: int) -> str:
    esc = max(W / w, AH / h)
    sobra_w = (w * esc - W) / (w * esc) * 100
    sobra_h = (h * esc - AH) / (h * esc) * 100
    if sobra_w > 0.5:
        return f"laterais: {sobra_w:.0f}% da largura cortada (metade de cada lado)"
    if sobra_h > 0.5:
        return f"topo/base: {sobra_h:.0f}% da altura cortada (metade em cima, metade embaixo)"
    return "sem corte"


def verificar_saida(arq: Path, dur_esperada: float, topo_frac: float) -> list[str]:
    probs = []
    s = sondar(arq)
    if not s["ok"]:
        return [f"não abre: {s['erro']}"]
    if not s["tem_audio"]:
        probs.append("sem faixa de áudio")
    if abs(s["duracao"] - dur_esperada) > 1.0:
        probs.append(f"duração {s['duracao']:.1f}s difere do esperado {dur_esperada:.1f}s")
    # imagem não-preta na área do vídeo
    y = int(s["altura"] * (topo_frac + 0.05))
    r = run(["ffmpeg", "-v", "error", "-ss", f"{s['duracao']/2:.2f}", "-i", str(arq), "-frames:v", "1",
             "-vf", f"crop=iw:ih-{y}:0:{y},signalstats,metadata=print:key=lavfi.signalstats.YAVG",
             "-f", "null", "-"])
    m = re.search(r"YAVG=([\d.]+)", r.stderr + r.stdout)
    if m and float(m.group(1)) < 8:
        probs.append("área do vídeo parece toda preta no meio da compilação")
    return probs


def cmd_compilar(a) -> int:
    criar_pastas()
    W, H = (720, 1280) if a.resolucao == 720 else (1080, 1920)
    crf = 22 if a.resolucao == 720 else 21
    molduras = {}
    for canal, f in CANAIS.items():
        png = P["molduras"] / f
        if not png.exists():
            print(f"Moldura faltando: {png}. Rode: shorts.py molduras")
            return 1
        molduras[canal] = limite_cabecalho(png)
    reg = ler_json(REG, {})
    comps = ler_json(COMP, [])
    usados = {n for c in comps for n in c["videos"]}
    disponiveis = [n for n, i in sorted(reg.items(), key=lambda kv: kv[1].get("aprovado_em", ""))
                   if i.get("status") == "aprovado" and n not in usados and (P["aprovados"] / n).exists()]
    numero = a.numero or (max([c["numero"] for c in comps], default=0) + 1)
    if any(c["numero"] == numero for c in comps):
        print(f"A compilação #{numero} já existe no histórico. Use outro número.")
        return 1
    escolhidos, total = [], 0.0
    for n in disponiveis:
        if total >= a.meta:
            break
        escolhidos.append(n)
        total += reg[n]["duracao"]  # o vídeo entra INTEIRO, mesmo que passe da meta
    if not escolhidos:
        print("Nenhum vídeo aprovado e ainda não usado. Rode triagem/aprovar primeiro.")
        return 1
    if total < a.meta and not a.permitir_curta:
        print(f"Só há {total:.1f}s de vídeos aprovados não usados (meta {a.meta}s). "
              "Aprove mais vídeos ou rode com --permitir-curta.")
        return 1

    print(AVISO_DIREITOS)
    print(f"\nCompilação #{numero}: {len(escolhidos)} vídeo(s), {total:.1f}s, {W}x{H}")
    resultado = {}
    with tempfile.TemporaryDirectory(prefix="shorts_") as td:
        td = Path(td)
        avisos_corte = {}
        for canal, (frac, moldura) in molduras.items():
            AH = H - int(round(frac * H / 2) * 2)
            partes = []
            for i, n in enumerate(escolhidos):
                info = reg[n]
                w, h = map(int, info["resolucao"].split("x"))
                avisos_corte[n] = corte_percentual(w, h, W, AH)
                seg = td / f"{canal}_{i:03d}.mp4"
                ok, err = codificar_trecho(P["aprovados"] / n, info, moldura, frac, W, H, seg, crf)
                if not ok:
                    print(f"  FALHOU ao processar {n}: {err}")
                    print("  Nada foi gravado no histórico. Rejeite esse vídeo e tente de novo.")
                    return 1
                partes.append(seg)
                print(f"  [{canal}] {i+1}/{len(escolhidos)} {n}")
            lista = td / f"{canal}.txt"
            lista.write_text("".join(f"file '{p}'\n" for p in partes))
            destino = P["prontos"] / canal / f"compilacao_{numero:02d}_{canal}_{W}x{H}.mp4"
            r = run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                     "-c", "copy", "-movflags", "+faststart", str(destino)])
            if r.returncode != 0:
                print(f"  FALHOU ao juntar {canal}: {r.stderr[-300:]}")
                return 1
            probs = verificar_saida(destino, total, frac)
            resultado[canal] = {"arquivo": str(destino), "problemas": probs}
            print(f"  -> {destino}  {'OK' if not probs else 'PROBLEMAS: ' + '; '.join(probs)}")
    if any(r["problemas"] for r in resultado.values()):
        print("Houve problemas; o histórico NÃO foi atualizado.")
        return 1
    comps.append({"numero": numero, "data": agora(), "videos": escolhidos, "duracao": round(total, 2),
                  "resolucao": f"{W}x{H}", "arquivos": {c: r["arquivo"] for c, r in resultado.items()},
                  "cortes": avisos_corte, "origens": {n: reg[n].get("origem") for n in escolhidos}})
    gravar_json(COMP, comps)
    for n in escolhidos:
        reg[n].update({"status": "usado", "compilacao": numero})
    gravar_json(REG, reg)
    print("\nEnquadramento (nada da DURAÇÃO foi cortado; só bordas da imagem, quando necessário):")
    for n, c in avisos_corte.items():
        print(f"  {n}: {c}")
    print(f"\nCompilação #{numero} registrada no histórico ({COMP}). Não publiquei nada.")
    return 0


def cmd_status(_a) -> int:
    reg = ler_json(REG, {})
    comps = ler_json(COMP, [])
    cont = {}
    for i in reg.values():
        cont[i.get("status", "baixado")] = cont.get(i.get("status", "baixado"), 0) + 1
    print(f"Pasta: {B}")
    print("Vídeos por status:", cont or "nenhum")
    livres = sum(i["duracao"] for i in reg.values() if i.get("status") == "aprovado")
    print(f"Aprovados ainda não usados: {livres:.1f}s")
    for c in comps:
        print(f"  #{c['numero']}  {c['data']}  {len(c['videos'])} vídeos  {c['duracao']}s")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("verificar").set_defaults(f=cmd_verificar)
    m = sp.add_parser("molduras"); m.add_argument("--pasta"); m.set_defaults(f=cmd_molduras)
    b = sp.add_parser("baixar"); b.add_argument("url"); b.add_argument("--max", type=int, default=42)
    b.set_defaults(f=cmd_baixar)
    sp.add_parser("triagem").set_defaults(f=cmd_triagem)
    ap_ = sp.add_parser("aprovar"); ap_.add_argument("ids", nargs="+"); ap_.set_defaults(f=cmd_aprovar)
    rj = sp.add_parser("rejeitar"); rj.add_argument("ids", nargs="+"); rj.add_argument("--motivo", default=""); rj.set_defaults(f=cmd_rejeitar)
    c = sp.add_parser("compilar")
    c.add_argument("--resolucao", type=int, choices=[720, 1080], default=720)
    c.add_argument("--meta", type=float, default=70.0)
    c.add_argument("--numero", type=int)
    c.add_argument("--permitir-curta", action="store_true")
    c.set_defaults(f=cmd_compilar)
    sp.add_parser("status").set_defaults(f=cmd_status)
    a = ap.parse_args()
    if getattr(a, "max", 42) > 42:
        print("Limite: 42 vídeos por pedido.")
        a.max = 42
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
