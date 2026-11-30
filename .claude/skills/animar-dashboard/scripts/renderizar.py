"""Render autônomo de um painel e de seu mascote, em MP4 ou em PNG transparente."""
import argparse
import array
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from ambiente import conferir, publicar

def som(eventos, duracao, destino):
    hz = 44100
    trilha = array.array('f', [0.0]) * round(hz * duracao)

    def nota(inicio, tempo, grave, agudo, volume):
        pos = round(inicio * hz)
        n = round(tempo * hz)
        fase = 0
        for i in range(n):
            if pos + i >= len(trilha):
                break
            p = i / n
            fase += 2 * math.pi * (grave + (agudo - grave) * p) / hz
            env = min(1, i / (hz * 0.007)) * (1 - p) ** 2.5
            trilha[pos + i] += volume * math.sin(fase) * env
    for t, f, d in eventos:
        nota(t, d, f, f * 1.15, 0.22)
    buf = array.array('h', (round(max(-1, min(1, v)) * 32767) for v in trilha))
    if sys.byteorder != 'little':
        buf.byteswap()
    with wave.open(str(destino), 'wb') as wav:
        wav.setparams((1, 2, hz, 0, 'NONE', 'not compressed'))
        wav.writeframes(buf.tobytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument('--teste', action='store_true', help='Renderizar o painel de demonstração')
    grupo.add_argument('--dados', type=Path, help='JSON de um painel próprio')
    grupo.add_argument('--pose', choices=['repouso', 'toque', 'apontar', 'comemorar'])
    grupo.add_argument('--diagnostico', action='store_true')
    parser.add_argument('--saida', type=Path)
    parser.add_argument('--cenario', choices=['bancada', 'central'], default='bancada')
    parser.add_argument('--motion', action='store_true', help='Usar tipografia animada, pop-up e cortes de motion graphics')
    parser.add_argument('--largura', type=int, choices=[540, 720, 1080], default=720)
    args = parser.parse_args()
    exe = conferir()
    from painel import Episodio, Filme, ATIVOS
    from mascote import Pico
    from PIL import Image
    if args.diagnostico:
        print('Pillow e FFmpeg disponíveis. H.264 e AAC confirmados.')
        return
    ep = Episodio(args.dados or ATIVOS / 'exemplo.json')
    if args.saida is None:
        parser.error('Indique --saida com o caminho do MP4 ou PNG.')
    out = args.saida.resolve()
    sufixo = '.png' if args.pose else '.mp4'
    if out.suffix.lower() != sufixo:
        raise ValueError('Use a extensão ' + sufixo)
    if out.exists():
        raise ValueError('A saída já existe. Use outro nome.')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.painel-', dir=out.parent) as pasta:
        pasta = Path(pasta)
        tmp = pasta / ('render' + sufixo)
        if args.pose:
            escala = 2
            im = Image.new('RGBA', (332 * escala, 390 * escala))
            flags = [float(args.pose == p) for p in ('toque', 'apontar', 'comemorar')]
            if args.motion:
                from droid import Droid
                toque, apontar, alegria = flags
                Droid(ATIVOS / 'droid').desenhar(
                    im, 3.45, complex(28,85), escala, sinal=toque,
                    alegria=alegria, olhar=-max(toque, apontar)
                )
            else:
                Pico(ATIVOS / 'pico').desenhar(im, 3.45, 0j, escala, *flags)
            im.save(tmp, 'PNG')
            publicar(tmp, out)
            print(out)
            return
        if args.motion:
            from motion import FilmeMotion
            filme = FilmeMotion(ep, args.largura, args.cenario)
        else:
            filme = Filme(ep, args.largura, args.cenario)
        fx = pasta / 'batidas.wav'
        eventos = [(ep.abre, 460, 0.11), (ep.abre + 0.21, 720, 0.12)]
        eventos.extend((t, 480 + i * 46, 0.13) for i, t in enumerate(ep.batidas))
        eventos.extend([(ep.revela + 0.16, 630, 0.14), (ep.revela + 0.36, 840, 0.23)])
        if args.motion:
            eventos.extend([(0.09, 149, .20), (.34, 200, .14), (ep.batidas[0]-.125, 220, .19)])
            eventos.extend((tempo-.035, 160+20*i, .14) for i, tempo in enumerate(ep.batidas))
            eventos.extend([(filme.abre_resultado, 196, .22), (filme.abre_resultado+.90, 742, .12)])
        som(eventos, ep.duracao, fx)
        cmd=[exe,"-nostdin","-hide_banner","-loglevel","error","-filter_threads","2",
             "-f","rawvideo","-pix_fmt","rgb24","-video_size",f"{filme.w}x{filme.h}","-framerate","30","-i","pipe:0",
             "-i",str(fx),"-map","0:v:0","-map","1:a:0","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1",
             "-c:v","libx264","-crf","17","-preset","veryfast","-threads","3","-colorspace","bt709","-color_primaries","bt709",
             "-color_trc","bt709","-c:a","aac","-b:a","96k","-movflags","+faststart",str(tmp)]
        with (pasta / 'log').open('w+b') as log:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
            try:
                for i in range(ep.nquadros):
                    proc.stdin.write(filme.quadro(i / 30).tobytes())
                proc.stdin.close()
                if proc.wait() != 0:
                    raise BrokenPipeError()
            except BrokenPipeError:
                proc.wait()
                log.seek(0)
                raise RuntimeError(log.read().decode(errors='replace')[-1600:]) from None
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        verificar=[exe,"-nostdin","-hide_banner","-loglevel","error","-xerror","-i",str(tmp),"-map","0:v:0","-map","0:a:0",
                   "-progress","pipe:1","-nostats","-f","null","-"]
        rel = subprocess.run(verificar, capture_output=True, text=True)
        contagens = [int(l.split('=', 1)[1]) for l in rel.stdout.splitlines() if l.startswith('frame=')]
        if rel.returncode or not contagens or contagens[-1] != ep.nquadros:
            raise RuntimeError('A validação integral do MP4 falhou. ' + rel.stderr[-800:])
        publicar(tmp, out)
        print(json.dumps({"arquivo":str(out),"quadros":ep.nquadros,"segundos":ep.duracao,"fps":30,
                          "largura":filme.w,"altura":filme.h,"antes":str(ep.antes),"depois":str(ep.depois),
                          "variacao":str(ep.total),"fonte":ep.origem},ensure_ascii=False))

if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print('Renderização interrompida. ' + str(exc), file=sys.stderr)
        sys.exit(1)
