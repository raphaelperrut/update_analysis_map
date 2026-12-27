"""Continuidade das linhas: junta trechos que seguem em frente nos cruzamentos."""
import math
from collections import defaultdict

from qgis.core import QgsGeometry, QgsPointXY

ANGULO_MAX = 50.0  # desvio máximo, em graus, para tratar dois trechos como a mesma linha


def _direcao(p, q):
    return math.atan2(q.y() - p.y(), q.x() - p.x())


def continuidades(linhas):
    """linhas: lista de listas de QgsPointXY. Devolve listas de (índices, geometria única)."""
    pontas = defaultdict(list)
    for i, l in enumerate(linhas):
        if len(l) < 2:
            continue
        for fim in (0, 1):
            p = l[-1] if fim else l[0]
            # direção de saída, medida a uns 15 m da ponta para não depender do último vértice
            seq = l[::-1] if fim else l
            q = next((v for v in seq[1:] if v.distance(p) > 15), seq[-1])
            pontas[(round(p.x()), round(p.y()))].append((i, fim, _direcao(p, q)))
    par = {}
    for viz in pontas.values():
        cand = []
        for a in range(len(viz)):
            for b in range(a + 1, len(viz)):
                if viz[a][0] == viz[b][0]:
                    continue
                d = abs(math.degrees(viz[a][2] - viz[b][2])) % 360
                desvio = abs(180 - (360 - d if d > 180 else d))
                if desvio <= ANGULO_MAX or len(viz) == 2:
                    cand.append((desvio, viz[a][:2], viz[b][:2]))
        for _, a, b in sorted(cand):
            if a not in par and b not in par:
                par[a], par[b] = b, a
    visto, saida = set(), []
    for i, l in enumerate(linhas):
        if i in visto or len(l) < 2:
            continue
        # anda até uma ponta livre
        atual, entrada, passos = i, 0, 0
        while (atual, entrada) in par and passos <= len(linhas):
            viz, ponta = par[(atual, entrada)]
            if viz == i:
                break
            atual, entrada, passos = viz, 1 - ponta, passos + 1
        ids, pts = [], []
        while atual not in visto:
            visto.add(atual)
            ids.append(atual)
            seg = linhas[atual][::-1] if entrada == 1 else linhas[atual]
            pts += seg if not pts else seg[1:]
            saida_ponta = (atual, 1 - entrada)
            if saida_ponta not in par:
                break
            atual, entrada = par[saida_ponta]
        saida.append((ids, QgsGeometry.fromPolylineXY(pts)))
    return saida


def simples(g):
    """Lista de pontos de uma linha simples ou multiparte."""
    return [[QgsPointXY(p) for p in parte] for parte in
            (g.asMultiPolyline() if g.isMultipart() else [g.asPolyline()])]
