"""Montagem ou conferência de um vídeo vertical de dados, sem credenciais."""
import argparse
import json
import math
import re
import shutil
import subprocess as sp
import sys
import tempfile
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
from ambiente import conferir as ambiente, publicar

FPS = 30


def executar(cmd):
    r = sp.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-1700:] or 'A operação de vídeo falhou.')
    return r.stdout

def segundos(q):
    return format(q / FPS, '.9f')

def quadro(v):
    try:
        n = Decimal(str(v))
    except InvalidOperation:
        raise ValueError('Tempo inválido.') from None
    if not n.is_finite() or n < 0:
        raise ValueError('Tempo inválido.')
    return int((n * FPS).to_integral_value(rounding=ROUND_HALF_UP))

def tempo(v):
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None

def taxa(v):
    try:
        return float(Fraction(v))
    except (ValueError, TypeError, ZeroDivisionError):
        return None

def sondar(exe, arquivo):
    if not arquivo.is_file():
        raise ValueError('Arquivo ausente: ' + str(arquivo))
    ffprobe = shutil.which('ffprobe')
    if ffprobe:
        info = json.loads(executar([ffprobe, '-v', 'error', '-protocol_whitelist', 'file', '-show_streams', '-show_format', '-of', 'json', str(arquivo)]))
        vv = next((s for s in info['streams'] if s['codec_type'] == 'video'), {})
        aa = next((s for s in info['streams'] if s['codec_type'] == 'audio'), {})
        return {"largura":vv.get("width"),"altura":vv.get("height"),"fps":taxa(vv.get("avg_frame_rate")),
                "video":vv.get("codec_name"),"audio":aa.get("codec_name"),"segundos_video":tempo(vv.get("duration")),
                "segundos_audio":tempo(aa.get("duration")),"segundos_arquivo":tempo(info["format"].get("duration"))}
    # O executável do imageio-ffmpeg funciona sem FFprobe. Leia só a descrição de entrada.
    r = sp.run([exe, '-nostdin', '-hide_banner', '-protocol_whitelist', 'file', '-i', str(arquivo)], capture_output=True, text=True)
    desc = r.stderr.split('At least one output file')[0]
    d = re.search('Duration:\\s*(\\d+):(\\d+):([\\d.]+)', desc)
    dur = int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else None
    v=re.search(r"Stream #[^\n]+?Video:\s*(\w+)([^\n]*)",desc)
    a=re.search(r"Stream #[^\n]+?Audio:\s*(\w+)",desc)
    size = re.search('(?<!\\w)(\\d{2,5})x(\\d{2,5})(?!\\w)', v[2]) if v else None
    hz = re.search('([\\d.]+) fps', v[2]) if v else None
    return {"largura":int(size[1]) if size else None,"altura":int(size[2]) if size else None,
            "fps":float(hz[1]) if hz else None,"video":v[1] if v else None,"audio":a[1] if a else None,
            "segundos_arquivo":dur,"segundos_video":None,"segundos_audio":None}

def auditar(exe, arquivo):
    resumo = sondar(exe, arquivo)
    if not resumo['video']:
        raise ValueError('O arquivo precisa conter uma faixa de vídeo.')
    log=executar([exe,"-nostdin","-hide_banner","-v","error","-xerror","-threads","3","-protocol_whitelist","file","-i",str(arquivo),
                  "-map","0:v:0","-map","0:a:0?","-vsync","0","-nostats","-progress","pipe:1","-f","null","-"])
    cont = [int(l.split('=', 1)[1]) for l in log.splitlines() if l.startswith('frame=')]
    if not cont or cont[-1] < 1:
        raise ValueError('Nenhum quadro decodificado.')
    resumo['quadros'] = cont[-1]
    if not resumo['segundos_video'] and resumo['fps']:
        resumo['segundos_video'] = cont[-1] / resumo['fps']
    return resumo

