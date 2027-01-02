"""Sequência de trabalho: preparar a carta, guardar respostas e calcular a nota.

Tudo fica em uma pasta por carta, então dá para interromper e continuar de onde parou.
    <saída>/<carta>/tarefa.json, quadros/, respostas/, INSTRUCOES.md, resultado.json, marcas.gpkg
Pode ser usado pela janela do plugin ou por um agente, no console do QGIS:
    from aderencia_cartas import motor
"""
import hashlib
import json
import os
import re
import shutil

from qgis.core import (QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry,
                       QgsProject, QgsRectangle, QgsSpatialIndex, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes)
from qgis.PyQt.QtCore import QVariant

from . import classes as K
from . import ia, leitura, limite, nota, quadros

VERSAO = "0.2.0"


MARCADOR = "criada_pelo_plugin.txt"  # sem ele nem tarefa.json, o plugin não apaga nada na pasta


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
    # o endereço da imagem pode trazer senha ou chave: só a impressão digital dele vai para o disco
    fonte = hashlib.sha256(imagem.source().encode("utf-8")).hexdigest()
    assinatura = [os.path.abspath(caminho), _marca_de_tempo(caminho), escala, fonte, VERSAO]
    antiga = [*assinatura[:3], imagem.source(), VERSAO]
    if os.path.exists(arq):
        t = _le(arq)
        if t.get("assinatura") in (assinatura, antiga) and ("brasil" in t or not _e_de_fronteira(t)):
            t.update(assinatura=assinatura, data_vetores=data_vetores, data_imagem=data_imagem)
            _grava(arq, t)
            _escreve_instrucoes(pasta, t)  # só com os quadros que ainda faltam
            return t
    elif os.path.isdir(pasta) and os.listdir(pasta) and not os.path.exists(os.path.join(pasta, MARCADOR)):
        raise leitura.ErroCarta(f"a pasta {pasta} já existe e não foi criada pelo plugin; escolha outra pasta de saída")
    # o resultado antigo é de outra carta ou de outra imagem
    if os.path.exists(os.path.join(pasta, "resultado.json")):
        os.remove(os.path.join(pasta, "resultado.json"))
    for sub in ("quadros", "respostas"):
        shutil.rmtree(os.path.join(pasta, sub), ignore_errors=True)
        os.makedirs(os.path.join(pasta, sub))
    with open(os.path.join(pasta, MARCADOR), "w", encoding="utf-8") as f:
        f.write("Pasta criada pelo plugin Aderência de Cartas. O plugin pode apagar e refazer o que há nela.\n")
    lista, moldura, avisos, modelo = leitura.camadas(caminho, os.path.join(pasta, "vetores"))
    folha_geo, src, origem, lida = leitura.le_moldura(moldura, lista, escala)
    if lida and lida != escala:
        avisos.append(f"a moldura indica 1:{lida}, mas a escala escolhida foi 1:{escala}")
    fs, folha = leitura.feicoes(lista, folha_geo, src)
    if not fs:
        raise leitura.ErroCarta("nenhuma feição conferível dentro da moldura")
    brasil, visivel = limite.no_brasil(folha, src), None
    if brasil is not None:
        dentro = brasil.intersection(folha)
        if dentro.isEmpty():
            raise leitura.ErroCarta("a folha fica toda fora do Brasil")
        fs, visivel = limite.recorta(fs, brasil, escala)
        if not fs:
            raise leitura.ErroCarta("nenhuma feição conferível dentro do Brasil")
        avisos.append(f"folha de fronteira: só a parte dentro do Brasil ({100 * dentro.area() / folha.area():.0f}% da "
                      "folha) entra na conferência e na nota")
    totais, qs = quadros.monta(fs, folha, escala, brasil, visivel)
    if totais["vegetacao"] and not any(q.get("cobertura_fecha") for q in qs):
        avisos.append("mais da metade da folha não tem cobertura do solo na carta: vegetação que falta não foi avaliada")
    ctx = QgsProject.instance().transformContext()
    pq = os.path.join(pasta, "quadros")
    for i, q in enumerate(qs):
        if not avanco(i, len(qs)):
            return None
        if q["tipo"] == "quadro":
            q["sem_imagem"] = round(quadros.desenha_quadro(q, imagem, src, ctx, pq, visivel), 3)
            del q["fundo"]
            if q["sem_imagem"] > 0.6:
                for p in q["pedacos"]:
                    p["sem_imagem"] = True
        else:
            quadros.desenha_recortes(q, imagem, src, ctx, pq, escala, visivel)
    if all(q.get("sem_imagem", 0) > 0.6 for q in qs if q["tipo"] == "quadro"):
        raise leitura.ErroCarta("a imagem escolhida não cobre esta carta")
    _grava_lidas(os.path.join(pasta, "carta_lida.gpkg"), fs, src)
    t = {"assinatura": assinatura, "versao": VERSAO, "nome": nome, "caminho": caminho, "escala": escala,
         "modelagem": modelo, "data_vetores": data_vetores, "data_imagem": data_imagem,
         "imagem": imagem.name(), "src": src.authid(), "moldura": origem, "folha": folha.asWkt(1),
         "totais": totais, "avisos": avisos, "quadros": qs}
    if brasil is not None:
        t.update(brasil=dentro.asWkt(1), visivel=visivel.intersection(folha).asWkt(1))
    _grava(arq, t)
    _escreve_instrucoes(pasta, t)
    return t


