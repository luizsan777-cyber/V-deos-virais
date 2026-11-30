"""Dashboard animado. Um único estado do episódio alimenta os números, o gráfico e as falas."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
import math
import json
from PIL import Image, ImageDraw, ImageFont
from mascote import Pico, fase, mistura, pico, limitar

ATIVOS = Path(__file__).resolve().parents[1] / 'assets'
PAPEL="#f6efd8"
MENTA="#91e5bc"
AMBAR="#ffc587"
NEVOA="#bad0c8"
TINTA="#183531"
TELHA="#ffc49c"
PAINEL="#133136"
LINHA="#3f6260"


def decimal(v):
    try:
        n = Decimal(str(v).replace(',', '.'))
    except (InvalidOperation, ValueError):
        raise ValueError('Use valores numéricos sem separador de milhar.') from None
    if not n.is_finite() or n < 0 or n > Decimal('999999999'):
        raise ValueError('Use um valor finito entre zero e 999999999.')
    return n


def fmt(v, casas=2):
    n = Decimal(str(v)).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    s = f'{n:,.{casas}f}' if casas else f'{n:,.0f}'
    if casas:
        s = s.rstrip('0').rstrip('.')
    return s.replace(',', '_').replace('.', ',').replace('_', '.')


def texto(valor, minimo=1, maximo=48):
    if not isinstance(valor, str) or not minimo <= len(valor.strip()) <= maximo:
        raise ValueError(f'Texto inválido. Use entre {minimo} e {maximo} caracteres.')
    return valor.strip()


def titulo(valor):
    if not isinstance(valor, list) or len(valor) != 2:
        raise ValueError('O título deve ter exatamente duas linhas.')
    return [texto(v, 1, 30) for v in valor]


@dataclass
class Dado:
    nome: str
    valor: Decimal


class Episodio:
    def __init__(self, caminho):
        cfg = json.loads(Path(caminho).read_text(encoding='utf-8-sig'))
        self.abertura = titulo(cfg['pergunta'])
        self.analise = titulo(cfg.get('titulo_painel', ['Etapa por etapa.', 'Veja a mudança.']))
        self.encerramento = titulo(cfg.get('titulo_resultado', ['O resultado', 'do teste.']))
        self.nome = texto(cfg['titulo'], 1, 30)
        self.metrica = texto(cfg['metrica'], 1, 30)
        self.resultado = texto(cfg['resultado'], 1, 30)
        self.origem = texto(cfg['origem'], 1, 40)
        self.unidade = texto(cfg['unidade'], 1, 10)
        self.antes = decimal(cfg['antes'])
        sentido = cfg.get('sentido', 'reduzir')
        if sentido not in ('reduzir', 'aumentar'):
            raise ValueError('sentido precisa ser reduzir ou aumentar.')
        self.sinal = -1 if sentido == 'reduzir' else 1
        dados = cfg['itens']
        if not isinstance(dados, list) or not 1 <= len(dados) <= 8:
            raise ValueError('Use de 1 a 8 itens por cena.')
        self.itens = [Dado(texto(m['nome'], 1, 30), decimal(m['valor'])) for m in dados]
        if any((it.valor.quantize(Decimal('.01')) != it.valor or it.valor <= 0 for it in self.itens)) or self.antes.quantize(Decimal('.01')) != self.antes:
            raise ValueError('Use variações positivas e até duas casas decimais.')
        medidas = [self.antes] + [it.valor for it in self.itens]
        automatico = min(2, max(0, *(-v.normalize().as_tuple().exponent for v in medidas)))
        self.casas = cfg.get('casas', automatico)
        if type(self.casas) is not int or not 0 <= self.casas <= 2 or any((v.quantize(Decimal(1).scaleb(-self.casas)) != v for v in medidas)):
            raise ValueError('casas aceita 0, 1 ou 2 e precisa representar os dados sem perda.')
        self.depois = self.antes + self.sinal * sum((i.valor for i in self.itens))
        if self.depois < 0:
            raise ValueError('A redução excede a base. Confira dados e unidade.')
        self.total = abs(self.depois - self.antes)
        self.percentual = self.total / self.antes * 100 if self.antes else None
        self.abre = 2.18
        self.batidas = [3.0 + 1.06 * i for i in range(len(self.itens))]
        self.revela = max(7.9, self.batidas[-1] + 1.65)
        self.nquadros = round(max(12, self.revela + 4) * 30)
        self.duracao = self.nquadros / 30

    def estados(self, t):
        ps = [fase(t, a, a + 0.34) for a in self.batidas]
        if self.casas == 0:
            ps = [float((it.valor * Decimal(str(p))).quantize(Decimal(1), rounding=ROUND_HALF_UP) / it.valor) for it, p in zip(self.itens, ps)]
        mudanca = sum((it.valor * Decimal(str(p)) for it, p in zip(self.itens, ps)))
        return (ps, self.antes + self.sinal * mudanca)

    def formatar(self, v):
        return fmt(v, self.casas)

@lru_cache(maxsize=230)
def fonte(tam, forte):
    peso = 'Bold' if forte else 'Regular'
    return ImageFont.truetype(str(ATIVOS / 'fontes' / ('NotoSansDisplay-' + peso + '.ttf')), tam)


class Arte:
    def __init__(self, im):
        self.im = im
        self.s = im.width / 720
        self.d = ImageDraw.Draw(im)

    def xy(self, x, y):
        return (round(x * self.s), round(y * self.s))

    def box(self, b):
        return tuple((round(v * self.s) for v in b))

    def ret(self, b, r, c, cont=None, larg=1):
        self.d.rounded_rectangle(self.box(b), round(r * self.s), fill=c, outline=cont, width=max(1, round(larg * self.s)))

    def el(self, x, y, rx, ry, c, cont=None, larg=1):
        self.d.ellipse(self.box((x - rx, y - ry, x + rx, y + ry)), fill=c, outline=cont, width=max(1, round(larg * self.s)))

    def linha(self, coords, c, w=2):
        self.d.line([self.xy(x, y) for x, y in coords], c, width=max(1, round(w * self.s)), joint='curve')

    def poly(self, coords, c):
        self.d.polygon([self.xy(x, y) for x, y in coords], c)

    def txt(self, x, y, t, sz, c=PAPEL, b=True, anc='la', maxw=None):
        size = max(8, round(sz * self.s))
        f = fonte(size, b)
        if maxw:
            w = f.getlength(t)
            limit = maxw * self.s
            if w > limit:
                size = max(8, math.floor(size * limit / w))
                f = fonte(size, b)
        self.d.text(self.xy(x, y), t, fill=c, font=f, anchor=anc)


def morfar(a, b, p):
    return tuple((mistura(x, y, p) for x, y in zip(a, b)))


class Filme:
    def __init__(self, episodio, largura, cenario='bancada'):
        self.ep = episodio
        self.w = largura
        self.h = largura * 16 // 9
        self.pico = Pico(ATIVOS / 'pico')
        opcoes = ['bancada', 'central']
        self.fundos=[Image.open(ATIVOS/"cenarios"/(nome+".jpg")).convert("RGB").resize((self.w,self.h),Image.Resampling.LANCZOS)
                     for nome in [cenario,next(x for x in opcoes if x!=cenario)]]

    def painel_celular(self, c, t):
        e = self.ep
        c.ret((84,348,379,867),19,"#254a46","#577970",2)
        c.txt(107, 374, e.metrica, 27, NEVOA, maxw=245)
        c.txt(104, 420, fmt(e.antes) + ' ' + e.unidade, 52, PAPEL, maxw=249)
        c.ret((108,524,351,538),7,"#42625c")
        end = 108 + 220 * fase(t, 0.1, 0.46)
        if end > 109:
            c.ret((108, 524, end, 538), min(7, (end - 108) / 2), AMBAR)
        c.txt(108, 569, 'Em análise · ' + str(len(e.itens)) + (' itens' if len(e.itens) > 1 else ' item'), 21, NEVOA, maxw=245)
        for i in range(min(len(e.itens), 4)):
            v = fase(t, 0.2 + i * 0.075, 0.36 + i * 0.075)
            if v <= 0.005:
                continue
            x = 109 + i * 57
            y = round(10 * (1 - v))
            c.ret((x,621+y,x+46,666+y),10,["#e1a170","#8fc8a1","#bbc1e1","#e2c987"][i])
            c.ret((x+9,638+y,x+36,652+y),3,"#344b45")
            c.ret((x+9,633+y,x+21,643+y),2,"#344b45")
        apertado = fase(t, 2.06, 2.2)
        c.ret((106,799+3*apertado,371,855),11,MENTA if apertado<.6 else "#ceeab4")
        c.txt(236, 818 + 2 * apertado, 'Aplicar', 25, TINTA, True, 'mt', 217)

    def dashboard(self, c, t, ps, atual):
        e = self.ep
        c.txt(72, 355, e.metrica, 27, NEVOA, maxw=395)
        c.txt(70, 398, e.formatar(atual) + ' ' + e.unidade, 62, PAPEL, maxw=530)
        n = len(ps)
        concl = sum((p > 0.999 for p in ps))
        c.txt(640, 367, f'{concl}/{n}', 23, MENTA, True, 'rt', 87)
        # Eixo começa em zero e mantém o mesmo máximo durante todo o clipe.
        x0, x1, top, bottom = (116, 623, 533, 721)
        teto = max(e.antes, e.depois, Decimal('.01'))

        def ey(v):
            return bottom - float(v / teto) * (bottom - top)
        meio = (teto / 2).quantize(Decimal(1), rounding=ROUND_HALF_UP) if e.casas == 0 else teto / 2
        marcas_eixo = list(dict.fromkeys([Decimal(0), meio, teto]))
        for val in marcas_eixo:
            y = ey(val)
            c.linha([(x0,y),(x1,y)],"#365654",1)
            c.txt(101, y, fmt(val), 18, NEVOA, False, 'rm', 54)
        coords = [(x0, ey(e.antes))]
        acc = e.antes
        for i, p in enumerate(ps):
            if p <= 0:
                break
            prev = coords[-1]
            destino = x0 + (i + 1) * (x1 - x0) / n
            y = ey(acc + e.sinal * e.itens[i].valor * Decimal(str(p)))
            coords.append((mistura(prev[0], destino, p), y))
            acc += e.sinal * e.itens[i].valor
        if len(coords) > 1:
            c.poly([(x0,bottom),*coords,(coords[-1][0],bottom)],"#234b43")
            for val in marcas_eixo:
                y = ey(val)
                c.linha([(x0,y),(x1,y)],"#365654",1)
            c.linha(coords, MENTA, 4)
        for j, (x, y) in enumerate(coords):
            c.el(x, y, 4.5, 4.5, MENTA)
        x, y = coords[-1]
        pulso = max((max(0, 1 - abs(t - a - 0.23) / 0.29) for a in e.batidas), default=0)
        if pulso > 0.02:
            c.el(x,y,8+7*pulso,8+7*pulso,None,"#619c83",2)
        c.el(x, y, 7.5, 7.5, AMBAR)
        c.txt(x0, 742, 'Início', 19, NEVOA, False, 'lt')
        c.txt(x1, 742, 'Após ' + str(n) + (' itens' if n > 1 else ' item'), 19, NEVOA, False, 'rt', 174)
        c.linha([(72,789),(646,789)],"#365654",1)
        c.txt(72, 806, 'Variação acumulada', 20, NEVOA)
        c.txt(645, 808, e.formatar(abs(atual - e.antes)) + ' ' + e.unidade, 23, MENTA, True, 'rt', 213)

    def resultado(self, c):
        e = self.ep
        c.txt(76, 366, e.resultado, 29, NEVOA, maxw=545)
        c.txt(70, 419, fmt(e.total) + ' ' + e.unidade, 81, MENTA, maxw=545)
        if e.percentual is not None:
            c.ret((77,560,633,618),13,"#244940","#46695b")
            c.txt(94, 581, fmt(e.percentual, 1) + '% do valor inicial', 27, PAPEL, True, 'lt', 516)
        labels = [('Antes', e.antes, AMBAR), ('Depois', e.depois, MENTA)]
        lim = max(e.antes, e.depois, Decimal('.01'))
        for i, (nome, val, cor) in enumerate(labels):
            y = 659 + 74 * i
            c.txt(77, y, nome, 22, NEVOA, False, 'lt')
            c.txt(632, y - 2, fmt(val) + ' ' + e.unidade, 25, PAPEL, True, 'rt', 245)
            c.ret((78,y+34,632,y+44),5,"#365651")
            end = 78 + 554 * float(val / lim)
            if end >= 79:
                c.ret((78, y + 34, end, y + 44), min(5, (end - 78) / 2), cor)

    def quadro(self, t):
        e = self.ep
        expand = fase(t, e.abre, e.abre + 0.34)
        revela = fase(t, e.revela, e.revela + 0.28)
        fundof = expand * (1 - revela)
        if fundof <= 0:
            im = self.fundos[0].copy()
        elif fundof >= 1:
            im = self.fundos[1].copy()
        else:
            im = Image.blend(self.fundos[0], self.fundos[1], fundof)
        c = Arte(im)
        s = c.s
        etiqueta = 'SIMULAÇÃO' if 'simul' in e.origem.casefold() else 'FONTE · ' + e.origem
        ew = 170 if etiqueta == 'SIMULAÇÃO' else 271
        c.ret((657-ew,54,665,98),18,"#213c38","#4d6c5b")
        c.el(678 - ew, 76, 4.2, 4.2, AMBAR)
        c.txt((674 - ew + 650) / 2 + 6, 76, etiqueta, 16, AMBAR, True, 'mm', ew - 37)
        c.txt(56, 77, e.nome.upper(), 18, NEVOA, True, 'lm', 510 - ew + 48)
        grupos = [(e.abertura, 1 - fase(t, e.abre - 0.13, e.abre + 0.04), AMBAR), (e.analise, fase(t, e.abre + 0.03, e.abre + 0.26) * (1 - fase(t, e.revela - 0.12, e.revela + 0.04)), MENTA), (e.encerramento, fase(t, e.revela + 0.02, e.revela + 0.24), MENTA)]
        for titulo_, p, acent in grupos:
            if p <= 0:
                continue
            overlay = im if p >= 0.999 else im.copy()
            cc = Arte(overlay)
            y = 9 * (1 - p)
            cc.txt(53, 121 + y, titulo_[0], 59, PAPEL, True, 'lt', 605)
            cc.txt(51, 192 + y, titulo_[1], 67, acent, True, 'lt', 612)
            if overlay is not im:
                im = Image.blend(im, overlay, p)
                c = Arte(im)
        card = morfar((66, 312, 397, 910), (44, 318, 676, 859), expand)
        if expand < 0.95:
            c.ret((card[0]+10,card[1]+10,card[2]+12,card[3]+12),28,"#152725")
        c.ret(card,round(mistura(34,24,expand)),PAINEL,"#67887a",2)
        if expand < 0.52:
            c.ret((191,328,259,333),2,"#7b9487")
        fases = [1 - fase(t, e.abre - 0.05, e.abre + 0.12), fase(t, e.abre + 0.12, e.abre + 0.36) * (1 - fase(t, e.revela - 0.04, e.revela + 0.11)), fase(t, e.revela + 0.09, e.revela + 0.3)]
        ps, atual = e.estados(t)
        for i, alpha in enumerate(fases):
            if alpha <= 0:
                continue
            cena = im if alpha >= 0.999 else im.copy()
            if i == 0:
                self.painel_celular(Arte(cena), t)
            elif i == 1:
                self.dashboard(Arte(cena), t, ps, atual)
            else:
                self.resultado(Arte(cena))
            if cena is not im:
                im = Image.blend(im, cena, alpha)
                c = Arte(im)
        if expand > 0.9:
            # O registro aparece fora da área dos eixos e da mão do mascote.
            ativos = [j for j, tempo in enumerate(e.batidas) if t >= tempo]
            if revela > 0.5:
                rot = e.origem
                valor = 'Base do cálculo'
            elif ativos:
                it = e.itens[ativos[-1]]
                rot = it.nome
                valor = ('–' if e.sinal < 0 else '+') + fmt(it.valor) + ' ' + e.unidade
            else:
                rot = 'Medição inicial'
                valor = fmt(e.antes) + ' ' + e.unidade
            c.ret((49,887,373,992),16,"#183835","#547468")
            c.txt(68, 906, rot, 23, PAPEL, True, 'lt', 276)
            c.txt(69, 946, valor, 19, MENTA, False, 'lt', 285)
        ox = mistura(325, 438, expand)
        oy = mistura(580, 820, expand)
        k = mistura(0.98, 0.69, expand)
        toque = pico(t, 1.68, 2.12, 2.25, 2.56)
        aponta = pico(t, 2.68, 3.04, e.revela - 0.36, e.revela)
        alegria = pico(t, e.revela + 0.45, e.revela + 0.76, e.revela + 1.03, e.revela + 1.6)
        anim_salto = math.sin(math.pi * limitar((t - e.revela - 0.5) / 0.42)) * 13
        # A sombra encolhe durante o salto. O corpo respira sem arrastar os pés.
        c.el(ox+190*k,oy+356*k,65*k-anim_salto*.35,6*k,"#182d2d")
        olhar = toque + aponta * (-1.0 + (1.55 if e.sinal < 0 else -1.55) * sum(ps) / len(ps))
        self.pico.desenhar(im, t, complex(ox * s, oy * s), k * s, toque, aponta, alegria, olhar, salto=anim_salto)
        c = Arte(im)
        if t < e.abre:
            legenda = 'Tudo começa com ' + fmt(e.antes) + ' ' + e.unidade + '.'
        elif t < e.batidas[0]:
            legenda = 'Vamos medir cada etapa.'
        elif t < e.batidas[-1] + 0.55:
            i = max((j for j, tempo in enumerate(e.batidas) if t >= tempo))
            legenda = ('O total cai ' if e.sinal < 0 else 'O total sobe ') + fmt(e.itens[i].valor) + ' ' + e.unidade + '.'
        elif t < e.revela:
            legenda = 'A última medição fechou.'
        elif t < e.revela + 1.7:
            legenda = 'Os itens somam ' + fmt(e.total) + ' ' + e.unidade + '.'
        else:
            legenda = 'De ' + fmt(e.antes) + ' para ' + fmt(e.depois) + ' ' + e.unidade + '.'
        c.ret((44,1087,676,1172),16,"#102c2d","#36554d")
        c.txt(360, 1127, legenda, 29, PAPEL, True, 'mm', 576)
        return im
