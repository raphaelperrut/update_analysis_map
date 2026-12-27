"""Sequência de trabalho: preparar a carta, guardar respostas e calcular a nota.

Tudo fica em uma pasta por carta, então dá para interromper e continuar de onde parou.
    <saída>/<carta>/tarefa.json, quadros/, respostas/, INSTRUCOES.md, resultado.json, marcas.gpkg
Pode ser usado pela janela do plugin ou por um agente, no console do QGIS:
    from aderencia_cartas import motor
"""
import json
import os
import re
import shutil

from qgis.core import (QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry,
                       QgsProject, QgsRectangle, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes)
from qgis.PyQt.QtCore import QVariant

from . import classes as K
from . import ia, leitura, nota, quadros

VERSAO = "0.1.0"


def nome_seguro(n):
    return re.sub(r"[^\w\-. ]+", "_", n).strip(" .") or "carta"


def pasta_da_carta(saida, nome):
    return os.path.join(saida, nome_seguro(nome))


def _grava(caminho, obj):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, caminho)


def _le(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def prepara(caminho, nome, escala, data_vetores, imagem, data_imagem, saida, avanco=lambda feito, total: True):
    """Lê a carta, desenha os quadros e grava a tarefa. Devolve a tarefa.

    imagem é uma camada raster do QGIS (arquivo ou serviço). avanco devolve False para cancelar.
    """
    pasta = pasta_da_carta(saida, nome)
    arq = os.path.join(pasta, "tarefa.json")
    assinatura = [os.path.abspath(caminho), _marca_de_tempo(caminho), escala, imagem.source(), VERSAO]
    if os.path.exists(arq):
        t = _le(arq)
        if t.get("assinatura") == assinatura:
            t.update(data_vetores=data_vetores, data_imagem=data_imagem)
            _grava(arq, t)
            return t
    for sub in ("quadros", "respostas"):
        shutil.rmtree(os.path.join(pasta, sub), ignore_errors=True)
        os.makedirs(os.path.join(pasta, sub))
    lista, moldura, avisos, modelo = leitura.camadas(caminho, os.path.join(pasta, "vetores"))
    folha_geo, src, origem, lida = leitura.le_moldura(moldura, lista, escala)
    if lida and lida != escala:
        avisos.append(f"a moldura indica 1:{lida}, mas a escala escolhida foi 1:{escala}")
    fs, folha = leitura.feicoes(lista, folha_geo, src)
    if not fs:
        raise leitura.ErroCarta("nenhuma feição conferível dentro da moldura")
    totais, qs = quadros.monta(fs, folha, escala)
    ctx = QgsProject.instance().transformContext()
    pq = os.path.join(pasta, "quadros")
    for i, q in enumerate(qs):
        if not avanco(i, len(qs)):
            return None
        if q["tipo"] == "quadro":
            q["sem_imagem"] = round(quadros.desenha_quadro(q, imagem, src, ctx, pq), 3)
            if q["sem_imagem"] > 0.6:
                for p in q["pedacos"]:
                    p["sem_imagem"] = True
        else:
            quadros.desenha_edificacoes(q, imagem, src, ctx, pq, escala)
    if all(q.get("sem_imagem", 0) > 0.6 for q in qs if q["tipo"] == "quadro"):
        raise leitura.ErroCarta("a imagem escolhida não cobre esta carta")
    _grava_lidas(os.path.join(pasta, "carta_lida.gpkg"), fs, src)
    t = {"assinatura": assinatura, "versao": VERSAO, "nome": nome, "caminho": caminho, "escala": escala,
         "modelagem": modelo, "data_vetores": data_vetores, "data_imagem": data_imagem,
         "imagem": imagem.name(), "src": src.authid(), "moldura": origem, "folha": folha.asWkt(1),
         "totais": totais, "avisos": avisos, "quadros": qs}
    _grava(arq, t)
    _escreve_instrucoes(pasta, t)
    return t


def _marca_de_tempo(caminho):
    if os.path.isdir(caminho):
        return max((os.path.getmtime(a) for a in leitura._arquivos(caminho)), default=0)
    return os.path.getmtime(caminho)


def _escreve_instrucoes(pasta, t):
    with open(os.path.join(pasta, "INSTRUCOES.md"), "w", encoding="utf-8") as f:
        f.write(ia.instrucoes_agente(t["escala"], pendentes(pasta, t)))


def precisa_de_ia(q):
    if q["tipo"] == "quadro":
        return q["sem_imagem"] <= 0.6
    return any(not p.get("sem_imagem") for p in q["pedacos"])


def pendentes(pasta, t):
    return [q for q in t["quadros"] if precisa_de_ia(q)
            and not os.path.exists(os.path.join(pasta, "respostas", q["nome"] + ".json"))]


def guarda_resposta(pasta, q, resposta, uso=None):
    """Valida antes de gravar, para uma resposta ruim nunca entrar na conta."""
    ia.valida(q, resposta)
    if uso:
        resposta = dict(resposta, uso=uso)
    _grava(os.path.join(pasta, "respostas", q["nome"] + ".json"), resposta)


# ------------------------------------------------------------------ resultado

CAMPOS_MARCA = [("quadro", "s"), ("etiqueta", "s"), ("conjunto", "s"), ("componente", "s"), ("tipo", "s"),
                ("medida", "d"), ("marca", "s"), ("parte", "i"), ("observacao", "s")]
CAMPOS_NOVA = [("quadro", "s"), ("conjunto", "s"), ("componente", "s"), ("tipo", "s"), ("medida", "d"),
               ("conta", "i"), ("observacao", "s")]


def _campos(desc):
    c = QgsFields()
    for n, t in desc:
        c.append(QgsField(n, {"s": QVariant.String, "d": QVariant.Double, "i": QVariant.Int}[t]))
    return c


def _grava_camada(arq, nome, desc, wkb, src, linhas):
    op = QgsVectorFileWriter.SaveVectorOptions()
    op.driverName = "GPKG"
    op.layerName = nome
    op.fileEncoding = "UTF-8"
    acao = getattr(QgsVectorFileWriter, "ActionOnExistingFile", QgsVectorFileWriter)
    op.actionOnExistingFile = acao.CreateOrOverwriteLayer if os.path.exists(arq) else acao.CreateOrOverwriteFile
    campos = _campos(desc)
    w = QgsVectorFileWriter.create(arq, campos, wkb, src, QgsProject.instance().transformContext(), op)
    if w.hasError():
        raise OSError(w.errorMessage())
    for g, vals in linhas:
        f = QgsFeature(campos)
        g = QgsGeometry(g)
        g.convertToMultiType()
        f.setGeometry(g)
        f.setAttributes([vals.get(n) for n, _ in desc])
        w.addFeature(f)
    del w


WKB = {"l": QgsWkbTypes.MultiLineString, "a": QgsWkbTypes.MultiPolygon, "p": QgsWkbTypes.MultiPoint}
GEOM = {"l": QgsWkbTypes.LineGeometry, "a": QgsWkbTypes.PolygonGeometry, "p": QgsWkbTypes.PointGeometry}


def _grava_lidas(arq, fs, src):
    if os.path.exists(arq):
        os.remove(arq)
    desc = [("componente", "s"), ("tipo", "s"), ("malha", "i"), ("generica", "i"), ("camada", "s")]
    for s in "lap":
        linhas = [(f["geom"], {"componente": f["componente"], "tipo": f["tipo"], "malha": int(f["malha"]),
                               "generica": int(f["generica"]), "camada": f["tabela"]})
                  for f in fs if f["geom"].type() == GEOM[s]]
        _grava_camada(arq, "lida_" + s, desc, WKB[s], src, linhas)


def _lidas(pasta):
    por = {c: [] for c in K.COMPONENTES}
    malha, tipos_veg = [], set()
    for s in "lap":
        c = QgsVectorLayer(f"{os.path.join(pasta, 'carta_lida.gpkg')}|layername=lida_{s}", "x", "ogr")
        for f in c.getFeatures():
            por[f["componente"]].append(QgsGeometry(f.geometry()))
            if f["malha"]:
                malha.append(QgsGeometry(f.geometry()))
            if f["componente"] == "vegetacao":
                tipos_veg.add(f["tipo"])
    return por, malha, tipos_veg


def _novas(t, respostas, pasta):
    """Põe no terreno o que a IA apontou como novo e desconta o que já está na carta."""
    mm = t["escala"] / 1000.0
    por, malha, tipos_veg = _lidas(pasta)
    folha = QgsGeometry.fromWkt(t["folha"])
    antigas = {}

    def antiga(comp):
        if comp not in antigas:
            g = quadros.une(por[comp])
            antigas[comp] = g.buffer(K.FOLGA_MM[comp] * mm, 4) if comp in K.FOLGA_MM and not g.isEmpty() else g
        return antigas[comp]
    # km de rua por km² de área edificada, medidos na própria carta
    urb = quadros.une(por["area_edificada"])
    dens = None
    if not urb.isEmpty() and malha:
        m = quadros.une(malha)
        dens = m.intersection(urb).length() / urb.area()
    ja = {c: [] for c in K.COMPONENTES}
    ja_malha, saida, avisos = [], [], []
    ordem = {"area_edificada": 0, "malha_de_ruas": 1}
    itens = [(q, v) for q, r in respostas for v in r["novas"]]
    itens.sort(key=lambda x: ordem.get(x[1]["conjunto"], 2))
    for q, v in itens:
        c = v["conjunto"]
        comp = "arruamento" if c == "malha_de_ruas" else c
        pts = [quadros.ponto_no_terreno(q, x, y) for x, y in v["pontos"]]
        recorte = QgsGeometry.fromRect(_ret(q["nucleo"])).intersection(folha)
        info = {"quadro": q["nome"], "conjunto": K.COMPONENTES[comp][0], "componente": comp, "tipo": c,
                "observacao": v["observacao"], "conta": 1}
        if c == "edificacao":
            for p in pts:
                g = QgsGeometry.fromPointXY(p)
                dentro = any(u.contains(g) for u in [antiga("area_edificada")] + ja["area_edificada"]
                             if not u.isEmpty())
                if recorte.contains(g) and not dentro and not antiga(comp).contains(g) and not any(
                        g.distance(o) < K.FOLGA_MM[comp] * mm for o in ja[comp]):
                    ja[comp].append(g)
                    saida.append((g, dict(info, medida=1.0)))
            continue
        if ia.TIPOS_NOVOS[c][0] == "linha":
            g = QgsGeometry.fromPolylineXY(pts).intersection(recorte)
            for o in [antiga(comp)] + [x.buffer(K.FOLGA_MM[comp] * mm, 4) for x in ja[comp]]:
                if not o.isEmpty():
                    g = g.difference(o)
            g = quadros._limpa(g, 1)
            if g.isEmpty() or g.length() / mm < K.MIN_NOVA_MM[comp]:
                continue
            ja[comp].append(g)
            saida.append((g, dict(info, medida=g.length())))
            continue
        g = QgsGeometry.fromPolygonXY([pts + [pts[0]]])
        if not g.isGeosValid():
            g = g.makeValid()
        g = quadros._limpa(g, 2).intersection(recorte)
        if c == "malha_de_ruas":
            perto = [m.buffer(2 * mm, 4) for m in malha if m.boundingBox().intersects(g.boundingBox())]
            tirar = perto + ja_malha
        else:
            tirar = [antiga(comp)] + ja[comp]
        for o in tirar:
            if not o.isEmpty() and not g.isEmpty():
                g = g.difference(o)
        g = quadros._limpa(g, 2)
        minimo = K.MIN_NOVA_MM["area_edificada" if c == "malha_de_ruas" else comp]
        if g.isEmpty() or g.area() / mm**2 < minimo:
            continue
        if c == "malha_de_ruas":
            ja_malha.append(g)
            if dens is None:
                avisos.append("há ruas novas, mas a carta não tem malha em área edificada para estimar o "
                              "comprimento delas; ficaram fora da nota")
                saida.append((g, dict(info, medida=0.0, conta=0)))
            else:
                saida.append((g, dict(info, medida=g.area() * dens)))
            continue
        ja[comp].append(g)
        if c == "vegetacao":
            info["tipo"] = v["tipo_vegetacao"]
            if v["tipo_vegetacao"] not in tipos_veg:
                info["conta"] = 0  # a carta não mapeia esse tipo em lugar nenhum: não é falta dela
        saida.append((g, dict(info, medida=g.area())))
    return saida, sorted(set(avisos))


def _ret(v):
    return QgsRectangle(*v)


def calcula(pasta, limites=(K.LIMITE_NAO_ATUALIZAR, K.LIMITE_ATUALIZAR)):
    """Lê as respostas gravadas, monta marcas.gpkg e devolve o resultado da carta."""
    t = _le(os.path.join(pasta, "tarefa.json"))
    avisos, respostas, marcas, desloc = list(t["avisos"]), [], [], []
    uso = {"input_tokens": 0, "output_tokens": 0}
    for q in t["quadros"]:
        arq = os.path.join(pasta, "respostas", q["nome"] + ".json")
        r = None
        if os.path.exists(arq):
            try:
                bruto = _le(arq)
                r = ia.valida(q, bruto)
            except (ValueError, ia.RespostaInvalida) as e:
                avisos.append(f"resposta do quadro {q['nome']} descartada: {e}")
            else:
                avisos += r["avisos"]
                for k in uso:
                    uso[k] += (bruto.get("uso") or {}).get(k) or 0
        if r:
            respostas.append((q, r))
            if q["tipo"] == "quadro" and (r["dx"] or r["dy"]):
                desloc.append((r["dx"] * q["res"], -r["dy"] * q["res"], q["nome"]))
        for p in q["pedacos"]:
            if p.get("sem_imagem"):
                m = {"marca": "nao_da_para_ver", "parte": 0, "observacao": "sem imagem"}
            elif r and p["etiqueta"] in r["feicoes"]:
                m = r["feicoes"][p["etiqueta"]]
            else:
                continue
            marcas.append((QgsGeometry.fromWkt(p["wkt"]), {
                "quadro": q["nome"], "etiqueta": p["etiqueta"], "conjunto": K.COMPONENTES[p["comp"]][0],
                "componente": p["comp"], "tipo": p["tipo"], "medida": p["medida"], "marca": m["marca"],
                "parte": m["parte"], "observacao": m["observacao"]}))
    novas, av = _novas(t, respostas, pasta)
    avisos += av
    src = QgsCoordinateReferenceSystem(t["src"])
    arq = os.path.join(pasta, "marcas.gpkg")
    if os.path.exists(arq):
        os.remove(arq)
    for s in "lap":
        _grava_camada(arq, "conferidas_" + s, CAMPOS_MARCA, WKB[s], src, [x for x in marcas if x[0].type() == GEOM[s]])
        _grava_camada(arq, "novas_" + s, CAMPOS_NOVA, WKB[s], src, [x for x in novas if x[0].type() == GEOM[s]])
    faltam = [q["nome"] for q in pendentes(pasta, t)]
    return _fecha(pasta, t, [m for _, m in marcas], [n for _, n in novas], avisos, faltam, desloc, uso, limites)


def recalcula(pasta, limites=(K.LIMITE_NAO_ATUALIZAR, K.LIMITE_ATUALIZAR)):
    """Refaz a nota a partir de marcas.gpkg, depois que o operador corrigiu marcas ou apagou novas."""
    t = _le(os.path.join(pasta, "tarefa.json"))
    antes = _le(os.path.join(pasta, "resultado.json"))
    marcas, novas = [], []
    for s in "lap":
        for pre, desc, lista in (("conferidas_", CAMPOS_MARCA, marcas), ("novas_", CAMPOS_NOVA, novas)):
            c = QgsVectorLayer(f"{os.path.join(pasta, 'marcas.gpkg')}|layername={pre}{s}", "x", "ogr")
            for f in c.getFeatures():
                d = {n: (None if leitura._nulo(f[n]) else f[n]) for n, _ in desc}
                if pre == "conferidas_":
                    if d["marca"] not in nota.MARCAS:
                        raise leitura.ErroCarta(f"marca desconhecida em {d['quadro']} {d['etiqueta']}: {d['marca']}")
                    d["parte"] = d["parte"] or 0
                lista.append(d)
    return _fecha(pasta, t, marcas, novas, antes["avisos"], antes["faltam"], antes["deslocamentos"], antes["uso"],
                  limites, revisado=True)


def _fecha(pasta, t, marcas, novas, avisos, faltam, desloc, uso, limites, revisado=False):
    comps = {}
    for c in K.COMPONENTES:
        comps[c] = nota.nota_componente(
            t["totais"][c], [(m["medida"], m["marca"], m["parte"]) for m in marcas if m["componente"] == c],
            sum(n["medida"] for n in novas if n["componente"] == c and n["conta"]))
    r = nota.resume_carta(comps, {c: v[0] for c, v in K.COMPONENTES.items()}, *limites)
    n_quadros = sum(precisa_de_ia(q) and q["tipo"] == "quadro" for q in t["quadros"])
    if len(desloc) >= max(3, n_quadros / 2):
        mx, my = sorted(d[0] for d in desloc)[len(desloc) // 2], sorted(d[1] for d in desloc)[len(desloc) // 2]
        if (mx * mx + my * my) ** 0.5 > t["escala"] / 1000.0 / 2:
            avisos = avisos + [f"os vetores parecem deslocados cerca de {(mx * mx + my * my) ** 0.5:.0f} m em relação "
                               "à imagem; confira o sistema de coordenadas antes de usar a nota"]
    r.update({k: t[k] for k in ("nome", "escala", "modelagem", "data_vetores", "data_imagem", "imagem", "moldura")})
    r.update(componentes=comps, avisos=list(dict.fromkeys(avisos)), faltam=faltam, deslocamentos=desloc, uso=uso,
             limites=list(limites), revisado=revisado, versao=VERSAO, pasta=pasta,
             observacoes=_principais_observacoes(marcas, novas))
    _grava(os.path.join(pasta, "resultado.json"), r)
    return r


def _principais_observacoes(marcas, novas, maximo=6):
    """As maiores diferenças de cada componente, para o relatório."""
    d = {}
    for m in marcas:
        f = nota.fracao(m["marca"], m["parte"])
        if f is not None and f < 1:
            d.setdefault(m["componente"], []).append(
                (m["medida"] * (1 - f), m["quadro"], m["etiqueta"], m["marca"], m["tipo"], m["observacao"] or ""))
    for n in novas:
        if n["conta"]:
            d.setdefault(n["componente"], []).append(
                (n["medida"], n["quadro"], "", "novo na imagem", n["tipo"], n["observacao"] or ""))
    return {c: [list(x) for x in sorted(v, key=lambda x: -x[0])[:maximo]] for c, v in d.items()}