def _e_de_fronteira(t):
    """Tarefa de versão antiga, sem o recorte do Brasil, em folha que precisa dele: tem de ser refeita."""
    return limite.no_brasil(QgsGeometry.fromWkt(t["folha"]), QgsCoordinateReferenceSystem(t["src"])) is not None


def _marca_de_tempo(caminho):
    if os.path.isdir(caminho):
        return max((os.path.getmtime(a) for a in leitura._arquivos(caminho)), default=0)
    return os.path.getmtime(caminho)


def escreve_roteiro(saida, instrucoes):
    """Um arquivo só, na pasta de saída, que aponta para as instruções de cada carta."""
    arq = os.path.join(saida, "INSTRUCOES.md")
    with open(arq, "w", encoding="utf-8") as f:
        f.write("# Cartas a conferir\n\nSiga as instruções de cada carta, uma por vez:\n\n"
                + "".join(f"- `{x}`\n" for x in instrucoes))
    return arq


def pedido(roteiro):
    """O que o operador cola no Claude Code ou no Codex."""
    return (f'Leia o arquivo "{os.path.normpath(roteiro)}" e siga as instruções de cada carta, uma por vez, até responder '
            "todos os quadros. Abra todas as imagens de cada quadro antes de responder. Grave só os arquivos da pasta "
            "respostas de cada carta e não altere mais nada. No fim, diga quantos quadros ficaram sem resposta.")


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
CAMPOS_NOVA = [("quadro", "s"), ("etiqueta", "s"), ("conjunto", "s"), ("componente", "s"), ("tipo", "s"), ("medida", "d"),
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
    malha = []
    for s in "lap":
        c = QgsVectorLayer(f"{os.path.join(pasta, 'carta_lida.gpkg')}|layername=lida_{s}", "x", "ogr")
        for f in c.getFeatures():
            por[f["componente"]].append(QgsGeometry(f.geometry()))
            if f["malha"]:
                malha.append(QgsGeometry(f.geometry()))
    return por, malha


def _novas(t, respostas, pasta):
    """Transforma em medida o que a IA disse que falta em cada célula.

    Linha: uma travessia, igual ao lado da célula. Área: a parte da célula informada, até o que nela está livre na
    carta. Ruas: a área vezes os km de rua por km² de área edificada, medidos na própria carta. Edificação: a contagem.
    Em célula partida pela divisa, só conta a proporção que fica dentro do Brasil.
    """
    por, malha = _lidas(pasta)
    folha = QgsGeometry.fromWkt(t["folha"])
    brasil = QgsGeometry.fromWkt(t["brasil"]) if "brasil" in t else None
    visivel = QgsGeometry.fromWkt(t["visivel"]) if "brasil" in t else None
    cheio = {c: quadros.une(por[c]) for c in ("massa_dagua", "area_edificada")}
    casas = [g.centroid() for g in por["edificacao"]]
    raio = K.RAIO_CASA_MM * t["escala"] / 1000.0
    idx = QgsSpatialIndex()
    for i, g in enumerate(casas):
        f = QgsFeature(i)
        f.setGeometry(g.buffer(raio, 2))
        idx.addFeature(f)
    dens = None
    if not cheio["area_edificada"].isEmpty() and malha:
        dens = quadros.une(malha).intersection(cheio["area_edificada"]).length() / cheio["area_edificada"].area()
    # vão em que a IA viu água: a falta é de massa d'água, não de vegetação
    agua = [QgsGeometry.fromWkt(p["wkt"]) for q, r in respostas for p in q["pedacos"]
            if p.get("vao") and r["feicoes"].get(p["etiqueta"], {}).get("marca") == "mudou_de_tipo"]
    if agua:
        cheio["massa_dagua"] = quadros.une([cheio["massa_dagua"]] * (not cheio["massa_dagua"].isEmpty()) + agua)
    saida, avisos = [], []
    for q, r in respostas:
        for v in r["faltas"]:
            c = v["conjunto"]
            comp = "arruamento" if c == "malha_de_ruas" else c
            ret = quadros.celula(q, v["celula"])
            g = QgsGeometry.fromRect(ret).intersection(folha)
            if g.isEmpty():
                continue
            inteira, parte, vista = g.area(), 1.0, 1.0
            if brasil is not None:
                ver, g = g.intersection(visivel).area(), g.intersection(brasil)
                if g.isEmpty() or not ver:
                    continue
                parte, vista = g.area() / inteira, min(1.0, g.area() / ver)
            info = {"quadro": q["nome"], "etiqueta": v["celula"], "conjunto": K.COMPONENTES[comp][0], "componente": comp,
                    "tipo": c, "observacao": v["observacao"], "conta": 1}
            if c in ia.POR_FRACAO:
                area = inteira * v["quanto"] / 100.0
                if brasil is not None:
                    area = min(area * vista, g.area())
                if c in cheio and not cheio[c].isEmpty():
                    area = min(area, g.difference(cheio[c]).area())
                if c == "area_edificada" and casas:
                    # loteamento ralo que a carta já mostra casa a casa não é falta
                    perto = [casas[k].buffer(raio, 6) for k in idx.intersects(ret)]
                    ja = quadros.une(perto).intersection(g) if perto else QgsGeometry()
                    if not ja.isEmpty():
                        ja = ja.difference(cheio[c]) if not cheio[c].isEmpty() else ja
                        area = max(0.0, area - ja.area())
                if c == "malha_de_ruas":
                    if dens is None:
                        avisos.append("há ruas novas, mas a carta não tem malha em área edificada para estimar o "
                                      "comprimento delas; ficaram fora da nota")
                        info["conta"], area = 0, 0.0
                    else:
                        area *= dens
                info["medida"] = area
            elif c == "edificacao":
                info["medida"] = float(v["quanto"]) * vista
            else:
                info["medida"] = (ret.width() + ret.height()) / 2 * parte
            if info["medida"] > 0 or not info["conta"]:
                saida.append((g, info))
        for p in q["pedacos"]:
            m = r["feicoes"].get(p["etiqueta"]) if p.get("vao") else None
            f = nota.fracao(m["marca"], m["parte"]) if m else None
            if f is not None and f < 1:
                comp = "massa_dagua" if m["marca"] == "mudou_de_tipo" else "vegetacao"
                saida.append((QgsGeometry.fromWkt(p["wkt"]), {
                    "quadro": q["nome"], "etiqueta": p["etiqueta"], "conjunto": K.COMPONENTES[comp][0],
                    "componente": comp, "tipo": "vão sem cobertura", "medida": p["medida"] * (1 - f), "conta": 1,
                    "observacao": m["observacao"]}))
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
            if p.get("vao"):
                continue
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


def tem_revisao(pasta, qualquer=False):
    """Se a nota deve sair de marcas.gpkg: o operador já recalculou a carta ou, com qualquer, basta haver marcas."""
    arq = os.path.join(pasta, "resultado.json")
    return (os.path.exists(arq) and os.path.exists(os.path.join(pasta, "marcas.gpkg"))
            and (qualquer or bool(_le(arq).get("revisado"))))


def _fecha(pasta, t, marcas, novas, avisos, faltam, desloc, uso, limites, revisado=False):
    comps = {}
    for c in K.COMPONENTES:
        comps[c] = nota.nota_componente(
            t["totais"][c], [(m["medida"], m["marca"], m["parte"]) for m in marcas if m["componente"] == c],
            sum(n["medida"] for n in novas if n["componente"] == c and n["conta"]))
    r = nota.resume_carta(comps, {c: v[0] for c, v in K.COMPONENTES.items()}, *limites)
    r["surgiu"] = nota.surgiu(comps, t["escala"], {c: v[1] for c, v in K.COMPONENTES.items()}, K.SURGIU_GRANDE)
    r["falta_conjunto"] = any(x["grande"] for x in r["surgiu"])
    res = max((q["res"] for q in t["quadros"] if q["tipo"] == "quadro"), default=0.0)
    if res > K.RESOLUCAO_BOA:
        avisos = avisos + [f"cada pixel enviado à IA vale {res:.0f} m: estradas estreitas podem não aparecer e baixar a "
                           "nota de vias"]
    n_quadros = sum(precisa_de_ia(q) and q["tipo"] == "quadro" for q in t["quadros"])
    if len(desloc) >= max(3, n_quadros / 2):
        mx, my = sorted(d[0] for d in desloc)[len(desloc) // 2], sorted(d[1] for d in desloc)[len(desloc) // 2]
        if (mx * mx + my * my) ** 0.5 > t["escala"] / 1000.0 / 2:
            avisos = avisos + [f"os vetores parecem deslocados cerca de {(mx * mx + my * my) ** 0.5:.0f} m em relação "
                               "à imagem; confira o sistema de coordenadas antes de usar a nota"]
    r.update({k: t[k] for k in ("nome", "escala", "modelagem", "data_vetores", "data_imagem", "imagem", "moldura")})
    r.update(componentes=comps, avisos=list(dict.fromkeys(avisos)), faltam=faltam, deslocamentos=desloc, uso=uso,
             limites=list(limites), revisado=revisado, versao=VERSAO, pasta=pasta, res=res,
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
                (n["medida"], n["quadro"], n["etiqueta"] or "", "novo na imagem", n["tipo"], n["observacao"] or ""))
    return {c: [list(x) for x in sorted(v, key=lambda x: -x[0])[:maximo]] for c, v in d.items()}
