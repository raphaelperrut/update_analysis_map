"""Gera aderencia_cartas/dados/grade_brasil.json. Só é preciso rodar de novo se a articulação mudar.

Uso: python3 gera_grade_brasil.py <GEOFT_ARTICULACAO100MI.shp> <mapa_indice_digital_v2021.gpkg> <malha_pais.json>
     <malha_uf.json> <saida.json>

Fontes, todas públicas:
- ANA, Articulação Sistemática 1:100.000 (MI de cada folha):
  https://metadados.snirh.gov.br/geonetwork/srv/api/records/95b03879-6120-48a9-98b4-db13989751a2
- IBGE, Mapa Índice Digital, 5ª edição, 2021 (folhas publicadas, para conferir e completar):
  https://geoftp.ibge.gov.br/cartas_e_mapas/mapa_indice_digital/mapa_indice_digital_5ed_2021/
- IBGE, malha do país (qualidade maxima) e das UFs (qualidade intermediaria), API de malhas v3:
  https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR

Entram as folhas 1:100.000 da articulação da ANA e, nas escalas maiores, as partes delas que tocam o território.
"""
import collections
import json
import os
import re
import sqlite3
import sys

from osgeo import ogr

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "aderencia_cartas"))
import folhas  # noqa: E402

ogr.UseExceptions()
FOLGA = 0.01  # graus; a malha do IBGE é simplificada


def limpa_mi(t):
    m = re.match(r"(?:mir)?0*(\d+)-?([A-Z]?)(?=-|$)", (t or "").strip())
    return m[1] + m[2] if m else None


def le_ana(shp):
    ds, mis, rejeitadas = ogr.Open(shp), {}, 0
    for f in ds[0]:
        g, mi = f.GetGeometryRef(), limpa_mi(f["ATD_NC_IND"])
        if g is None or mi is None:
            rejeitadas += 1
            continue
        x0, x1, y0, y1 = g.GetEnvelope()
        cel = folhas.celula(100000, (x0 + x1) / 2, (y0 + y1) / 2)
        inom = (f["ATD_DS_M_1"] or "").replace(" ", "")
        assert not inom or inom == folhas.inom(100000, *cel), (inom, cel)
        mis[cel] = mi
    print("ANA:", len(mis), "folhas; registros sem geometria ou MI:", rejeitadas)
    return mis


def le_ibge(gpkg):
    c = sqlite3.connect(f"file:{gpkg}?mode=ro", uri=True)
    for t, g in c.execute("select table_name, column_name from gpkg_geometry_columns").fetchall():
        m = re.search(r"_(25|50|100|250)k$", t)
        if not m:
            continue
        for b, mi, inom in c.execute(f'select "{g}", "MI", "Indice de Nomenclatura" from "{t}"').fetchall():
            pula = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(b[3] >> 1) & 7]
            x0, x1, y0, y1 = ogr.CreateGeometryFromWkb(b[pula:]).GetEnvelope()
            e = int(m[1]) * 1000
            yield e, folhas.celula(e, (x0 + x1) / 2, (y0 + y1) / 2), str(mi).strip(), str(inom).replace(" ", "")


def toca(pais, escala):
    """Células que tocam o território, faixa por faixa."""
    lx, ly = folhas.LADO[escala]
    x0, x1, y0, y1 = pais.GetEnvelope()
    saida = set()
    for lin in range(folhas.celula(escala, x0, y1)[1], folhas.celula(escala, x0, y0)[1] + 1):
        topo = 90 - lin * ly
        faixa = pais.Intersection(ret(x0 - 1, topo - ly, x1 + 1, topo))
        if faixa.IsEmpty():
            continue
        fx0, fx1, _, _ = faixa.GetEnvelope()
        for col in range(folhas.celula(escala, fx0, topo - ly / 2)[0], folhas.celula(escala, fx1, topo - ly / 2)[0] + 1):
            x = -180 + col * lx
            if faixa.Intersects(ret(x, topo - ly, x + lx, topo)):
                saida.add((col, lin))
    return saida


def ret(x0, y0, x1, y1):
    return ogr.CreateGeometryFromWkt(f"POLYGON(({x0} {y0},{x1} {y0},{x1} {y1},{x0} {y1},{x0} {y0}))")


