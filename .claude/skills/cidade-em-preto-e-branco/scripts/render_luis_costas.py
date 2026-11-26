#!/usr/bin/env python3
"""Luís de costas, caminhando para longe da câmera: plano contínuo de 5 s (1280x720, 24 fps), câmera em
terceira pessoa que sobe, recua e dispara para trás e para cima. Cena 2.5D em camadas montada a partir da
rua de pedra do projeto (assets/rua-do-teste.jpg) e da vista de costas da prancha aprovada
(assets/personagens/luis-modelo.png). Câmera, personagem e cenário são animados separadamente.

    python3 scripts/render_luis_costas.py --output Teste_Luis_Costas_5s.mp4
    python3 scripts/render_luis_costas.py --camera-fixa --stills pasta/   # validação da caminhada
"""
import argparse
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS, SEG = 1280, 720, 24, 5
SS = 1.5                                   # supersampling (desenha em 1920x1080 e reduz)
RW, RH = int(W * SS), int(H * SS)
F = (RH / 2) / math.tan(math.radians(25))  # câmera com 50° de campo vertical, fixo (efeito só no movimento)
CEU = 244
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# ---------------------------------------------------------------------------- caminhada
V = 1.25            # m/s
T_CICLO = 1.04      # s (dois passos)
APOIO = 0.6         # fração do ciclo com o pé no chão (contato, transferência de peso)
L_APOIO = V * T_CICLO * APOIO
PE_X = 0.085        # meia distância lateral entre os pés


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def z_corpo(t):
    return V * t


def pe(t, defasagem, lado):
    """posição do calcanhar (x, y, z) e inclinação do pé β (graus). Durante o apoio o pé fica parado no mundo."""
    ciclo = (t / T_CICLO + defasagem)
    k = math.floor(ciclo)
    fase = ciclo - k
    t_contato = (k - defasagem) * T_CICLO
    z_plant = z_corpo(t_contato) + L_APOIO / 2
    x = lado * PE_X
    if fase < 0.45:                                   # apoio: calcanhar assentado e parado
        return (x, 0.0, z_plant), 0.0
    if fase < APOIO:                                  # saída: calcanhar sobe, ponta segue no chão
        b = 34 * ease((fase - 0.45) / (APOIO - 0.45))
        r = math.radians(b)
        return (x, 0.24 * math.sin(r), z_plant + 0.24 - 0.24 * math.cos(r)), b
    q = (fase - APOIO) / (1 - APOIO)                 # balanço: passa à frente e toca de calcanhar
    r0 = math.radians(34)
    z0 = z_plant + 0.24 - 0.24 * math.cos(r0)
    z1 = z_corpo(t_contato + T_CICLO) + L_APOIO / 2
    y = 0.24 * math.sin(r0) * (1 - ease(q)) + 0.07 * math.sin(math.pi * q)
    b = 34 * (1 - ease(q * 1.4)) - 10 * math.sin(math.pi * min(1, q * 1.2)) * (q > 0.55)
    return (x, max(0.0, y), z0 + (z1 - z0) * ease(q)), b


# ---------------------------------------------------------------------------- câmera (chaves contínuas)
CHAVES = [  # t, recuo atrás do Luís, altura, altura do alvo, alvo à frente
    (0.0, 0.85, 0.10, 0.05, 0.95),
    (1.0, 0.95, 0.22, 0.18, 1.30),
    (2.0, 1.25, 0.95, 0.95, 3.50),
    (3.0, 1.55, 1.55, 1.42, 6.00),
    (3.5, 3.40, 1.95, 1.10, 3.20),
    (4.0, 7.00, 2.70, 0.90, 1.60),
    (4.5, 11.5, 7.80, 0.50, 1.80),
    (5.0, 27.0, 24.0, 0.00, 3.20),
]


