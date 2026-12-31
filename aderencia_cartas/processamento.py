"""O plugin na Caixa de Ferramentas de Processamento: avaliar cartas e calcular notas."""
import os

from qgis.core import (QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingOutputFile,
                       QgsProcessingOutputHtml, QgsProcessingOutputNumber, QgsProcessingParameterBoolean, QgsProcessingParameterEnum,
                       QgsProcessingParameterFile, QgsProcessingParameterMultipleLayers, QgsProcessingParameterNumber,
                       QgsProcessingParameterRasterLayer, QgsProcessingParameterString, QgsProcessingProvider)
from qgis.PyQt.QtCore import QCoreApplication, QEventLoop
from qgis.PyQt.QtGui import QIcon

from . import api, envio, folhas, ia, leitura, motor
from . import classes as K

ICONE = os.path.join(os.path.dirname(__file__), "icone.svg")
AGENTE, API = 0, 1
REAL = QgsProcessingParameterNumber.Double
PASTA = QgsProcessingParameterFile.Folder


class Provedor(QgsProcessingProvider):
    def id(self):
        return "aderencia"

    def name(self):
        return "Aderência de Cartas"

    def icon(self):
        return QIcon(ICONE)

    def loadAlgorithms(self):
        for a in (Avaliar, Calcular):
            self.addAlgorithm(a())


class _Base(QgsProcessingAlgorithm):
    def createInstance(self):
        return type(self)()

    def icon(self):
        return QIcon(ICONE)

    def flags(self):
        # desenha camadas do projeto e usa a rede do QGIS, o que só pode ser feito na linha principal
        return super().flags() | QgsProcessingAlgorithm.FlagNoThreading

    def _saida(self):
        self.addParameter(QgsProcessingParameterFile(
            "SAIDA", "Pasta de saída (só para isso)", behavior=PASTA))

    def _limites(self):
        for nome, texto, padrao in (("EM_DIA", "Em dia a partir de", K.LIMITE_NAO_ATUALIZAR),
                                    ("ATUALIZAR", "Atualizar abaixo de", K.LIMITE_ATUALIZAR)):
            self.addParameter(QgsProcessingParameterNumber(nome, texto, REAL, padrao, False, 0, 1))

    def _resultados(self):
        self.addOutput(QgsProcessingOutputHtml("RELATORIO", "Relatório"))
        self.addOutput(QgsProcessingOutputFile("RANKING", "Ranking em planilha (CSV)"))
        self.addOutput(QgsProcessingOutputFile("FOLHAS", "Notas por folha, para a aba do mapa do Brasil (GeoJSON)"))

    def _calcula(self, saida, p, contexto, feedback, corrigidas=False):
        a, b = (self.parameterAsDouble(p, x, contexto) for x in ("EM_DIA", "ATUALIZAR"))
        try:
            ranking = api.calcular(saida, max(a, b), min(a, b), corrigidas)
        except (leitura.ErroCarta, OSError) as e:
            raise QgsProcessingException(str(e)) from e
        feedback.pushInfo("\nRanking, da que mais precisa de atualização para a que menos precisa:")
        for i, r in enumerate(ranking, 1):
            nota = "sem nota" if r["nota"] is None else f"{r['nota']:.2f}".replace(".", ",")
            feedback.pushInfo(f"{i}. {r['carta']}: {nota}{' ▲' if r['falta_conjunto_inteiro'] else ''}. {r['o_que_fazer']}")
            if r["faltam"]:
                feedback.pushWarning(f"   {r['carta']}: faltam {len(r['faltam'])} quadros sem resposta")
            for t in r["avisos"]:
                feedback.pushInfo(f"   aviso: {t}")
        return {"RELATORIO": os.path.join(saida, "relatorio.html"), "RANKING": os.path.join(saida, "ranking.csv"),
                "FOLHAS": os.path.join(saida, "folhas.geojson")}


