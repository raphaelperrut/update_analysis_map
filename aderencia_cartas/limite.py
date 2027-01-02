"""Mantém a conferência dentro do Brasil: recorta carta, imagem e conta das folhas de fronteira.

Só a divisa com outros países recorta. Do lado do mar nada muda. Folha toda no Brasil passa sem nenhum efeito.
"""
import json
import os

from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle, QgsWkbTypes

from . import leitura

# fecha o polígono pelo oceano, a partir das duas fozes; não representa limite marítimo
MAR = [(-48.0, 8.6), (-20.0, 8.6), (-20.0, -37.64), (-47.4, -37.64)]
FAIXA_MM, FAIXA_MIN_M = 2.0, 100.0  # folga em volta da divisa: erro do limite, da carta antiga e rios que mudaram
_guardado = []


def _brasil():
    if not _guardado:
        arq = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados", "limite_brasil.json")
        with open(arq, encoding="utf-8") as f:
            d = json.load(f)["terra"]
        x = y = 0
        pts = []
        for i in range(0, len(d), 2):
            x, y = x + d[i], y + d[i + 1]
            pts.append(QgsPointXY(x / 1e5, y / 1e5))
        g = QgsGeometry.fromPolygonXY([pts + [QgsPointXY(*p) for p in MAR] + pts[:1]])
        _guardado.append(g if g.isGeosValid() else g.makeValid())
    return _guardado[0]


def faixa(escala):
    return max(FAIXA_MM * escala / 1000.0, FAIXA_MIN_M)


def _so_area(g):
    ps = [p for p in g.asGeometryCollection() if p.type() == QgsWkbTypes.PolygonGeometry]
    return QgsGeometry.unaryUnion(ps) if ps else QgsGeometry()


def no_brasil(folha, src):
    """None se a folha está toda no Brasil. Se não, o Brasil em volta da folha, em metros; vazio se ela está toda fora."""
    r = QgsRectangle(folha.boundingBox())
    r.grow(0.3 * max(r.width(), r.height()))  # o desenho mostra um pouco além da folha
    geo = QgsRectangle(leitura.transforma(src, leitura.SIRGAS).transformBoundingBox(r))
    geo.grow(0.01)
    g = _so_area(_brasil().intersection(QgsGeometry.fromRect(geo).densifyByCount(20)))
    if g.isEmpty():
        return g
    g.transform(leitura.transforma(leitura.SIRGAS, src))
    if not g.isGeosValid():
        g = _so_area(g.makeValid())
    return None if folha.difference(g).area() < 1 else g


def recorta(fs, brasil, escala):
    """Devolve (feições dentro do Brasil, área que a IA pode ver).

    Rio de divisa em linha fica inteiro quando corre, na maior parte, dentro da faixa da divisa.
    """
    folga = faixa(escala)
    visivel = brasil.buffer(folga, 8)
    motor = QgsGeometry.createGeometryEngine(visivel.constGet())
    motor.prepareGeometry()
    saida, rios = [], []
    for f in fs:
        g = f["geom"]
        if motor.contains(g.constGet()):
            saida.append(f)
            continue
        if not motor.intersects(g.constGet()):
            continue
        d = g.intersection(visivel)
        if f["componente"] == "drenagem" and g.type() == QgsWkbTypes.LineGeometry and d.length() >= g.length() / 2:
            saida.append(f)
            rios.append(g.buffer(folga, 8))
            continue
        saida += [dict(f, geom=p) for p in d.asGeometryCollection() if p.type() == g.type() and not p.isEmpty()]
    return saida, (_so_area(QgsGeometry.unaryUnion([visivel] + rios)) if rios else visivel)
