"""Envia os quadros à API da Anthropic, alguns ao mesmo tempo, sem travar a janela do QGIS.

Usa o gerenciador de rede do QGIS, então vale o proxy configurado nele.
"""
import json

from qgis.core import QgsApplication, QgsNetworkAccessManager
from qgis.PyQt.QtCore import QByteArray, QObject, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from . import ia, motor

EM_PARALELO = 4
TENTATIVAS = 4
ESPERA_MAXIMA_MS = 600000
CHAVE = "aderencia_cartas/chave_anthropic"
# US$ por milhão de tokens (entrada, saída), tabela da Anthropic de dezembro de 2026
PRECO = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0)}
TOKENS_IMAGEM, TOKENS_TEXTO, TOKENS_SAIDA = 2916, 2800, 3000  # por imagem; por pergunta; por resposta (suposto)


def custo_estimado(itens, modelo):
    """US$ para enviar itens, a mesma lista que a Fila recebe."""
    im = sum(2 if q["tipo"] == "quadro" else 1 for _, _, q in itens)
    pe, ps = PRECO[modelo]
    return ((im * TOKENS_IMAGEM + len(itens) * TOKENS_TEXTO) * pe + len(itens) * TOKENS_SAIDA * ps) / 1e6


def le_chave():
    v = QgsApplication.authManager().authSetting(CHAVE, "", True)
    return v if isinstance(v, str) else ""


def grava_chave(chave):
    """Fica cifrada no cofre de senhas do QGIS."""
    return QgsApplication.authManager().storeAuthSetting(CHAVE, chave, True)


class Fila(QObject):
    andou = pyqtSignal(int, int)
    erro = pyqtSignal(str)
    acabou = pyqtSignal()

    def __init__(self, itens, chave, modelo, parent=None):
        """itens: lista de (pasta da carta, escala, quadro)."""
        super().__init__(parent)
        self.espera = [(p, e, q, 1) for p, e, q in itens]
        self.total, self.feitos = len(itens), 0
        self.chave, self.modelo = chave, modelo
        self.ativos, self.agendados, self.parada, self.fim = {}, 0, False, False

    def comeca(self):
        self._puxa()

    def cancela(self):
        self.parada = True
        self.espera = []
        for r in list(self.ativos):
            r.abort()
        self._puxa()

    def _puxa(self):
        while self.espera and len(self.ativos) < EM_PARALELO:
            self._manda(self.espera.pop(0))
        if not self.fim and not self.espera and not self.ativos and (self.parada or not self.agendados):
            self.fim = True
            self.acabou.emit()

    def _manda(self, item):
        pasta, escala, q, _ = item
        corpo = json.dumps(ia.corpo_da_chamada(q, escala, pasta + "/quadros", self.modelo)).encode("utf-8")
        pedido = QNetworkRequest(QUrl(ia.URL))
        # a chave nunca segue para outro endereço
        pedido.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        for k, v in ia.cabecalhos(self.chave).items():
            pedido.setRawHeader(k.encode(), v.encode())
        r = QgsNetworkAccessManager.instance().post(pedido, QByteArray(corpo))
        # o QGIS corta pedidos parados há 60 s; a leitura de um quadro pode passar disso
        t = r.findChild(QTimer, "timeoutTimer")
        if t is not None:
            t.start(ESPERA_MAXIMA_MS)
        self.ativos[r] = item
        r.finished.connect(lambda: self._chegou(r))

    def _chegou(self, r):
        item = self.ativos.pop(r, None)
        if item is None:
            return
        pasta, escala, q, vez = item
        codigo = r.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        corpo = bytes(r.readAll())
        sem_rede = r.errorString() if r.error() != QNetworkReply.NetworkError.NoError and codigo is None else ""
        espera = bytes(r.rawHeader(b"retry-after")).decode("ascii", "ignore")
        r.deleteLater()
        if not self.parada:
            try:
                if sem_rede:
                    raise ia.RespostaInvalida(f"sem conexão com o serviço: {sem_rede}")
                resposta, uso = ia.le_resposta_api(codigo, corpo)
                motor.guarda_resposta(pasta, q, resposta, uso)
                self.feitos += 1
                self.andou.emit(self.feitos, self.total)
            except ia.RespostaInvalida as e:
                if codigo in (400, 401, 403, 404):  # repetir não resolve
                    self.erro.emit(f"{q['nome']}: {e}")
                    self.cancela()
                    return
                if vez < TENTATIVAS:
                    seg = int(espera) if espera.isdigit() else 2 ** vez
                    self.agendados += 1
                    QTimer.singleShot(1000 * min(seg, 120), lambda: self._de_novo((pasta, escala, q, vez + 1)))
                else:
                    self.erro.emit(f"{q['nome']}: {e}")
        self._puxa()

    def _de_novo(self, item):
        self.agendados -= 1
        if not self.parada:
            self.espera.append(item)
        self._puxa()
