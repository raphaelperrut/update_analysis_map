"""Divide a carta em quadros, escolhe as feições principais e desenha as imagens que a IA vai ver."""
import os

from qgis.core import (QgsFeature, QgsGeometry, QgsMapRendererParallelJob, QgsMapSettings, QgsPointXY,
                       QgsRectangle, QgsSpatialIndex, QgsVertexId, QgsWkbTypes)
from qgis.PyQt.QtCore import QEventLoop, QPointF, QRectF, QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

from . import classes as K
from . import geometria, limite

COR_VAO = "#ffffff"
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


def trechos_de_rua(malha, folha, escala):
    """Recortes a distâncias iguais ao longo da malha: [(centro, ruas dentro do recorte)]."""
    linhas = [p for g in malha for p in g.intersection(folha).asGeometryCollection()
              if p.type() == QgsWkbTypes.LineGeometry and p.length() > 0]
    total = sum(p.length() for p in linhas)
    if total < K.MIN_MALHA_MM * escala / 1000.0:
        return 0.0, []

    def chave(g):
        p = g.centroid().asPoint()
        faixa = int(p.y() // 1500)
        return faixa, p.x() if faixa % 2 else -p.x()
    linhas.sort(key=chave)
    lado = K.LADO_RECORTE_RUA_MM * escala / 1000.0
    n = max(1, min(K.MAX_RECORTES_RUA, round(total / (2 * lado))))
    alvos = [(i + 0.5) * total / n for i in range(n)]
    idx = QgsSpatialIndex()
    for i, g in enumerate(linhas):
        f = QgsFeature(i)
        f.setGeometry(g)
        idx.addFeature(f)
    saida, andado = [], 0.0
    for g in linhas:
        while alvos and alvos[0] <= andado + g.length():
            c = g.interpolate(alvos.pop(0) - andado).asPoint()
            r = QgsRectangle(c.x() - lado / 2, c.y() - lado / 2, c.x() + lado / 2, c.y() + lado / 2)
            dentro = _limpa(QgsGeometry.collectGeometry(
                [linhas[k].intersection(QgsGeometry.fromRect(r)) for k in idx.intersects(r)]), 1)
            if not dentro.isEmpty():
                saida.append((c, dentro))
        andado += g.length()
    return total, saida


def vaos_de_cobertura(fs, folha, escala):
    """Partes da folha sem vegetação, água nem área edificada na carta. É conta de geometria, sem imagem."""
    mm = escala / 1000.0
    cheio = une([f["geom"].makeValid() for f in fs if f["componente"] in ("vegetacao", "massa_dagua", "area_edificada")
                 and f["geom"].type() == QgsWkbTypes.PolygonGeometry])
    vao = folha.difference(cheio)
    if vao.isEmpty() or vao.area() > K.MAX_VAO_NA_FOLHA * folha.area():
        return [], vao.isEmpty()
    vao = vao.buffer(-0.5 * mm, 4).buffer(0.5 * mm, 4).intersection(folha)  # tira frestas entre polígonos vizinhos
    return [p for p in vao.asGeometryCollection() if p.type() == QgsWkbTypes.PolygonGeometry
            and p.area() / mm**2 >= K.MIN_MM["vegetacao"]], True


def monta(fs, folha, escala, brasil=None, visivel=None):
    """Devolve (totais por componente, quadros). Cada quadro traz os pedaços etiquetados.

    brasil e visivel só vêm em folha de fronteira (ver limite.py): quadro todo fora do Brasil não é feito.
    """
    mm = escala / 1000.0
    princ, malha, edif, urbana = escolhe_principais(fs, escala)
    r = folha.boundingBox()
    alvo = (K.LADO_QUADRO_MM if escala <= 50000 else K.LADO_QUADRO_MENOR_MM) * mm
    nx = max(1, round(r.width() / alvo))
    ny = max(1, round(r.height() / alvo))
    cw, ch = r.width() / nx, r.height() / ny
    lado = max(cw, ch) * (1 + 2 * K.MARGEM)
    totais = {c: 0.0 for c in K.COMPONENTES}
    for comp, lst in princ.items():
        for _, g in lst:
            totais[comp] += g.length() if K.COMPONENTES[comp][1] == "linha" else g.area()
    totais["edificacao"] = float(len(edif))
    tem_vegetacao = any(f["componente"] == "vegetacao" for f in fs)
    # perto da divisa a cobertura da carta pode parar um pouco antes do limite: essa faixa não conta como vão
    util = folha if brasil is None else folha.intersection(brasil.buffer(-limite.faixa(escala), 8))
    vaos, fecha = vaos_de_cobertura(fs, util, escala) if tem_vegetacao and not util.isEmpty() else ([], False)
    idx = QgsSpatialIndex()
    for i, f in enumerate(fs):
        x = QgsFeature(i)
        x.setGeometry(f["geom"])
        idx.addFeature(x)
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
                 "tem_vegetacao": tem_vegetacao, "cobertura_fecha": fecha, "pedacos": []}
            for comp, lst in princ.items():
                if comp not in K.MAX_POR_QUADRO:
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
            ped = [p for g in vaos for p in _limpa(g.intersection(caixa), 2).asGeometryCollection()]
            ped = sorted((p for p in ped if p.area() / mm**2 >= K.MIN_MM["vegetacao"] / 2), key=lambda p: -p.area())
            for k, p in enumerate(ped[:K.MAX_VAOS], 1):
                q["pedacos"].append({"etiqueta": f"L{k}", "comp": "vegetacao", "tipo": "vão sem cobertura", "vao": True,
                                     "medida": p.area(), "wkt": p.asWkt(1)})
            # o resto da carta entra no desenho, fino e sem etiqueta, para a IA saber que já está lá
            q["fundo"] = [(("arruamento" if fs[k]["malha"] else fs[k]["componente"]), fs[k]["geom"])
                          for k in idx.intersects(nucleo)]
            if brasil is not None:
                if not q["pedacos"] and caixa.intersection(brasil).area() < 0.01 * caixa.area():
                    continue
                if caixa.difference(visivel).area() > 0:
                    q["cortado"] = True
            quadros.append(q)
    # recortes de rua
    totais["arruamento"], ruas = trechos_de_rua(malha, folha, escala)
    for a in range(0, len(ruas), K.MOSAICO**2):
        q = {"nome": f"S{a // K.MOSAICO**2 + 1:02d}", "tipo": "ruas", "pedacos": []}
        for k, (c, g) in enumerate(ruas[a:a + K.MOSAICO**2], 1):
            q["pedacos"].append({"etiqueta": f"R{k}", "comp": "arruamento", "tipo": "ruas do recorte",
                                 "medida": g.length(), "wkt": g.asWkt(1), "centro": [c.x(), c.y()]})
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