def faixas(celulas):
    """[[linha, col_inicial, col_final], ...]"""
    s = []
    for lin, col in sorted((b, a) for a, b in celulas):
        if s and s[-1][0] == lin and s[-1][2] == col - 1:
            s[-1][2] = col
        else:
            s.append([lin, col, col])
    return s


def contorno(arq, tolerancia):
    aneis = []
    for f in json.load(open(arq))["features"]:
        g = ogr.CreateGeometryFromJson(json.dumps(f["geometry"])).SimplifyPreserveTopology(tolerancia)
        for i in range(g.GetGeometryCount()):
            p = g.GetGeometryRef(i)
            for a in ([p] if p.GetGeometryName() == "LINEARRING" else [p.GetGeometryRef(j) for j in range(p.GetGeometryCount())]):
                if a.GetPointCount() >= 4:
                    aneis.append([[round(v, 3) for v in q[:2]] for q in a.GetPoints()])
    return aneis


def main(shp, gpkg, malha_pais, malha_uf, saida):
    mi100 = le_ana(shp)
    ibge = list(le_ibge(gpkg))
    difere, extras, votos250 = collections.Counter(), collections.defaultdict(set), collections.defaultdict(collections.Counter)
    outro = []
    for e, cel, mi, inom in ibge:
        if inom != folhas.inom(e, *cel):
            outro.append((e, mi, inom, folhas.inom(e, *cel)))
            if "/" in mi:  # duas folhas publicadas juntas
                continue
        extras[e].add(cel)
        if e == 250000:
            votos250[cel][int(mi)] += 1
            continue
        if limpa_mi(mi) is None:
            continue
        c100 = folhas.celula(100000, *folhas.centro(e, *cel))
        if mi100.get(c100) != limpa_mi(mi):
            difere[(c100, mi100.get(c100), limpa_mi(mi))] += 1
    print("IBGE:", len(ibge), "folhas; MI diferente da ANA:", dict(difere))
    print("IBGE: INOM diferente do calculado:", len(outro), *outro[:40], sep="\n  ")
    for (cel, _, mi) in difere:  # vale o IBGE, que publicou a folha
        mi100[cel] = mi
    repetidos = {m for m, n in collections.Counter(mi100.values()).items() if n > 1}
    print("MI repetido na ANA, folha fica só com INOM:", [(m, folhas.inom(100000, *c)) for c, m in mi100.items() if m in repetidos])
    grade = {100000: set(mi100)}
    grade[250000] = {folhas.celula(250000, *folhas.centro(100000, *c)) for c in mi100}
    pais = ogr.CreateGeometryFromJson(json.dumps(json.load(open(malha_pais))["features"][0]["geometry"])).Buffer(FOLGA)
    for e in (50000, 25000):
        grade[e] = {c for c in toca(pais, e) if folhas.celula(100000, *folhas.centro(e, *c)) in mi100} | extras[e]
    # número da folha 1:250.000: contagem em ordem, só onde duas folhas publicadas em volta concordam no desconto
    ordem = sorted(grade[250000], key=lambda c: (c[1], c[0]))
    desconto = {i: i + 1 - votos250[c].most_common(1)[0][0] for i, c in enumerate(ordem) if c in votos250}
    assert all(len(v) == 1 for v in votos250.values())
    mi250, conhecidos = {}, sorted(desconto)
    for i, c in enumerate(ordem):
        a = [k for k in conhecidos if k <= i][-1:]
        b = [k for k in conhecidos if k >= i][:1]
        if a and b and desconto[a[0]] == desconto[b[0]]:
            mi250[c] = i + 1 - desconto[a[0]]
    print("1:250.000:", len(ordem), "folhas,", len(mi250), "com MI")
    for e in sorted(grade):
        print(e, len(grade[e]), "folhas,", len(faixas(grade[e])), "faixas")
    r = {"fontes": "Articulação 1:100.000: ANA. Mapa Índice Digital 2021 e malhas territoriais: IBGE.",
         "grade": {str(e): faixas(grade[e]) for e in sorted(grade)},
         "mi100": {f"{c}_{li}": m for (c, li), m in sorted(mi100.items()) if m not in repetidos},
         "mi250": {f"{c}_{li}": str(m) for (c, li), m in sorted(mi250.items())},
         "ufs": contorno(malha_uf, 0.01)}
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, separators=(",", ":"))
    print(os.path.getsize(saida) // 1024, "KB;", sum(len(a) for a in r["ufs"]), "vértices")


if __name__ == "__main__":
    main(*sys.argv[1:])
