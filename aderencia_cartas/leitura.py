"""Abre os vetores de uma carta (GeoPackage, shapefiles, pasta ou zip) e os separa por componente."""
import os
import shutil
import zipfile

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest, QgsGeometry,
                       QgsProject, QgsProviderRegistry, QgsRectangle, QgsVectorLayer, QgsWkbTypes)

from . import classes

EXTENSOES = (".gpkg", ".shp")
LADO_GRAUS = {25000: 0.125, 50000: 0.25, 100000: 0.5, 250000: (1.5, 1.0)}
SIRGAS = QgsCoordinateReferenceSystem("EPSG:4674")


class ErroCarta(Exception):
    """Problema nos dados da carta, com texto para o operador."""


def nome_da_carta(caminho):
    return os.path.splitext(os.path.basename(caminho.rstrip("/\\")))[0]


def cartas_da_pasta(pasta):
    """Uma carta por zip ou gpkg; uma por subpasta que tenha shapefiles; ou a própria pasta."""
    achadas, soltos = [], False
    for n in sorted(os.listdir(pasta)):
        p = os.path.join(pasta, n)
        if os.path.isdir(p):
            if _arquivos(p):
                achadas.append(p)
        elif n.lower().endswith((".zip", ".gpkg")):
            achadas.append(p)
        elif n.lower().endswith(".shp"):
            soltos = True
    return achadas + ([pasta] if soltos else [])


def _arquivos(raiz):
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(raiz) for f in fs if f.lower().endswith(EXTENSOES))


MAX_ARQUIVOS_ZIP, MAX_BYTES_ZIP = 5000, 4 * 1024**3


def _abre_zip(caminho, destino):
    """Extrai só o que interessa. zipfile já descarta caminhos que saem da pasta."""
    shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino)
    querer = (".gpkg", ".shp", ".shx", ".dbf", ".prj", ".cpg")
    try:
        with zipfile.ZipFile(caminho) as z:
            itens = [i for i in z.infolist() if i.filename.lower().endswith(querer)]
            if len(itens) > MAX_ARQUIVOS_ZIP or sum(i.file_size for i in itens) > MAX_BYTES_ZIP:
                raise ErroCarta("o zip é grande demais para uma carta; descompacte e use a pasta")
            for i in itens:
                z.extract(i, destino)
    except zipfile.BadZipFile as e:
        raise ErroCarta("o arquivo zip está danificado") from e


def camadas(caminho, pasta_temporaria):
    """Devolve [(tabela, geometria, QgsVectorLayer)] das tabelas que interessam, a moldura e os avisos."""
    if caminho.lower().endswith(".zip"):
        _abre_zip(caminho, pasta_temporaria)
        arquivos = _arquivos(pasta_temporaria)
    elif os.path.isdir(caminho):
        arquivos = _arquivos(caminho)
    else:
        arquivos = [caminho]
    if not arquivos:
        raise ErroCarta("não há GeoPackage nem shapefile")
    lista, moldura, avisos, todas = [], None, [], []
    for arq in arquivos:
        if arq.lower().endswith(".gpkg"):
            with open(arq, "rb") as f:
                if f.read(15) != b"SQLite format 3":
                    raise ErroCarta(f"{os.path.basename(arq)} não é um GeoPackage")
            subs = QgsProviderRegistry.instance().providerMetadata("ogr").querySublayers(arq)
            fontes = sorted({s.name() for s in subs})
            fontes = [(n, f"{arq}|layername={n}") for n in fontes]
        else:
            with open(arq, "rb") as f:
                if f.read(4) != b"\x00\x00\x27\x0a":
                    raise ErroCarta(f"{os.path.basename(arq)} não é um shapefile")
            fontes = [(os.path.splitext(os.path.basename(arq))[0], arq)]
        for nome, uri in fontes:
            tab, geo = classes.nome_tabela(nome)
            todas.append(tab)
            e_moldura = tab in ("aux_moldura", "moldura")
            if not e_moldura and classes.componente(tab) is None:
                continue
            c = QgsVectorLayer(uri, nome, "ogr")
            if not c.isValid():
                avisos.append(f"camada {tab} não abriu")
                continue
            if not c.crs().isValid():
                c.setCrs(SIRGAS)
                avisos.append(f"camada {tab} sem sistema de coordenadas; foi suposto SIRGAS 2000 geográfico")
            if e_moldura:
                if c.featureCount():
                    moldura = c
            elif c.featureCount() != 0:
                lista.append((tab, geo, c))
    presentes = {t for t, _, _ in lista}
    lista = [x for x in lista if not (set(classes.SUPERCLASSE.get(x[0], ())) & presentes)]
    if not lista:
        raise ErroCarta("nenhuma camada conhecida da EDGV 3.0 ou 2.1.3")
    return lista, moldura, avisos, classes.modelagem(todas)