def pchip(xs, ys, x):
    """interpolação cúbica monotônica (sem pulos nem paradas nas chaves)."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    i = min(n - 2, max(0, next((k for k in range(n - 1) if x <= xs[k + 1]), n - 2)))
    s = (x - xs[i]) / h[i]
    h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
    return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]


def camera(t, fixa=False):
    if fixa:  # validação: câmera parada, atrás e um pouco acima, vendo a caminhada inteira
        c = np.array([0.0, 1.3, -3.2]); alvo = np.array([0.0, 0.8, 3.0])
    else:
        xs = [k[0] for k in CHAVES]
        rec, alt, ay, af = (pchip(xs, [k[i] for k in CHAVES], t) for i in range(1, 5))
        zb = z_corpo(t)
        c = np.array([0.0, alt, zb - rec]); alvo = np.array([0.0, ay, zb + af])
    d = alvo - c
    p = math.atan2(-d[1], d[2])  # inclinação para baixo
    f = np.array([0.0, -math.sin(p), math.cos(p)]); u = np.array([0.0, math.cos(p), math.sin(p)]); r = np.array([1.0, 0.0, 0.0])
    return c, r, u, f, p


def proj(P, cam):
    c, r, u, f, _ = cam
    d = np.asarray(P, float) - c
    zc = d @ f
    return np.array([RW / 2 + F * (d @ r) / zc, RH / 2 - F * (d @ u) / zc]), zc


# ---------------------------------------------------------------------------- texturas do chão (com mipmaps)
def mips(img, n=7):
    a = np.asarray(img, np.float32)
    lv = [a]
    for _ in range(n):
        h, w = lv[-1].shape
        if h < 4 or w < 4:
            break
        lv.append(np.asarray(Image.fromarray(lv[-1]).resize((max(2, w // 2), max(2, h // 2)), Image.Resampling.BOX), np.float32))
    return lv


def espelha(img):
    a = np.asarray(img)
    a = np.concatenate([a, a[:, ::-1]], 1)
    return Image.fromarray(np.concatenate([a, a[::-1]], 0))


def amostra(lv, U, Vv, lod):
    """trilinear com repetição: U,V em texels do nível 0."""
    lod = np.clip(lod, 0, len(lv) - 1.001)
    l0 = np.floor(lod).astype(int); fr = lod - l0
    out = np.zeros(U.shape, np.float32)
    for L in range(len(lv)):
        sel0, sel1 = l0 == L, l0 == L - 1
        if not (sel0.any() or sel1.any()):
            continue
        tex = lv[L]; h, w = tex.shape; esc = 2.0 ** L
        sel = sel0 | sel1
        u = U[sel] / esc - 0.5; v = Vv[sel] / esc - 0.5
        x0 = np.floor(u).astype(int); y0 = np.floor(v).astype(int); fx = u - x0; fy = v - y0
        x0 %= w; y0 %= h; x1 = (x0 + 1) % w; y1 = (y0 + 1) % h
        val = (tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx) * (1 - fy) + (tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx) * fy
        peso = np.where(sel0[sel], 1 - fr[sel], fr[sel])
        out[sel] += val * peso
    return out


class Cenario:
    def __init__(self):
        rua = Image.open(ASSETS / "rua-do-teste.jpg").convert("L")
        self.rua = rua
        pedra = rua.crop((380, 648, 980, 712)).resize((600, 170), Image.Resampling.LANCZOS)  # visto de cima: estica na vertical
        calc = rua.crop((0, 581, 1280, 611)).resize((1280, 110), Image.Resampling.LANCZOS)
        terra = rua.crop((800, 252, 1060, 330)).resize((520, 230), Image.Resampling.LANCZOS)
        self.t_pedra = (mips(espelha(pedra)), 200.0)     # texels por metro
        self.t_calc = (mips(espelha(calc)), 100.0)
        rng = np.random.default_rng(3)                       # terreno atrás das casas: terra lisa com tufos de mato
        ter = 214 + rng.normal(0, 6, (256, 256))
        ter = np.asarray(Image.fromarray(np.clip(ter, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), np.float32)
        for _ in range(140):
            y, x = rng.integers(0, 250, 2)
            ter[y:y + 3, x:x + 2] -= 70
        self.t_terra = (mips(espelha(Image.fromarray(np.clip(ter, 0, 255).astype(np.uint8)))), 40.0)
        # fundo: a própria rua do projeto, como plano no fim da rua (posto, casas, campo, telhados, postes)
        self.fundo = rua.crop((0, 0, 1280, 616))
        self.fundo_px_m = 50.0                              # porta ~2,1 m
        self.ZF = 26.0
        # fachadas laterais (casa da esquerda da rua do projeto) e textura de telha
        casa = rua.crop((0, 362, 246, 580))
        self.casas = [casa, casa.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                      Image.fromarray(np.clip(np.asarray(casa, np.float32) * 0.93, 0, 255).astype(np.uint8))]
        telha = rua.crop((6, 372, 112, 412))                # trecho do telhado sem folhas da árvore
        self.telha = Image.fromarray(np.tile(np.asarray(telha), (5, 4)))  # fileiras de telha na escala real (~0,7 m cada)
        self.fachadas = []
        for lado in (-1, 1):
            z = -40.0 + (3.0 if lado > 0 else 0.0)
            k = 0
            while z < self.ZF - 9:
                larg = [5.2, 6.0, 4.9][k % 3]
                self.fachadas.append((lado, z, larg, k % 3))
                z += larg + [0.8, 1.6, 1.1][k % 3]
                k += 1
        self.postes = [(lado, z) for lado in (-1, 1) for z in np.arange(-38.0 + (5 if lado > 0 else 0), self.ZF - 4, 10.0)]

    # ---------------- chão em perspectiva, por pixel
    def chao(self, cam):
        c, r, u, f, _ = cam
        ys, xs = np.mgrid[0:RH, 0:RW].astype(np.float32)
        dx = (xs - RW / 2) / F; dy = -(ys - RH / 2) / F
        D = dx[..., None] * r + dy[..., None] * u + f          # direção do raio
        ceu = D[..., 1] >= -1e-4
        tt = np.where(ceu, 1e6, -c[1] / np.minimum(D[..., 1], -1e-4))
        X = c[0] + tt * D[..., 0]; Z = c[2] + tt * D[..., 2]
        fp = np.maximum(np.abs(np.gradient(Z, axis=0)), np.abs(np.gradient(X, axis=1))) + 1e-6
        img = np.full((RH, RW), CEU, np.float32)
        ax = np.abs(X)
        z_cruz = (Z > self.ZF - 7) & (Z < self.ZF)
        rua = ((ax < 3.2) | z_cruz) & ~ceu
        calc = (ax >= 3.35) & (ax < 5.0) & ~z_cruz & ~ceu
        meio = (ax >= 3.2) & (ax < 3.35) & ~z_cruz & ~ceu
        terra = (ax >= 5.0) & ~z_cruz & ~ceu
        for sel, (lv, tpm) in ((rua, self.t_pedra), (calc, self.t_calc), (terra, self.t_terra)):
            if sel.any():
                img[sel] = amostra(lv, X[sel] * tpm, Z[sel] * tpm, np.log2(fp[sel] * tpm))
        img[meio] = 95
        dist = np.sqrt((X - c[0]) ** 2 + (Z - c[2]) ** 2 + c[1] ** 2)
        nev = np.clip((dist - 18) / 90, 0, 0.35) * ~ceu
        img = img * (1 - nev) + CEU * nev
        # céu: leve degradê
        img[ceu] = CEU - 10 * (1 - ys[ceu] / RH)
        return img

    # ---------------- plano qualquer com textura (homografia por faixas, com recorte do plano próximo)
    def plano(self, canvas, tex, cantos3d, cam, faixas=1, alpha=None):
        """cantos3d: [sup-esq, sup-dir, inf-dir, inf-esq] em metros. Divide em faixas verticais para recortar."""
        tex = tex.convert("L"); tw, th = tex.size
        A = alpha if alpha is not None else Image.new("L", tex.size, 255)
        P = [np.asarray(p, float) for p in cantos3d]
        for k in range(faixas):
            a0, a1 = k / faixas, (k + 1) / faixas
            q3 = [P[0] + (P[1] - P[0]) * a0, P[0] + (P[1] - P[0]) * a1, P[3] + (P[2] - P[3]) * a1, P[3] + (P[2] - P[3]) * a0]
            pts = [proj(q, cam) for q in q3]
            if min(z for _, z in pts) < 0.15:
                continue
            dst = [p for p, _ in pts]
            src = [(tw * a0, 0), (tw * a1, 0), (tw * a1, th), (tw * a0, th)]
            colar_quad(canvas, tex, A, src, dst)


def coef_persp(dst, src):
    """coeficientes PIL PERSPECTIVE (saída -> entrada)."""
    M, b = [], []
    for (X, Y), (u, v) in zip(dst, src):
        M.append([X, Y, 1, 0, 0, 0, -u * X, -u * Y]); b.append(u)
        M.append([0, 0, 0, X, Y, 1, -v * X, -v * Y]); b.append(v)
    return np.linalg.solve(np.array(M, float), np.array(b, float))


def colar_quad(canvas, tex, alpha, src, dst):
    xs = [p[0] for p in dst]; ys = [p[1] for p in dst]
    x0, y0 = max(0, int(math.floor(min(xs)))), max(0, int(math.floor(min(ys))))
    x1, y1 = min(RW, int(math.ceil(max(xs))) + 1), min(RH, int(math.ceil(max(ys))) + 1)
    if x1 - x0 < 1 or y1 - y0 < 1 or x1 - x0 > RW * 6:
        return
    try:
        co = coef_persp([(x - x0, y - y0) for x, y in dst], src)
    except np.linalg.LinAlgError:
        return
    sz = (x1 - x0, y1 - y0)
    t = tex.transform(sz, Image.Transform.PERSPECTIVE, tuple(co), Image.Resampling.BICUBIC)
    m = alpha.transform(sz, Image.Transform.PERSPECTIVE, tuple(co), Image.Resampling.BILINEAR)
    poly = Image.new("L", sz, 0)
    ImageDraw.Draw(poly).polygon([(x - x0, y - y0) for x, y in dst], fill=255)
    m = Image.fromarray(np.minimum(np.asarray(m), np.asarray(poly)))
    canvas.paste(t, (x0, y0), m)


# ---------------------------------------------------------------------------- Luís (prancha aprovada, vista de costas)
class Luis:
    SOLA, CENTRO, ALT = 1006, 1225, 1.75

    def __init__(self):
        src = Image.open(ASSETS / "personagens" / "luis-modelo.png").convert("L")
        m = src.copy()
        for cc in [(1060, 0), (1399, 0), (1060, 1023), (1399, 1023), (1225, 5), (1225, 1018)]:
            ImageDraw.floodfill(m, cc, 7, thresh=40)
        fig = np.asarray(m) != 7
        fig[:, :1060] = False; fig[:, 1400:] = False
        self.s = self.ALT / (self.SOLA - 24)               # metros por pixel da prancha
        g = np.asarray(src)
        ys, xs = np.mgrid[0:g.shape[0], 0:g.shape[1]]
        braco_e = fig & (ys >= 390) & (ys <= 660) & (xs < 1142)
        braco_d = fig & (ys >= 390) & (ys <= 660) & (xs > 1308)
        perna_e = fig & (ys >= 726) & (xs < self.CENTRO)
        perna_d = fig & (ys >= 726) & (xs >= self.CENTRO)
        corpo = fig & ~braco_e & ~braco_d & ~(fig & (ys >= 734))
        self.pecas = {}
        for nome, msk in (("corpo", corpo), ("braco_e", braco_e), ("braco_d", braco_d), ("perna_e", perna_e), ("perna_d", perna_d)):
            yy, xx = np.nonzero(msk)
            bb = (xx.min(), yy.min(), xx.max() + 1, yy.max() + 1)
            tex = Image.fromarray(g).crop(bb)
            a = Image.fromarray((msk * 255).astype(np.uint8)).crop(bb).filter(ImageFilter.GaussianBlur(0.6))
            self.pecas[nome] = (tex, a, bb)

    def w(self, u, v):  # pixel da prancha -> metros (x, y) com a sola em y=0
        return (u - self.CENTRO) * self.s, (self.SOLA - v) * self.s

    def estado(self, t):
        fase = 2 * math.pi * t / T_CICLO
        zb = z_corpo(t)
        bob = -0.018 * math.cos(2 * fase)               # mais baixo no contato, mais alto na passagem
        sway = 0.02 * math.sin(fase)
        roll = 1.6 * math.sin(fase)
        pe_e, b_e = pe(t, 0.0, -1)
        pe_d, b_d = pe(t, 0.5, 1)
        bal = math.radians(20) * math.sin(fase)          # braços em oposição às pernas
        return dict(zb=zb, bob=bob, sway=sway, roll=roll, pe_e=pe_e, b_e=b_e, pe_d=pe_d, b_d=b_d, bal_e=-bal, bal_d=bal)

    def desenhar(self, canvas, cam, t, debug=None):
        e = self.estado(t)
        zb, s = e["zb"], self.s
        dr = ImageDraw.Draw(canvas, "L")
        # sombra no chão
        sx = []
        for k in range(28):
            a = 2 * math.pi * k / 28
            p, z = proj((e["sway"] + 0.26 * math.cos(a), 0.0, zb + 0.2 * math.sin(a)), cam)
            if z > 0.1:
                sx.append(tuple(p))
        if len(sx) > 3:
            sh = Image.new("L", canvas.size, 0)
            ImageDraw.Draw(sh).polygon(sx, fill=70)
            sh = sh.filter(ImageFilter.GaussianBlur(6 * SS))
            canvas.paste(Image.new("L", canvas.size, 40), (0, 0), sh)

        rr = math.radians(e["roll"])

        def corpo_pt(x, y):  # pélvis gira levemente (transferência de peso)
            px, py = e["sway"], 0.95 + e["bob"]
            dx, dy = x, y - 0.95
            return (px + dx * math.cos(rr) - dy * math.sin(rr), py + dx * math.sin(rr) + dy * math.cos(rr))

        ordem = []
        # pernas: do quadril (barra da bermuda) ao calcanhar; o pé de apoio fica parado no chão
        for nome, (hx, hy, hz), beta in (("perna_e", e["pe_e"], e["b_e"]), ("perna_d", e["pe_d"], e["b_d"])):
            tex, a, (u0, v0, u1, v1) = self.pecas[nome]
            uc = (u0 + u1) / 2
            topo = corpo_pt(*self.w(uc, v0))
            meia = (u1 - u0) / 2 * s
            enc = math.cos(math.radians(beta))            # pé inclinado encurta a parte de baixo
            q = [(topo[0] - meia, topo[1], zb), (topo[0] + meia, topo[1], zb),
                 (hx + meia * 0.92, hy, hz), (hx - meia * 0.92, hy, hz)]
            ordem.append((hz, "perna", nome, q, (hx, hy, hz, beta), enc))
        # braços: do ombro (barra da manga) até a mão, balançando para frente e para trás (fora do tronco)
        for nome, bal in (("braco_e", e["bal_e"]), ("braco_d", e["bal_d"])):
            tex, a, (u0, v0, u1, v1) = self.pecas[nome]
            uc = (u0 + u1) / 2
            ox, oy = corpo_pt(*self.w(uc, v0))
            comp = (v1 - v0) * s
            meia = (u1 - u0) / 2 * s
            hx, hy, hz = ox, oy - comp * math.cos(bal), zb + comp * math.sin(bal)
            q = [(ox - meia, oy, zb), (ox + meia, oy, zb), (hx + meia, hy, hz), (hx - meia, hy, hz)]
            ordem.append((zb + 0.5 * comp * math.sin(bal) + 0.05, "braco", nome, q, None, 1))
        tex, a, (u0, v0, u1, v1) = self.pecas["corpo"]
        cs = [corpo_pt(*self.w(u, v)) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        ordem.append((zb, "corpo", "corpo", [(x, y, zb) for x, y in cs], None, 1))
        # longe -> perto; braços e pernas sempre por baixo do corpo (mangas e bermuda cobrem as juntas)
        prio = {"perna": 0, "braco": 1, "corpo": 2}
        for zz, tipo, nome, q, extra, enc in sorted(ordem, key=lambda o: (prio[o[1]], -o[0])):
            tex, a, _ = self.pecas[nome]
            pts = [proj(p, cam) for p in q]
            if min(z for _, z in pts) < 0.05:
                continue
            tw, th = tex.size
            colar_quad(canvas, tex, a, [(0, 0), (tw, 0), (tw, th), (0, th)], [p for p, _ in pts])
            if tipo == "perna" and extra[3] > 4:            # sola do chinelo aparece quando o calcanhar sobe
                hx, hy, hz, beta = extra
                rb = math.radians(beta)
                sola = [(hx - 0.05, hy, hz), (hx + 0.05, hy, hz),
                        (hx + 0.045, max(0, hy - 0.22 * math.sin(rb)), hz + 0.22 * math.cos(rb)),
                        (hx - 0.045, max(0, hy - 0.22 * math.sin(rb)), hz + 0.22 * math.cos(rb))]
                sp = [proj(p, cam) for p in sola]
                if min(z for _, z in sp) > 0.05:
                    poly = [tuple(p) for p, _ in sp]
                    dr.polygon(poly, fill=28)
                    dr.line(poly + [poly[0]], fill=110, width=max(1, int(2 * SS)))
            if debug is not None:
                debug.append((tipo, nome, [tuple(p) for p, _ in pts]))
        return e


# ---------------------------------------------------------------------------- cena completa
def quadro(cen, luis, t, fixa=False, debug=None):
    cam = camera(t, fixa)
    canvas = Image.fromarray(np.clip(cen.chao(cam), 0, 255).astype(np.uint8), "L")
    # fundo da rua (posto, casas, campo, telhados): plano vertical no fim da rua
    fw, fh = cen.fundo.size[0] / cen.fundo_px_m, cen.fundo.size[1] / cen.fundo_px_m
    cen.plano(canvas, cen.fundo, [(-fw / 2, fh, cen.ZF), (fw / 2, fh, cen.ZF), (fw / 2, 0, cen.ZF), (-fw / 2, 0, cen.ZF)], cam, faixas=8)
    itens = []
    for lado, z0, larg, k in cen.fachadas:
        xf = lado * 5.2
        alt = 4.36
        itens.append((z0 + larg / 2, "telhado", (lado, z0, larg)))
        itens.append((z0 + larg / 2 - 0.01, "fachada", (lado, z0, larg, k, alt)))
    for lado, z in cen.postes:
        itens.append((z, "poste", (lado, z)))
    c = cam[0]
    itens.sort(key=lambda it: -math.hypot(it[0] - c[2], 0))
    dr = ImageDraw.Draw(canvas)
    for _, tipo, dados in itens:
        if tipo == "telhado":
            lado, z0, larg = dados
            q = [(lado * 8.6, 5.3, z0), (lado * 8.6, 5.3, z0 + larg), (lado * 5.2, 4.3, z0 + larg), (lado * 5.2, 4.3, z0)]
            cen.plano(canvas, cen.telha, q, cam, faixas=4)
        elif tipo == "fachada":
            lado, z0, larg, k, alt = dados
            xf = lado * 5.2
            za, zb = (z0 + larg, z0) if lado < 0 else (z0, z0 + larg)
            q = [(xf, alt, za), (xf, alt, zb), (xf, 0, zb), (xf, 0, za)]
            cen.plano(canvas, cen.casas[k], q, cam, faixas=6)
        else:
            lado, z = dados
            base, bz = proj((lado * 4.4, 0, z), cam); topo, tz = proj((lado * 4.4, 8.0, z), cam)
            if bz > 0.2 and tz > 0.2:
                larg = max(1, int(F * 0.22 / max(bz, tz)))
                dr.line([tuple(base), tuple(topo)], fill=120, width=larg + 2)
                dr.line([tuple(base), tuple(topo)], fill=200, width=max(1, larg - 2))
                b1, _ = proj((lado * 4.4 - 0.8, 7.6, z), cam); b2, _ = proj((lado * 4.4 + 0.8, 7.6, z), cam)
                dr.line([tuple(b1), tuple(b2)], fill=90, width=max(1, larg // 2))
    # fios entre os postes (catenária simples)
    for lado in (-1, 1):
        zs = sorted(z for l, z in cen.postes if l == lado)
        for z0, z1 in zip(zs, zs[1:]):
            for dx, hh in ((-0.6, 7.6), (0.6, 7.6), (0.0, 7.0)):
                pts = []
                for i in range(13):
                    s_ = i / 12
                    p, zc = proj((lado * 4.4 + dx, hh - 0.6 * 4 * s_ * (1 - s_), z0 + (z1 - z0) * s_), cam)
                    if zc > 0.2:
                        pts.append(tuple(p))
                if len(pts) > 1:
                    dr.line(pts, fill=60, width=max(1, int(1.2 * SS)))
    estado = luis.desenhar(canvas, cam, t, debug)
    return canvas.resize((W, H), Image.Resampling.LANCZOS), cam, estado


def ffmpeg_exe():
    e = shutil.which("ffmpeg")
    if e:
        return e
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=Path("Teste_Luis_Costas_5s.mp4"))
    ap.add_argument("--camera-fixa", action="store_true", help="validação da caminhada com a câmera parada")
    ap.add_argument("--stills", type=Path, help="salva quadros JPG nesta pasta em vez de gerar vídeo")
    ap.add_argument("--quadros", default="0,12,24,36,48,60,72,84,96,108,119")
    a = ap.parse_args()
    cen, luis = Cenario(), Luis()
    if a.stills:
        a.stills.mkdir(parents=True, exist_ok=True)
        for n in map(int, a.quadros.split(",")):
            img, _, _ = quadro(cen, luis, n / FPS, a.camera_fixa)
            img.save(a.stills / f"q{n:03d}.jpg", quality=90)
        print(a.stills.resolve())
        return
    a.output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_exe(), "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "pipe:0", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(a.output)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        for n in range(FPS * SEG):
            img, _, _ = quadro(cen, luis, n / FPS, a.camera_fixa)
            enc.stdin.write(img.tobytes())
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("O FFmpeg não conseguiu gravar o MP4.")
    print(a.output.resolve())


if __name__ == "__main__":
    main()
