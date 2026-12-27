"""python3 -m unittest, na pasta testes. Não precisa do QGIS."""
import importlib.util
import os
import unittest

_s = importlib.util.spec_from_file_location("nota", os.path.join(os.path.dirname(__file__), "..", "nota.py"))
nota = importlib.util.module_from_spec(_s)
_s.loader.exec_module(nota)


class Nota(unittest.TestCase):
    def test_exemplo_do_leia_me(self):
        r = nota.nota_componente(100, [(60, "confere", 100), (20, "mudou_em_parte", 50), (20, "nao_existe", 0)], 40)
        self.assertAlmostEqual(r["nota"], 70 / 140)

    def test_tudo_confere(self):
        self.assertEqual(nota.nota_componente(10, [(10, "confere", 100)], 0)["nota"], 1.0)

    def test_nao_visto_fica_fora(self):
        r = nota.nota_componente(100, [(50, "confere", 100), (50, "nao_da_para_ver", 0)], 50)
        self.assertAlmostEqual(r["nota"], 0.5)

    def test_parcial_estende_a_proporcao(self):
        r = nota.nota_componente(100, [(40, "confere", 100), (10, "nao_existe", 0)], 0)
        self.assertAlmostEqual(r["nota"], 0.8)

    def test_vazio_so_novo_e_nao_avaliavel(self):
        self.assertIsNone(nota.nota_componente(0, [], 0)["nota"])
        r = nota.nota_componente(0, [], 5)
        self.assertIsNone(r["nota"])
        self.assertEqual(r["situacao"], "só na imagem")
        self.assertEqual(nota.nota_componente(9, [(9, "nao_da_para_ver", 0)], 0)["situacao"], "não avaliável")

    def test_represa_nova_nao_zera_a_hidrografia(self):
        """300 km de drenagem conferindo e uma represa de 1 ha em carta sem massa d'água."""
        c = {"drenagem": nota.nota_componente(300000, [(300000, "confere", 100)], 0),
             "massa_dagua": nota.nota_componente(0, [], 10000), "vegetacao": nota.nota_componente(0, [], 7)}
        r = nota.resume_carta(c, {"drenagem": "H", "massa_dagua": "H", "vegetacao": "V"}, 0.9, 0.75)
        self.assertEqual(r["conjuntos"]["H"]["nota"], 1.0)
        self.assertEqual(r["conjuntos"]["H"]["so_na_imagem"], ["massa_dagua"])
        self.assertEqual(r["conjuntos"]["V"]["parecer"], "só na imagem")
        self.assertEqual(r["nota"], 1.0)

    def test_conjunto_e_a_menor_e_carta_e_a_media(self):
        c = {"a": nota.nota_componente(1, [(1, "confere", 100)], 0), "b": nota.nota_componente(1, [(1, "confere", 100)], 1),
             "c": nota.nota_componente(1, [(1, "confere", 100)], 0), "d": nota.nota_componente(0, [], 0)}
        r = nota.resume_carta(c, {"a": "H", "b": "H", "c": "V", "d": "F"}, 0.9, 0.75)
        self.assertEqual(r["conjuntos"]["H"]["nota"], 0.5)
        self.assertEqual(r["conjuntos"]["H"]["parecer"], "atualizar")
        self.assertEqual(r["conjuntos"]["V"]["parecer"], "em dia")
        self.assertAlmostEqual(r["nota"], 0.75)

    def test_cidade_nova_e_apontada_pelo_tamanho(self):
        """Tudo confere, mas a carta 1:100.000 não tem área edificada e a imagem mostra 1.944 ha."""
        formas, grande = {"drenagem": "linha", "area_edificada": "area"}, {"drenagem": 100.0, "area_edificada": 250.0}
        rio = nota.nota_componente(300000, [(300000, "confere", 100)], 0)
        for ha, esperado in ((1944, True), (30, False)):
            c = {"drenagem": rio, "area_edificada": nota.nota_componente(0, [], ha * 1e4)}
            self.assertEqual([(x["componente"], x["grande"]) for x in nota.surgiu(c, 100000, formas, grande)],
                             [("area_edificada", esperado)])


if __name__ == "__main__":
    unittest.main()