def transforma(origem, destino):
    return QgsCoordinateTransform(origem, destino, QgsProject.instance().transformContext())


def _moldura_deduzida(lista, escala):
    """Sem camada de moldura: usa a folha padrão que contém o centro dos dados."""
    ext = QgsRectangle()
    for _, _, c in lista:
        r = c.extent()
        if r.isEmpty() and r.width() == 0 and r.height() == 0:
            continue
        r = transforma(c.crs(), SIRGAS).transformBoundingBox(r)
        ext = QgsRectangle(r) if ext.isNull() or ext.isEmpty() else _une(ext, r)
    lado = LADO_GRAUS.get(escala)
    if lado:
        lx, ly = lado if isinstance(lado, tuple) else (lado, lado)
        cx, cy = ext.center().x(), ext.center().y()
        x0, y0 = (cx // lx) * lx, (cy // ly) * ly
        folha = QgsRectangle(x0, y0, x0 + lx, y0 + ly)
        if ext.width() <= lx * 1.1 and ext.height() <= ly * 1.1:
            return folha, "folha padrão deduzida da posição dos dados"
    return ext, "extensão dos dados, porque eles não cabem em uma folha padrão desta escala"


def _une(a, b):
    a = QgsRectangle(a)
    a.combineExtentWith(b)
    return a


def src_metrico(centro):
    """Zona UTM do centro da folha: SIRGAS 2000 no Brasil, WGS 84 fora."""
    zona = int((centro.x() + 180) // 6) + 1
    if centro.y() < 0 and 18 <= zona <= 25:
        cod = 31960 + zona
    elif centro.y() >= 0 and 18 <= zona <= 22:
        cod = 31954 + zona
    else:
        cod = (32600 if centro.y() >= 0 else 32700) + zona
    return QgsCoordinateReferenceSystem.fromEpsgId(cod)


def le_moldura(moldura, lista, escala):
    """Devolve (geometria em SIRGAS geográfico, SRC métrico, origem, escala lida ou None)."""
    lida = None
    if moldura:
        f = next(moldura.getFeatures())
        g = QgsGeometry(f.geometry())
        g = g.densifyByCount(8)
        g.transform(transforma(moldura.crs(), SIRGAS))
        a = {classes.sem_acento(k): v for k, v in f.attributeMap().items()}
        try:
            lida = int(str(a.get("escala", "")).replace("1:", "").replace(".", ""))
        except ValueError:
            pass
        if lida is None:  # tamanho da folha diz a escala
            lado = g.boundingBox().height()
            lida = next((e for e, v in LADO_GRAUS.items()
                         if abs(lado - (v[1] if isinstance(v, tuple) else v)) < 0.01), None)
        origem = "camada de moldura da carta"
    else:
        r, origem = _moldura_deduzida(lista, escala)
        g = QgsGeometry.fromRect(r).densifyByCount(8)
    return g, src_metrico(g.boundingBox().center()), origem, lida


def feicoes(lista, moldura, src):
    """Lê, projeta para metros, recorta na moldura e interpreta os atributos."""
    folha = QgsGeometry(moldura)
    folha.transform(transforma(SIRGAS, src))
    motor = QgsGeometry.createGeometryEngine(folha.constGet())
    motor.prepareGeometry()
    saida = []
    for tab, _, c in lista:
        t = transforma(c.crs(), src)
        pedido = QgsFeatureRequest().setFilterRect(
            transforma(SIRGAS, c.crs()).transformBoundingBox(moldura.boundingBox()))
        nomes = c.fields().names()
        for f in c.getFeatures(pedido):
            if not f.hasGeometry():
                continue
            info = classes.interpreta(tab, dict(zip(nomes, (None if _nulo(v) else v for v in f.attributes()))))
            if info is None:
                continue
            g = QgsGeometry(f.geometry())
            if g.transform(t) != 0:
                continue
            if not motor.contains(g.constGet()):
                if not g.isGeosValid():
                    g = g.makeValid()
                g = g.intersection(folha)
                if g.isEmpty():
                    continue
            tipo = QgsWkbTypes.geometryType(g.wkbType())
            partes = [p for p in g.asGeometryCollection() if p.type() == tipo] or [g]
            for p in partes:
                if p.type() == QgsWkbTypes.PolygonGeometry and not p.isGeosValid():
                    p = p.makeValid()
                saida.append(dict(info, geom=p, tabela=c.name(), fid=f.id()))
    return saida, folha


def _nulo(v):
    return v is None or (hasattr(v, "isNull") and v.isNull())
