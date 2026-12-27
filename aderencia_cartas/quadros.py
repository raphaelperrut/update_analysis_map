"""Divide a carta em quadros, escolhe as feições principais e desenha as imagens que a IA vai ver."""
import os

from qgis.core import (QgsFeature, QgsGeometry, QgsMapRendererParallelJob, QgsMapSettings, QgsPointXY,
                       QgsRectangle, QgsSpatialIndex, QgsVertexId, QgsWkbTypes)
from qgis.PyQt.QtCore import QEventLoop, QPointF, QRectF, QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

from . import classes as K
from . import geometria

NEGRITO = QFont.Weight.Bold if hasattr(QFont, "Weight") else QFont.Bold


def une(gs):
    gs = [g for g in gs if g and not g.isEmpty()]
    if not gs:
        return QgsGeometry()
    return gs[0] if len(gs) == 1 else QgsGeometry.unaryUnion(gs)


def _limpa(g, dim):
    """Só as partes com a dimensão pedida (1 linha, 2 área)."""
    querer = QgsWkbTypes.LineGeometry if dim == 1 else QgsWkbTypes.PolygonGeometry
    if g.isEmpty():
        return QgsGeometry()
    ps = [p for p in g.asGeometryCollection() if p.type() == querer and not p.isEmpty()]
    return QgsGeometry.collectGeometry(ps) if len(ps) > 1 else (ps[0] if ps else QgsGeometry())


def escolhe_principais(fs, escala):
    """Aplica a regra fixa. Devolve {componente: [(tipo, geometria)]}, a malha de ruas e as edificações."""
    mm = escala / 1000.0
    por = {c: [] for c in K.COMPONENTES}
    for f in fs:
        por[f["componente"]].append(f)
    # drenagem dentro de massa d'água já é conferida pelo polígono
    agua = une([f["geom"] for f in por["massa_dagua"] if f["geom"].type() == QgsWkbTypes.PolygonGeometry])
    princ = {c: [] for c in K.COMPONENTES}
    for comp in ("via", "ferrovia", "drenagem"):
        sel = [f for f in por[comp] if not f["malha"] and f["geom"].type() == QgsWkbTypes.LineGeometry]
        linhas, dono = [], []
        for f in sel:
            g = f["geom"]
            if comp == "drenagem" and not agua.isEmpty() and g.intersects(agua):
                g = _limpa(g.difference(agua), 1)
                if g.isEmpty():
                    continue
            for l in geometria.simples(g):
                linhas.append(l)
                dono.append(f)
        for ids, g in geometria.continuidades(linhas):
            tam = g.length() / mm
            nomeada = any(dono[i]["nome"] for i in ids)
            minimo = K.MIN_DRENAGEM_COM_NOME_MM if comp == "drenagem" and nomeada else K.MIN_MM[comp]
            if tam >= minimo:
                comprimentos = {}
                for i in ids:
                    comprimentos[dono[i]["tipo"]] = comprimentos.get(dono[i]["tipo"], 0) + 1
                princ[comp].append((max(comprimentos, key=comprimentos.get), g))
    for comp in ("massa_dagua", "area_edificada", "vegetacao"):
        for f in por[comp]:
            if f["geom"].type() == QgsWkbTypes.PolygonGeometry and f["geom"].area() / mm**2 >= K.MIN_MM[comp]:
                princ[comp].append((f["tipo"], f["geom"]))
    malha = [f["geom"] for f in por["via"] if f["malha"] and f["geom"].type() == QgsWkbTypes.LineGeometry]
    urbana = une([f["geom"] for f in por["area_edificada"]])
    motor = None
    if not urbana.isEmpty():
        motor = QgsGeometry.createGeometryEngine(urbana.constGet())
        motor.prepareGeometry()
    edif = []
    for f in por["edificacao"]:
        g = f["geom"]
        if g.type() == QgsWkbTypes.LineGeometry:
            continue
        c = g.centroid()
        dentro = motor is not None and motor.contains(c.constGet())
        if f["generica"] and dentro:
            continue  # regra da ET-ADGV: a genérica fica representada pela área edificada
        edif.append((f["tipo"], g))
    return princ, malha, edif, urbana