class Avaliar(_Base):
    def name(self):
        return "avaliar"

    def displayName(self):
        return "1. Avaliar cartas"

    def shortHelpString(self):
        return ("Desenha as feições principais de cada carta sobre a imagem atual, para a IA conferir com perguntas fechadas. "
                "A nota vai de 0 a 1: 1 é carta em dia.\n\n"
                "<b>Claude Code ou Codex:</b> a ferramenta não abre o Claude. Ela grava os quadros e mostra, no registro, o pedido que "
                "você cola nele. Quando ele terminar, rode “2. Calcular notas”. Os recortes são lidos pela IA e saem do "
                "computador.\n\n"
                "<b>API da Anthropic:</b> os recortes da imagem com os vetores saem do computador. Marque a autorização. A "
                "chave é a que já foi guardada pela janela do plugin e nunca é pedida aqui, para não ficar no histórico. Se o "
                "custo estimado passar do teto, nada é enviado.\n\n"
                "Se parar no meio, rode de novo com a mesma pasta: só o que falta é refeito.")

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterMultipleLayers(
            "CARTAS", "Cartas (zip, GeoPackage ou shapefiles)", QgsProcessing.TypeFile, optional=True))
        self.addParameter(QgsProcessingParameterFile(
            "PASTA", "Ou uma pasta com as cartas", behavior=PASTA, optional=True))
        self.addParameter(QgsProcessingParameterEnum("ESCALA", "Escala das cartas", [folhas.rotulo(e) for e in folhas.ESCALAS],
                                                     defaultValue=folhas.ESCALAS.index(50000)))
        self.addParameter(QgsProcessingParameterString("DATA_VETORES", "Mês/ano dos vetores (só informação)", optional=True))
        self.addParameter(QgsProcessingParameterRasterLayer("IMAGEM", "Imagem atual (camada aberta, arquivo ou WMS)"))
        self.addParameter(QgsProcessingParameterString("DATA_IMAGEM", "Mês/ano da imagem (só informação)", optional=True))
        self._saida()
        self.addParameter(QgsProcessingParameterEnum("QUEM", "Quem confere", ["Claude Code ou Codex, aberto por mim (sem chave de API)",
                                                                              "API da Anthropic, com a minha chave"],
                                                     defaultValue=AGENTE))
        self.addParameter(QgsProcessingParameterEnum("MODELO", "Modelo (só para a API)", ia.MODELOS, defaultValue=0))
        self.addParameter(QgsProcessingParameterBoolean(
            "AUTORIZO", "Sei que os recortes da imagem com os vetores saem do computador e autorizo o envio (só para a API)",
            defaultValue=False))
        self.addParameter(QgsProcessingParameterNumber("TETO", "Teto do custo estimado, em US$ (só para a API)", REAL, 10, False, 0))
        self._limites()
        self._resultados()
        self.addOutput(QgsProcessingOutputFile("INSTRUCOES", "Instruções para o agente"))
        self.addOutput(QgsProcessingOutputNumber("FALTAM", "Quadros sem resposta"))

    def _cartas(self, p, contexto):
        cs = self.parameterAsFileList(p, "CARTAS", contexto)
        pasta = self.parameterAsString(p, "PASTA", contexto)
        if pasta:
            cs += leitura.cartas_da_pasta(pasta)
        # vários shapefiles da mesma pasta são uma carta só
        cs = list(dict.fromkeys(os.path.dirname(c) if c.lower().endswith(".shp") else c for c in cs if c))
        if not cs:
            raise QgsProcessingException("Inclua pelo menos uma carta, ou uma pasta que tenha zip, GeoPackage ou shapefile.")
        nomes = [motor.nome_seguro(leitura.nome_da_carta(c)).lower() for c in cs]
        repetidos = sorted({n for n in nomes if nomes.count(n) > 1})
        if repetidos:
            raise QgsProcessingException("Há cartas com o mesmo nome: " + ", ".join(repetidos) + ". Renomeie os arquivos.")
        return cs

    def processAlgorithm(self, p, contexto, feedback):
        cartas = self._cartas(p, contexto)
        imagem = self.parameterAsRasterLayer(p, "IMAGEM", contexto)
        if imagem is None or not imagem.isValid() or not imagem.crs().isValid():
            raise QgsProcessingException("A imagem não abriu ou não tem sistema de coordenadas.")
        saida = self.parameterAsString(p, "SAIDA", contexto)
        escala = folhas.ESCALAS[self.parameterAsEnum(p, "ESCALA", contexto)]
        pela_api = self.parameterAsEnum(p, "QUEM", contexto) == API
        chave = ""
        if pela_api:
            if not self.parameterAsBool(p, "AUTORIZO", contexto):
                raise QgsProcessingException("Para usar a API, marque a autorização de envio. Sem ela, use o Claude Code ou o Codex.")
            chave = envio.le_chave()
            if not chave:
                raise QgsProcessingException("Falta a chave da API. Guarde a chave uma vez pela janela do plugin.")
        os.makedirs(saida, exist_ok=True)

        itens, instrucoes, prontas = [], [], 0
        for n, c in enumerate(cartas):
            nome = leitura.nome_da_carta(c)
            feedback.pushInfo(f"{nome}: lendo vetores")

            def avanco(feito, total):
                feedback.setProgress((n + feito / total) * 100 / len(cartas))
                QCoreApplication.processEvents()
                return not feedback.isCanceled()
            try:
                t = motor.prepara(c, nome, escala, self.parameterAsString(p, "DATA_VETORES", contexto).strip(), imagem,
                                  self.parameterAsString(p, "DATA_IMAGEM", contexto).strip(), saida, avanco)
            except (leitura.ErroCarta, OSError) as e:
                feedback.reportError(f"{nome} não foi avaliada: {e}")
                continue
            if t is None:
                feedback.pushInfo("Parado. O que ficou pronto será aproveitado na próxima vez.")
                return {}
            prontas += 1
            pasta = motor.pasta_da_carta(saida, nome)
            falta = motor.pendentes(pasta, t)
            feedback.pushInfo(f"{nome}: {t['modelagem']}; {len(falta)} quadros para a IA")
            itens += [(pasta, escala, q) for q in falta]
            if falta:
                instrucoes.append(os.path.basename(pasta) + "/INSTRUCOES.md")
        if not prontas:
            raise QgsProcessingException("Nenhuma carta pôde ser preparada. Os motivos estão acima.")

        if itens and not pela_api:
            arq = motor.escreve_roteiro(saida, instrucoes)
            feedback.pushInfo(f"\n{len(itens)} quadros prontos. Abra o Claude Code na pasta {os.path.normpath(saida)} e cole este pedido:\n\n"
                              f"{motor.pedido(arq)}\n\n"
                              "Quando ele terminar, rode “2. Calcular notas” com a mesma pasta de saída.")
            return {"INSTRUCOES": arq, "FALTAM": len(itens)}
        faltam = 0
        if itens:
            faltam = self._envia(itens, chave, ia.MODELOS[self.parameterAsEnum(p, "MODELO", contexto)],
                                 self.parameterAsDouble(p, "TETO", contexto), feedback)
        return {**self._calcula(saida, p, contexto, feedback), "FALTAM": faltam}

    @staticmethod
    def _envia(itens, chave, modelo, teto, feedback):
        custo = envio.custo_estimado(itens, modelo)
        feedback.pushInfo(f"\n{len(itens)} perguntas à IA, custo estimado de US$ {custo:.2f}.")
        if custo > teto:
            raise QgsProcessingException(f"O custo estimado, US$ {custo:.2f}, passa do teto de US$ {teto:.2f}. Nada foi enviado.")
        fila, laco, feitos = envio.Fila(itens, chave, modelo), QEventLoop(), [0]

        def andou(a, b):
            feitos[0] = a
            feedback.setProgress(100 * a / b)
        fila.andou.connect(andou)
        fila.erro.connect(lambda t: feedback.reportError(t))
        fila.acabou.connect(laco.quit)
        feedback.canceled.connect(fila.cancela)
        fila.comeca()
        if not fila.fim:
            laco.exec()
        feedback.canceled.disconnect(fila.cancela)
        if feitos[0] < len(itens):
            feedback.pushWarning(f"Faltaram {len(itens) - feitos[0]} quadros. Rode de novo para enviar só os que faltam.")
        return len(itens) - feitos[0]


class Calcular(_Base):
    def name(self):
        return "calcular"

    def displayName(self):
        return "2. Calcular notas"

    def shortHelpString(self):
        return ("Lê as respostas da IA na pasta de saída e grava o relatório, o ranking e o GeoJSON das folhas. "
                "Entram todas as cartas preparadas nessa pasta. Não usa IA nem rede.\n\n"
                "Se você corrigiu as marcas no mapa, salve a edição e marque “Usar as marcas que corrigi”. Sem isso, a nota "
                "sai de novo das respostas da IA e as correções ainda não recalculadas se perdem. Carta que já foi "
                "recalculada depois de revisão mantém as correções.")

    def initAlgorithm(self, config=None):
        self._saida()
        self.addParameter(QgsProcessingParameterBoolean("CORRIGIDAS", "Usar as marcas que corrigi no mapa", defaultValue=False))
        self._limites()
        self._resultados()

    def processAlgorithm(self, p, contexto, feedback):
        return self._calcula(self.parameterAsString(p, "SAIDA", contexto), p, contexto, feedback,
                             self.parameterAsBool(p, "CORRIGIDAS", contexto))