def renderiza(camada, src, contexto, ext, lado_px, visivel=None):
    """Imagem do trecho pedido e fração sem imagem. O que está fora de visivel sai em cinza."""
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
    fora = QgsGeometry.fromRect(ext).difference(visivel) if visivel is not None else QgsGeometry()
    if not fora.isEmpty():
        k = lado_px / ext.width()
        p.fillPath(_caminho(fora, lambda x, y: QPointF((x - ext.xMinimum()) * k, (ext.yMaximum() - y) * k)),
                   QColor(128, 128, 128))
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


def celula(q, nome):
    """Retângulo da célula no terreno: letra é a coluna, número é a linha, a partir do canto noroeste."""
    x0, y0, x1, y1 = q["nucleo"]
    lx, ly = (x1 - x0) / K.CELULAS, (y1 - y0) / K.CELULAS
    i, j = ord(nome[0]) - 65, int(nome[1:]) - 1
    return QgsRectangle(x0 + i * lx, y1 - (j + 1) * ly, x0 + (i + 1) * lx, y1 - j * ly)


def _celulas(p, a, b):
    """Linhas finas e o nome de cada célula, nas duas imagens."""
    lx, ly = (b.x() - a.x()) / K.CELULAS, (b.y() - a.y()) / K.CELULAS
    p.setPen(QPen(QColor(255, 255, 255, 95), 1.0))
    for k in range(1, K.CELULAS):
        p.drawLine(QPointF(a.x() + k * lx, a.y()), QPointF(a.x() + k * lx, b.y()))
        p.drawLine(QPointF(a.x(), a.y() + k * ly), QPointF(b.x(), a.y() + k * ly))
    _fonte(p, 14)
    for i in range(K.CELULAS):
        for j in range(K.CELULAS):
            for cor, d in ((QColor(0, 0, 0, 200), 1), (QColor(255, 255, 255, 220), 0)):
                p.setPen(QPen(cor, 1))
                p.drawText(QPointF(a.x() + i * lx + 4 + d, a.y() + j * ly + 15 + d), f"{chr(65 + i)}{j + 1}")