def sorteio_regular(edif, maximo):
    """Escolha fixa e espalhada: ordena por faixas do terreno e pega uma a cada passo."""
    if len(edif) <= maximo:
        return list(edif)

    def chave(e):
        p = e[1].centroid().asPoint()
        faixa = int(p.y() // 1500)
        return faixa, p.x() if faixa % 2 else -p.x()
    o = sorted(edif, key=chave)
    passo = len(o) / maximo
    return [o[int((i + 0.5) * passo)] for i in range(maximo)]


def monta(fs, folha, escala):
    """Devolve (totais por componente, quadros). Cada quadro traz os pedaços etiquetados."""
    mm = escala / 1000.0
    princ, malha, edif, urbana = escolhe_principais(fs, escala)
    r = folha.boundingBox()
    nx = max(1, round(r.width() / (K.LADO_QUADRO_MM * mm)))
    ny = max(1, round(r.height() / (K.LADO_QUADRO_MM * mm)))
    cw, ch = r.width() / nx, r.height() / ny
    lado = max(cw, ch) * (1 + 2 * K.MARGEM)
    totais = {c: 0.0 for c in K.COMPONENTES}
    for comp, lst in princ.items():
        for _, g in lst:
            totais[comp] += g.length() if K.COMPONENTES[comp][1] == "linha" else g.area()
    totais["edificacao"] = float(len(edif))
    tem_vegetacao = any(f["componente"] == "vegetacao" for f in fs)
    idx_malha = QgsSpatialIndex()
    for i, g in enumerate(malha):
        f = QgsFeature(i)
        f.setGeometry(g)
        idx_malha.addFeature(f)
    quadros, n = [], 0
    for j in range(ny):
        for i in range(nx):
            n += 1
            nucleo = QgsRectangle(r.xMinimum() + i * cw, r.yMaximum() - (j + 1) * ch,
                                  r.xMinimum() + (i + 1) * cw, r.yMaximum() - j * ch)
            caixa = QgsGeometry.fromRect(nucleo)
            c = nucleo.center()
            q = {"nome": f"Q{n:02d}", "tipo": "quadro",
                 "nucleo": [nucleo.xMinimum(), nucleo.yMinimum(), nucleo.xMaximum(), nucleo.yMaximum()],
                 "x0": c.x() - lado / 2, "y1": c.y() + lado / 2, "res": lado / K.PIXELS,
                 "tem_vegetacao": tem_vegetacao, "pedacos": []}
            for comp, lst in princ.items():
                if comp == "edificacao":
                    continue
                dim = 1 if K.COMPONENTES[comp][1] == "linha" else 2
                ped = []
                for tipo, g in lst:
                    if not g.boundingBox().intersects(nucleo):
                        continue
                    p = _limpa(g.intersection(caixa), dim)
                    if p.isEmpty():
                        continue
                    med = p.length() if dim == 1 else p.area()
                    if (med / mm if dim == 1 else med / mm**2) >= (
                            K.MIN_PEDACO_MM if dim == 1 else min(K.MIN_MM[comp], K.MIN_PEDACO_MM**2) / 2):
                        ped.append((med, tipo, p))
                ped.sort(key=lambda t: -t[0])
                for k, (med, tipo, p) in enumerate(ped[:K.MAX_POR_QUADRO[comp]], 1):
                    q["pedacos"].append({"etiqueta": f"{K.LETRA[comp]}{k}", "comp": comp, "tipo": tipo,
                                         "medida": med, "wkt": p.asWkt(1)})
            ruas = [malha[k].intersection(caixa) for k in idx_malha.intersects(nucleo)]
            ruas = _limpa(QgsGeometry.collectGeometry([g for g in ruas if not g.isEmpty()]), 1) if ruas \
                else QgsGeometry()
            if not ruas.isEmpty() and ruas.length() / mm >= K.MIN_MALHA_MM:
                totais["arruamento"] += ruas.length()
                q["pedacos"].append({"etiqueta": "R1", "comp": "arruamento", "tipo": "malha de ruas (todas juntas)",
                                     "medida": ruas.length(), "wkt": ruas.asWkt(1)})
            quadros.append(q)
    # recortes de edificação
    esc = sorteio_regular(edif, K.MAX_EDIFICACOES)
    por_img = K.MOSAICO**2
    for a in range(0, len(esc), por_img):
        bloco = esc[a:a + por_img]
        q = {"nome": f"E{a // por_img + 1:02d}", "tipo": "edificacoes", "pedacos": []}
        for k, (tipo, g) in enumerate(bloco, 1):
            q["pedacos"].append({"etiqueta": f"B{k}", "comp": "edificacao", "tipo": tipo, "medida": 1.0,
                                 "wkt": g.asWkt(1)})
        quadros.append(q)
    return totais, quadros


# ------------------------------------------------------------------ desenho

def renderiza(camada, src, contexto, ext, lado_px):
    """Imagem do trecho pedido e fração sem imagem."""
    ms = QgsMapSettings()
    ms.setLayers([camada])
    ms.setDestinationCrs(src)
    ms.setTransformContext(contexto)
    ms.setExtent(ext)
    ms.setOutputSize(QSize(lado_px, lado_px))
    ms.setOutputDpi(96)
    fundo = QColor(0, 0, 0, 0)
    ms.setBackgroundColor(fundo)
    fmt = QImage.Format.Format_ARGB32 if hasattr(QImage, "Format") else QImage.Format_ARGB32
    ms.setOutputImageFormat(fmt)
    job = QgsMapRendererParallelJob(ms)
    laco = QEventLoop()
    job.finished.connect(laco.quit)
    job.start()
    if job.isActive():
        (laco.exec if hasattr(laco, "exec") else laco.exec_)()
    img = job.renderedImage()
    vazio = tot = 0
    for y in range(0, img.height(), 24):
        for x in range(0, img.width(), 24):
            tot += 1
            vazio += img.pixelColor(x, y).alpha() < 128
    final = QImage(img.size(), QImage.Format.Format_RGB32 if hasattr(QImage, "Format") else QImage.Format_RGB32)
    final.fill(QColor(0, 0, 0))
    p = QPainter(final)
    p.drawImage(0, 0, img)
    p.end()
    return final, vazio / max(tot, 1)


def _caminho(g, px):
    cam = QPainterPath()
    ab = g.constGet()
    for parte in range(ab.partCount()):
        for anel in range(ab.ringCount(parte)):
            for v in range(ab.vertexCount(parte, anel)):
                pt = ab.vertexAt(QgsVertexId(parte, anel, v))
                q = px(pt.x(), pt.y())
                cam.moveTo(q) if v == 0 else cam.lineTo(q)
    return cam


def _traco(p, cam, cor, larg, estilo=None):
    for c, l in ((QColor(0, 0, 0, 150), larg + 1.6), (QColor(cor), larg)):
        pen = QPen(c, l)
        if estilo and l == larg:
            pen.setStyle(estilo)
        p.strokePath(cam, pen)


def _etiqueta(p, texto, pos, cor, ocupados, limite):
    fm = p.fontMetrics()
    w, h = fm.horizontalAdvance(texto) + 8, fm.height() + 2
    for dx, dy in ((0, 0), (0, -h), (0, h), (w, 0), (-w, 0), (w, -h), (-w, h), (0, -2 * h), (0, 2 * h),
                   (2 * w, 0), (-2 * w, 0)):
        x = min(max(pos.x() - w / 2 + dx, 2), limite - w - 2)
        y = min(max(pos.y() - h / 2 + dy, 2), limite - h - 2)
        r = QRectF(x, y, w, h)
        if not any(r.intersects(o) for o in ocupados):
            break
    ocupados.append(r)
    p.fillRect(r, QColor(0, 0, 0, 215))
    p.setPen(QPen(QColor(cor), 1.2))
    p.drawRect(r)
    p.drawText(r, Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag") else Qt.AlignCenter, texto)


def _fonte(p, tam):
    f = QFont("Arial")
    f.setPixelSize(tam)
    f.setWeight(NEGRITO)
    p.setFont(f)


def _ancora(g, vizinhas=(), livre=0.0):
    """Ponto da etiqueta. Na linha, o ponto mais perto do meio que fique a 'livre' metros das linhas vizinhas."""
    if g.type() == QgsWkbTypes.LineGeometry:
        maior = max(g.asGeometryCollection(), key=lambda x: x.length())
        melhor, dist = None, -1.0
        for fr in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.1, 0.9):
            pt = maior.interpolate(maior.length() * fr)
            d = min((pt.distance(v) for v in vizinhas), default=livre)
            if d >= livre:
                return pt.asPoint()
            if d > dist:
                melhor, dist = pt, d
        return melhor.asPoint()
    if g.type() == QgsWkbTypes.PolygonGeometry:
        maior = max(g.asGeometryCollection(), key=lambda x: x.area())
        a = maior.poleOfInaccessibility(max(maior.boundingBox().width() / 100, 1.0))
        return (a[0] if isinstance(a, tuple) else a).asPoint()
    return g.centroid().asPoint()


def _suaviza(p):
    p.setRenderHint(QPainter.RenderHint.Antialiasing if hasattr(QPainter, "RenderHint") else QPainter.Antialiasing)


def desenha_quadro(q, camada, src, contexto, pasta):
    """Grava NOME_imagem.jpg (só a imagem) e NOME_vetores.jpg (com os vetores). Devolve a fração sem imagem."""
    lado = q["res"] * K.PIXELS
    ext = QgsRectangle(q["x0"], q["y1"] - lado, q["x0"] + lado, q["y1"])
    img, vazio = renderiza(camada, src, contexto, ext, K.PIXELS)

    def px(x, y):
        return QPointF((x - q["x0"]) / q["res"], (q["y1"] - y) / q["res"])
    a, b = px(q["nucleo"][0], q["nucleo"][3]), px(q["nucleo"][2], q["nucleo"][1])
    tracejado = Qt.PenStyle.DashLine if hasattr(Qt, "PenStyle") else Qt.DashLine
    com = QImage(img)
    for alvo, vetores in ((img, False), (com, True)):
        p = QPainter(alvo)
        _suaviza(p)
        pen = QPen(QColor(255, 255, 255, 200), 1.5)
        pen.setStyle(tracejado)
        if vetores:
            ordem = ("vegetacao", "area_edificada", "massa_dagua", "drenagem", "arruamento", "via", "ferrovia")
            gs = [(d, QgsGeometry.fromWkt(d["wkt"])) for d in q["pedacos"]]
            gs.sort(key=lambda t: (ordem.index(t[0]["comp"]), t[0]["etiqueta"] != "R1"))
            for d, g in gs:
                malha = d["comp"] == "arruamento"
                _traco(p, _caminho(g, px), "#ffb000" if malha else K.COR[d["comp"]], 1.0 if malha else 2.0,
                       tracejado if d["comp"] in ("vegetacao", "drenagem") else None)
            _fonte(p, 17)
            ocupados = []
            for d, g in reversed(gs):
                viz = [o for e, o in gs if e is not d and e["comp"] == d["comp"]] if K.COMPONENTES[
                    d["comp"]][1] == "linha" else ()
                pt = _ancora(g, viz, 45 * q["res"])
                _etiqueta(p, d["etiqueta"], px(pt.x(), pt.y()),
                          "#ffb000" if d["comp"] == "arruamento" else K.COR[d["comp"]], ocupados, K.PIXELS)
        p.setPen(pen)
        p.drawRect(QRectF(a, b))
        p.end()
    img.save(os.path.join(pasta, q["nome"] + "_imagem.jpg"), "JPG", 88)
    com.save(os.path.join(pasta, q["nome"] + "_vetores.jpg"), "JPG", 88)
    return vazio


def desenha_edificacoes(q, camada, src, contexto, pasta, escala):
    """Um mosaico de recortes, cada um centrado em uma edificação da carta. Marca os recortes sem imagem."""
    lado = K.LADO_RECORTE_MM * escala / 1000.0
    cel = K.PIXELS // K.MOSAICO
    img = QImage(K.PIXELS, K.PIXELS, QImage.Format.Format_RGB32 if hasattr(QImage, "Format")
                 else QImage.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    _suaviza(p)
    for k, d in enumerate(q["pedacos"]):
        g = QgsGeometry.fromWkt(d["wkt"])
        c = g.centroid().asPoint()
        ext = QgsRectangle(c.x() - lado / 2, c.y() - lado / 2, c.x() + lado / 2, c.y() + lado / 2)
        rec, vazio = renderiza(camada, src, contexto, ext, cel - 6)
        ox, oy = (k % K.MOSAICO) * cel + 3, (k // K.MOSAICO) * cel + 3
        p.drawImage(ox, oy, rec)
        if vazio > 0.5:
            d["sem_imagem"] = True
        esc = (cel - 6) / lado

        def px(x, y, ox=ox, oy=oy, c=c, esc=esc):
            return QPointF(ox + (x - c.x() + lado / 2) * esc, oy + (c.y() + lado / 2 - y) * esc)
        if g.type() == QgsWkbTypes.PolygonGeometry:
            _traco(p, _caminho(g, px), "#ffe600", 1.6)
        raio = escala / 1000.0 * esc
        centro = QPointF(ox + (cel - 6) / 2, oy + (cel - 6) / 2)
        for cor, l in ((QColor(0, 0, 0, 150), 3.0), (QColor("#ffe600"), 1.4)):
            p.setPen(QPen(cor, l))
            p.drawEllipse(centro, raio, raio)
        _fonte(p, 17)
        _etiqueta(p, d["etiqueta"], QPointF(ox + 20, oy + 14), "#ffffff", [], K.PIXELS)
    p.end()
    img.save(os.path.join(pasta, q["nome"] + "_recortes.jpg"), "JPG", 88)


def ponto_no_terreno(q, x, y):
    return QgsPointXY(q["x0"] + x * q["res"], q["y1"] - y * q["res"])