def montar(exe, plano, saida):
    if saida.exists():
        raise ValueError('A saída já existe. Escolha outro nome.')
    if saida.suffix.lower() != '.mp4':
        raise ValueError('Use uma saída .mp4.')
    dados = json.loads(plano.read_text(encoding='utf-8-sig'))
    cenas = dados['planos']
    w = dados.get('largura', 720)
    if not isinstance(cenas, list) or not cenas:
        raise ValueError('Inclua ao menos um plano.')
    if w not in (540, 720, 1080):
        raise ValueError('Use largura 540, 720 ou 1080.')
    h = w * 16 // 9
    dirs = plano.resolve().parent
    entrada = [exe, '-nostdin', '-hide_banner', '-v', 'error', '-filter_complex_threads', '2']
    filtros = []
    total = 0
    vprev = ''
    aprev = ''
    for i, p in enumerate(cenas):
        arq = (dirs / p['arquivo']).resolve()
        if arq == saida:
            raise ValueError('Guarde a edição em um arquivo diferente dos originais.')
        inf = sondar(exe, arq)
        if not inf['video']:
            raise ValueError('Plano sem vídeo: ' + str(arq))
        dur = inf['segundos_video'] or inf['segundos_arquivo']
        fim = p.get('ate', dur)
        if fim is None:
            raise ValueError("Defina 'ate' neste plano.")
        ini = quadro(p.get('de', 0))
        limit = quadro(fim)
        n = limit - ini
        if n < 1 or (dur is not None and limit > quadro(dur) + 1):
            raise ValueError(f'Intervalo fora do plano {i + 1}.')
        entrada += ['-threads', '2', '-protocol_whitelist', 'file', '-i', str(arq)]
        filtros.append(f"[{i}:v:0]setpts=PTS-STARTPTS,fps=30,trim=start_frame={ini}:end_frame={limit},setpts=PTS-STARTPTS,"
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos:out_color_matrix=bt709,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x132d32,setsar=1,format=yuv420p,fps=30,settb=1/30[v{i}]")
        if inf['audio']:
            filtros.append(f"[{i}:a:0]aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo,"
                f"atrim=start_sample={ini*1600}:end_sample={limit*1600},asetpts=PTS-STARTPTS,apad,atrim=end_sample={n*1600}[a{i}]")
        else:
            filtros.append(f'anullsrc=r=48000:cl=stereo,atrim=end_sample={n * 1600},asetpts=PTS-STARTPTS[a{i}]')
        modo = p.get('entrada', 'corte')
        if modo not in ('corte', 'dissolver'):
            raise ValueError('entrada precisa ser corte ou dissolver.')
        if i == 0:
            if modo != 'corte':
                raise ValueError('O primeiro plano abre em corte.')
            total = n
            vprev = 'v0'
            aprev = 'a0'
            ultimo = n
            last_overlap = 0
            continue
        novo_v = f'mv{i}'
        novo_a = f'ma{i}'
        if modo == 'corte':
            filtros.append(f'[{vprev}][{aprev}][v{i}][a{i}]concat=n=2:v=1:a=1[cv{i}][{novo_a}]')
            filtros.append(f'[cv{i}]fps=30,settb=1/30[{novo_v}]')
            overlap = 0
        else:
            overlap = p.get('quadros', 8)
            if not isinstance(overlap, int) or overlap < 1 or overlap >= min(ultimo - last_overlap, n):
                raise ValueError('A dissolução deve caber nas partes exclusivas dos dois planos.')
            filtros.append(f"[{vprev}][v{i}]xfade=transition=fade:duration={segundos(overlap)}:offset={segundos(total-overlap)},"
                           f"format=yuv420p,settb=1/30[{novo_v}]")
            filtros.append(f'[{aprev}][a{i}]acrossfade=ns={overlap * 1600}:c1=tri:c2=tri[{novo_a}]')
        total += n - overlap
        ultimo = n
        last_overlap = overlap
        vprev = novo_v
        aprev = novo_a
    if dados.get('voz'):
        voz = (dirs / dados['voz']).resolve()
        if voz == saida:
            raise ValueError('Escolha uma saída diferente da voz.')
        inf = sondar(exe, voz)
        dur = inf['segundos_audio'] or inf['segundos_arquivo']
        if not inf['audio'] or dur is None:
            raise ValueError('Não foi possível medir a narração.')
        if dur > float(segundos(total)) + 0.006:
            raise ValueError('A narração excede a montagem. Ajuste os planos para manter a fala inteira.')
        entrada += ['-protocol_whitelist', 'file', '-i', str(voz)]
        filtros+=[f"[{aprev}]volume=0.40[fx]",f"[{len(cenas)}:a:0]aresample=48000,aformat=channel_layouts=stereo,apad[voz]",
                  f"[fx][voz]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96:latency=1[mix]"]
        aprev = 'mix'
    saida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.edicao-', dir=saida.parent) as d:
        out = Path(d) / 'filme.mp4'
        cmd=entrada+["-filter_complex",";".join(filtros),"-map",f"[{vprev}]","-map",f"[{aprev}]","-c:v","libx264",
          "-profile:v","high","-pix_fmt","yuv420p","-preset","veryfast","-crf","17","-threads","3","-color_range","tv",
          "-color_primaries","bt709","-colorspace","bt709","-color_trc","bt709","-c:a","aac","-ar","48000","-b:a","128k",
          "-movflags","+faststart","-t",segundos(total),str(out)]
        executar(cmd)
        info = auditar(exe, out)
        if info['quadros'] != total:
            raise RuntimeError(f"A montagem gerou {info['quadros']} quadros; o plano prevê {total}.")
        publicar(out, saida)
    return info

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='acao', required=True)
    d = subs.add_parser('diagnostico')
    c = subs.add_parser('conferir')
    c.add_argument('video', type=Path)
    c.add_argument('--segundos', type=float)
    c.add_argument('--fps', type=float)
    c.add_argument('--largura', type=int)
    c.add_argument('--altura', type=int)
    c.add_argument('--exigir-audio', action='store_true')
    m = subs.add_parser('montar')
    m.add_argument('--plano', type=Path, required=True)
    m.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args()
    exe = ambiente(desenho=False)
    if args.acao == 'diagnostico':
        print('FFmpeg disponível, com H.264 e AAC.')
        return
    if args.acao == 'montar':
        res = montar(exe, args.plano, args.saida.resolve())
    else:
        res = auditar(exe, args.video)
        for campo in ('largura', 'altura', 'fps'):
            val = getattr(args, campo)
            if val is not None and (res[campo] is None or abs(val - res[campo]) > 0.001):
                raise ValueError(f'{campo}: esperado {val}, medido {res[campo]}.')
        if args.segundos is not None:
            s = res['segundos_video']
            if s is None or abs(s - args.segundos) > 0.5 / (res['fps'] or FPS) + 0.001:
                raise ValueError(f'Duração esperada {args.segundos} s, medida {s} s.')
        if args.exigir_audio and (not res['audio']):
            raise ValueError('Faixa de áudio ausente.')
    print(json.dumps(res, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print('Edição interrompida. ' + str(exc), file=sys.stderr)
        sys.exit(1)