def desenha_quadro(q, camada, src, contexto, pasta, visivel=None):
    """Grava NOME_imagem.jpg (só a imagem) e NOME_vetores.jpg (com os vetores). Devolve a fração sem imagem."""
    lado = q["res"] * K.PIXELS
    ext = QgsRectangle(q["x0"], q["y1"] - lado, q["x0"] + lado, q["y1"])
    img, vazio = renderiza(camada, src, contexto, ext, K.PIXELS, visivel)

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
            for comp, g in sorted(q.get("fundo", ()), key=lambda t: t[0] != "vegetacao"):
                if g.type() == QgsWkbTypes.PointGeometry:
                    pt = px(g.centroid().asPoint().x(), g.centroid().asPoint().y())
                    p.fillRect(QRectF(pt.x() - 2, pt.y() - 2, 4, 4), QColor(K.COR[comp]))
                else:
                    p.strokePath(_caminho(g, px), QPen(QColor(K.COR[comp]), 0.9))
            gs = [(d, QgsGeometry.fromWkt(d["wkt"])) for d in q["pedacos"]]
            gs.sort(key=lambda t: ordem.index(t[0]["comp"]))
            for d, g in gs:
                _traco(p, _caminho(g, px), COR_VAO if d.get("vao") else K.COR[d["comp"]], 2.0,
                       tracejado if d["comp"] in ("vegetacao", "drenagem") else None)
            _fonte(p, 17)
            ocupados = []
            for d, g in reversed(gs):
                viz = [o for e, o in gs if e is not d and e["comp"] == d["comp"]] if K.COMPONENTES[
                    d["comp"]][1] == "linha" else ()
                pt = _ancora(g, viz, 45 * q["res"])
                _etiqueta(p, d["etiqueta"], px(pt.x(), pt.y()),
                          COR_VAO if d.get("vao") else K.COR[d["comp"]], ocupados, K.PIXELS)
        _celulas(p, a, b)
        p.setPen(pen)
        p.drawRect(QRectF(a, b))
        p.end()
    img.save(os.path.join(pasta, q["nome"] + "_imagem.jpg"), "JPG", 88)
    com.save(os.path.join(pasta, q["nome"] + "_vetores.jpg"), "JPG", 88)
    return vazio


def desenha_recortes(q, camada, src, contexto, pasta, escala, visivel=None):
    """Um mosaico de recortes centrados em edificações ou em ruas da carta. Marca os recortes sem imagem."""
    ruas = q["tipo"] == "ruas"
    lado = (K.LADO_RECORTE_RUA_MM if ruas else K.LADO_RECORTE_MM) * escala / 1000.0
    cel = K.PIXELS // K.MOSAICO
    img = QImage(K.PIXELS, K.PIXELS, QImage.Format.Format_RGB32 if hasattr(QImage, "Format")
                 else QImage.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    _suaviza(p)
    for k, d in enumerate(q["pedacos"]):
        g = QgsGeometry.fromWkt(d["wkt"])
        c = QgsPointXY(*d["centro"]) if ruas else g.centroid().asPoint()
        ext = QgsRectangle(c.x() - lado / 2, c.y() - lado / 2, c.x() + lado / 2, c.y() + lado / 2)
        rec, vazio = renderiza(camada, src, contexto, ext, cel - 6, visivel)
        ox, oy = (k % K.MOSAICO) * cel + 3, (k // K.MOSAICO) * cel + 3
        p.drawImage(ox, oy, rec)
        if vazio > 0.5:
            d["sem_imagem"] = True
        esc = (cel - 6) / lado

        def px(x, y, ox=ox, oy=oy, c=c, esc=esc):
            return QPointF(ox + (x - c.x() + lado / 2) * esc, oy + (c.y() + lado / 2 - y) * esc)
        p.save()
        p.setClipRect(QRectF(ox, oy, cel - 6, cel - 6))
        if g.type() != QgsWkbTypes.PointGeometry:
            _traco(p, _caminho(g, px), "#ffe600", 1.6)
        if not ruas:
            raio = escala / 1000.0 * esc
            centro = QPointF(ox + (cel - 6) / 2, oy + (cel - 6) / 2)
            for cor, l in ((QColor(0, 0, 0, 150), 3.0), (QColor("#ffe600"), 1.4)):
                p.setPen(QPen(cor, l))
                p.drawEllipse(centro, raio, raio)
        p.restore()
        _fonte(p, 17)
        _etiqueta(p, d["etiqueta"], QPointF(ox + 20, oy + 14), "#ffffff", [], K.PIXELS)
    p.end()
    img.save(os.path.join(pasta, q["nome"] + "_recortes.jpg"), "JPG", 88)

