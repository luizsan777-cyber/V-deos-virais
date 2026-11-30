"""Pico, marionete 2D. Transformações de cabeça, mãos e articulações compartilham pivôs."""
from pathlib import Path
import cmath
import json
import math
from PIL import Image

def limitar(x, lo=0, hi=1):
    return min(hi, max(lo, x))

def fase(t, a, b):
    u = limitar((t - a) / (b - a))
    return u * u * (3 - 2 * u)

def mistura(a, b, p):
    return a + (b - a) * p

def pico(t, a, b, c, d):
    return fase(t, a, b) * (1 - fase(t, c, d))

class Transformacao:
    def __init__(self, z=1 + 0j, pos=0j):
        self.z, self.pos = (z, pos)

    def junto(self, filho):
        return Transformacao(self.z * filho.z, self.pos + self.z * filho.pos)

def local(pivo, grau=0, esc=1, mover=0j):
    z = esc * cmath.exp(1j * math.radians(grau))
    return Transformacao(z, pivo - z * pivo + mover)

class Pico:
    def __init__(self, pasta):
        d = Path(pasta)
        atlas = Image.open(d / 'pecas.png').convert('RGBA')
        ficha = json.loads((d / 'pecas.json').read_text(encoding='utf-8'))
        self.original = ficha['escala']
        self.pecas = {}
        for nome, valor in ficha['pecas'].items():
            x, y, w, h = valor['atlas']
            self.pecas[nome] = (atlas.crop((x, y, x + w, y + h)), complex(*valor['origem']))

    def peca(self, tela, nome, matriz):
        img, origem = self.pecas[nome]
        escala = matriz.z / self.original
        origem_tela = matriz.pos + matriz.z * origem
        cantos = [origem_tela + escala * z for z in (0, img.width, 1j * img.height, complex(*img.size))]
        x = max(0, math.floor(min((v.real for v in cantos))) - 1)
        y = max(0, math.floor(min((v.imag for v in cantos))) - 1)
        x1 = min(tela.width, math.ceil(max((v.real for v in cantos))) + 1)
        y1 = min(tela.height, math.ceil(max((v.imag for v in cantos))) + 1)
        if x >= x1 or y >= y1:
            return
        inv = 1 / escala
        o = (complex(x, y) - origem_tela) * inv
        tmp=img.transform((x1-x,y1-y),Image.Transform.AFFINE,
                         (inv.real,-inv.imag,o.real,inv.imag,inv.real,o.imag),
                         Image.Resampling.BICUBIC)
        if tela.mode == 'RGBA':
            tela.alpha_composite(tmp, (x, y))
        else:
            tela.paste(tmp, (x, y), tmp.getchannel('A'))

    def desenhar(self, tela, t, origem, escala, toque=0, aponta=0, alegria=0, olhar=0, salto=0):
        # Os pés ficam firmes durante a respiração. O pequeno salto tem impulso e pouso próprios.
        base = Transformacao(escala, origem - 1j * salto * escala)
        respiracao = math.sin(t * 2.4)
        passo = local(164 + 340j, 0, mover=complex(0, 0))
        for n in ['perna-fundo', 'perna-frente']:
            self.peca(tela, n, base.junto(passo))
        corpo=base.junto(local(182+310j,-2.8*toque-1.1*aponta+.75*respiracao,1,
                              complex(-1.8*toque,1.5*respiracao+2.6*toque)))
        self.peca(tela, 'braco-fundo', corpo.junto(local(235 + 236j, -5 * alegria)))
        self.peca(tela, 'corpo', corpo)
        cab = corpo.junto(local(188 + 207j, 3.9 * toque - 4.4 * aponta - 5.4 * alegria + 0.54 * respiracao))
        self.peca(tela, 'orelha-fundo', cab)
        self.peca(tela, 'cabeca', cab)
        self.peca(tela, 'orelha-frente', cab.junto(local(207 + 119j, -7 * alegria + 1.6 * respiracao)))
        self.peca(tela, 'oculos', cab)
        piscou = any((abs(t - u) < 0.062 for u in (0.63, 2.5, 5.36, 7.76, 10.43)))
        if piscou:
            self.peca(tela, 'palpebra', cab)
        else:
            self.peca(tela, 'olho', cab)
            self.peca(tela, 'pupila', cab.junto(local(0, mover=complex(-0.55 - 1.2 * aponta, 1.8 * olhar - 1.35 * aponta))))
        self.peca(tela, 'sobrancelha', cab.junto(local(155 + 135j, -5 * aponta, mover=-2j * alegria)))
        self.peca(tela, 'sorriso' if alegria > 0.26 else 'boca', cab)
        repouso = complex(106, 299)
        alvo = mistura(repouso, complex(59, 257), toque)
        alvo = mistura(alvo, complex(57, 225 + 8 * olhar), aponta)
        alvo = mistura(alvo, complex(74, 194), alegria)
        # Duas articulações resolvem a mão em relação ao ombro. O cotovelo dobra para fora.
        ombro, centro, punho = (152 + 240j, 96 + 240j, 54 + 240j)
        l1, l2 = (56, 42)
        v = alvo - ombro
        distancia = limitar(abs(v), abs(l1 - l2) + 0.01, l1 + l2 - 0.01)
        ang = cmath.phase(v) + (1 - 2 * alegria) * math.acos(limitar((l1 * l1 + distancia * distancia - l2 * l2) / (2 * l1 * distancia), -1, 1))
        cotovelo = ombro + l1 * cmath.exp(1j * ang)
        ang2 = cmath.phase(alvo - cotovelo)
        ponta = cotovelo + l2 * cmath.exp(1j * ang2)
        superior = local(ombro, math.degrees(ang) - 180)
        inferior = local(centro, math.degrees(ang2) - 180, mover=cotovelo - centro)
        mao = local(punho, mistura(10, math.degrees(ang2) % 360 - 180, limitar(toque + aponta + alegria)), mover=ponta - punho)
        self.peca(tela, 'braco', corpo.junto(superior))
        self.peca(tela, 'antebraco', corpo.junto(inferior))
        if alegria > 0.48:
            mao = local(punho, -9 + 10 * math.sin(t * 15), mover=ponta - punho)
            self.peca(tela, 'mao-festa', corpo.junto(mao))
        else:
            self.peca(tela, 'mao', corpo.junto(mao))
