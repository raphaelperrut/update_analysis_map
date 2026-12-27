"""Folhas, GeoJSON e mapa acumulado. Não precisa do QGIS: python3 -m unittest -v"""
import importlib
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
folhas = importlib.import_module(os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + ".folhas")
panorama = importlib.import_module(folhas.__package__ + ".panorama")

CONJ = ["Vegetação", "Área edificada"]
LIM = (0.90, 0.75)
# folhas publicadas no Mapa Índice Digital do IBGE (5ª ed., 2021): escala, oeste, norte, MI, INOM
IBGE = [(250000, -61.5, 4, "10", "NA-20-X-B"), (250000, -46.5, -4, "149", "SB-23-V-B"),
        (100000, -55, -1.5, "422", "SA-21-X-D-V"), (100000, -46, -3, "607", "SA-23-Y-D-II"),
        (50000, -51.75, -23.75, "2783-4", "SF-22-Y-D-V-4"), (50000, -48.25, -20, "2564-2", "SF-22-X-B-III-2"),
        (25000, -48.625, -25.625, "2858-2-SE", "SG-22-X-D-V-2-SE"), (25000, -38, -12.5, "1960-1-NO", "SD-24-X-A-VI-1-NO")]


def reg(escala=50000, lon=-48.4, lat=-10.1, nota=0.5, data="03/1978", carta="A"):
    c = folhas.celula(escala, lon, lat)
    return {"escala": escala, "col": c[0], "lin": c[1], "carta": carta, "data_vetores": data, "data_imagem": "09/2025",
            "imagem": "CBERS", "avaliada_em": "2026-12-27", "quadros_sem_resposta": 0, "revisada": False,
            "versao_calculo": "0.2.0", "surgiu": "", "falta_conjunto": False, "nota": nota,
            "conjuntos": {"Vegetação": {"nota": nota, "situacao": "avaliado"},
                          "Área edificada": {"nota": None, "situacao": "não há"}}}


class Folhas(unittest.TestCase):
    def test_nomes_iguais_aos_do_ibge(self):
        for e, oeste, norte, mi, inom in IBGE:
            lx, ly = folhas.LADO[e]
            c = folhas.celula(e, oeste + lx / 2, norte - ly / 2)
            self.assertEqual((folhas.mi(e, *c), folhas.inom(e, *c)), (mi, inom))
            self.assertEqual(folhas.limites(e, *c), (oeste, norte - ly, oeste + lx, norte))
            self.assertTrue(folhas.na_grade(e, *c))

    def test_moldura(self):
        c = folhas.folha_da_moldura(50000, -48.4995, -10.2495, -48.2505, -10.0005)
        self.assertEqual(folhas.nome(50000, *c), "MI 1644-1 · SC-22-Z-B-III-1")
        with self.assertRaisesRegex(folhas.ErroFolha, "moldura é de 1:50.000"):
            folhas.folha_da_moldura(100000, -48.5, -10.25, -48.25, -10)
        with self.assertRaisesRegex(folhas.ErroFolha, "não é o de uma folha padrão"):
            folhas.folha_da_moldura(50000, -48.45, -10.2, -48.3, -10.05)


class Parecer(unittest.TestCase):
    def test_falta_de_conjunto_inteiro_aparece_no_geral(self):
        r = dict(reg(nota=1.0), falta_conjunto=True)
        self.assertEqual(folhas.feicao(r, LIM)["properties"]["parecer_geral"], "falta conjunto inteiro")
        self.assertEqual(folhas.feicao(dict(r, nota=0.4), LIM)["properties"]["parecer_geral"], "atualizar")


class Mapa(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.arq = os.path.join(self.d.name, "sub", "mapa.geojson")

    def tearDown(self):
        self.d.cleanup()

    def grava(self, obj):
        a = os.path.join(self.d.name, "x.geojson")
        with open(a, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        return a

    def test_ida_e_volta(self):
        r = [reg(), reg(25000, nota=0.8)]
        self.assertEqual(sorted(folhas.le(self.grava(folhas.geojson(r, LIM, CONJ)), CONJ), key=str), sorted(r, key=str))

    def test_pergunta_so_quando_ja_ha_dado_diferente(self):
        a, vezes = folhas.Acervo(self.arq, CONJ), []

        def nao(atual, nova):
            vezes.append((atual["carta"], nova["carta"]))
            return False
        self.assertEqual(a.importa([reg()], nao)["novas"], 1)
        self.assertEqual(a.importa([reg()], nao)["iguais"], 1)
        self.assertEqual(a.importa([reg(25000)], nao)["novas"], 1)  # mesma posição, outra escala
        self.assertEqual(vezes, [])
        nova = reg(nota=0.95, data="10/2025", carta="B")
        self.assertEqual(a.importa([nova], nao)["mantidas"], 1)
        self.assertEqual(a.folhas[a.id(nova)]["carta"], "A")
        self.assertEqual(a.importa([nova], lambda *_: True)["substituidas"], 1)
        self.assertEqual(vezes, [("A", "B")])
        b = folhas.Acervo(self.arq, CONJ)  # reaberto do disco
        self.assertEqual((len(b.folhas), b.folhas[b.id(nova)]["carta"]), (2, "B"))

    def test_recusa_arquivo_ruim(self):
        bom = folhas.geojson([reg()], LIM, CONJ)
        for muda, msg in ((lambda d: d.pop("formato"), "não é o GeoJSON"),
                          (lambda d: d.update(versao_formato=99), "outra versão"),
                          (lambda d: d["features"][0]["properties"].update(nota_geral=7), "fora de 0 a 1"),
                          (lambda d: d["features"][0]["properties"].update(folha_inom="SC-22-Z-B-III-2"), "posição")):
            d = json.loads(json.dumps(bom))
            muda(d)
            with self.assertRaisesRegex(folhas.ErroFolha, msg):
                folhas.le(self.grava(d), CONJ)

    def test_campos_para_quem_nao_usa_o_plugin(self):
        d = folhas.geojson([reg()], LIM, CONJ)
        p = d["features"][0]["properties"]
        self.assertEqual((p["folha_mi"], p["conjuntos_a_atualizar"], p["parecer_area_edificada"]),
                         ("1644-1", "Vegetação", "não há na carta"))
        self.assertEqual(d["folhas_avaliadas"], {"1:50.000": 1})

    def test_parecer_segue_o_numero_da_tela(self):
        self.assertEqual(folhas.parecer(0.7486, "avaliado", LIM), "olhar com calma")
        self.assertEqual(panorama._duas(0.7486), 0.75)
        self.assertEqual(folhas.parecer(None, "só na imagem", LIM), "só na imagem")

    def test_html_nao_deixa_nome_de_carta_virar_codigo(self):
        a = os.path.join(self.d.name, "p.html")
        panorama.grava(a, [reg(carta="</script><script>alert(1)</script>")], LIM, CONJ, 50000)
        with open(a, encoding="utf-8") as f:
            t = f.read()
        self.assertNotIn("<script>alert", t)
        self.assertNotIn("/*DADOS*/", t)
        self.assertNotRegex(t, r"(src|href)=|https?://")


if __name__ == "__main__":
    unittest.main()
