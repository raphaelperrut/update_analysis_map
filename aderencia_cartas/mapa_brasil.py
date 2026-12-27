"""Aba do mapa do Brasil: grade das folhas por escala, notas importadas e exportação do panorama."""
import html
import os

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QLineF, QPointF, QRectF, Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import (QBrush, QColor, QDesktopServices, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                             QPolygonF, QTransform)
from qgis.PyQt.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                                 QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QToolTip,
                                 QVBoxLayout, QWidget)

from . import classes as K
from . import folhas, panorama, relatorio

GUARDA = "aderencia_cartas/"
GERAL = "Nota geral da carta"
ACHATA = 0.97  # largura do grau de longitude na latitude média do país
BRASIL = (-74.5, -36.0, -34.0, 5.8)  # com folga ao sul para o aviso da grade
PX_GRADE = 5  # lado mínimo da folha na tela, em pixels, para desenhar a grade dela
PX_FOLHA = 5  # lado mínimo com que uma folha avaliada aparece no mapa do país inteiro


def arquivo_do_acervo():
    return os.path.join(QgsApplication.qgisSettingsDirPath(), "aderencia_cartas", "mapa_brasil.geojson")


def nota_de(reg, conjunto):
    """(nota, parecer sem limites aplicados) do conjunto escolhido, ou da carta."""
    if conjunto == GERAL:
        return reg["nota"], folhas.situacao_geral(reg)
    v = reg["conjuntos"][conjunto]
    return v["nota"], v["situacao"]


class Mapa(QWidget):
    """Desenho próprio, sem camadas do QGIS: são 46 mil folhas em 1:25.000 e a grade precisa abrir na hora."""
    clicada = pyqtSignal(object)

    def __init__(self, acervo, limites):
        super().__init__()
        self.acervo, self.limites = acervo, limites
        self.escala, self.conjunto = 25000, GERAL
        self.selecao = self.sob = self._arrasto = None
        self._mexeu = self._mexendo = False
        self._fundo, self._puxado = None, QPointF(0, 0)
        self.cx, self.cy, self.zoom = 0.0, 0.0, None  # centro em graus; pixels por grau de latitude
        self.setMouseTracking(True)
        self.setMinimumSize(420, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.ufs = QPainterPath()
        for anel in folhas.grade()["ufs"]:
            self.ufs.addPolygon(QPolygonF([QPointF(x, y) for x, y in anel]))
            self.ufs.closeSubpath()
        self.ufs.setFillRule(Qt.FillRule.WindingFill)

    # ------------------------------------------------------------- vista

    def enquadra(self, x0, y0, x1, y1):
        self.cx, self.cy = (x0 + x1) / 2, (y0 + y1) / 2
        self.zoom = min((self.width() - 20) / ((x1 - x0) * ACHATA), (self.height() - 20) / (y1 - y0))
        self.redesenha()

    def enquadra_brasil(self):
        self.enquadra(*BRASIL)

    def enquadra_folhas(self, regs):
        """Mostra as folhas com território em volta, para o operador saber onde está."""
        if not regs:
            return self.enquadra_brasil()
        ls = [folhas.limites(r["escala"], r["col"], r["lin"]) for r in regs]
        x0, y0, x1, y1 = min(a[0] for a in ls), min(a[1] for a in ls), max(a[2] for a in ls), max(a[3] for a in ls)
        margem = max(4 * folhas.LADO[regs[0]["escala"]][0], 0.15 * max(x1 - x0, y1 - y0))
        self.enquadra(x0 - margem, y0 - margem, x1 + margem, y1 + margem)

    def _tela(self, x, y):
        return QPointF(self.width() / 2 + (x - self.cx) * ACHATA * self.zoom, self.height() / 2 - (y - self.cy) * self.zoom)

    def _terra(self, p):
        return (self.cx + (p.x() - self.width() / 2) / (ACHATA * self.zoom), self.cy - (p.y() - self.height() / 2) / self.zoom)

    def redesenha(self):
        self._fundo = None
        self.update()

    def resizeEvent(self, ev):
        if self.zoom is None or not self._mexeu:
            self.enquadra_brasil()
        self.redesenha()

    # ------------------------------------------------------------- desenho

    def _ret(self, e, col, lin, minimo=0):
        x0, y0, x1, y1 = folhas.limites(e, col, lin)
        r = QRectF(self._tela(x0, y1), self._tela(x1, y0))
        if min(r.width(), r.height()) < minimo:
            c = r.center()
            r = QRectF(c.x() - minimo / 2, c.y() - minimo / 2, minimo, minimo)
        return r

    def grade_visivel(self):
        """Escala cuja grade cabe na tela: a escolhida ou a primeira menor com folhas grandes o bastante."""
        for e in folhas.ESCALAS[folhas.ESCALAS.index(self.escala):]:
            if folhas.LADO[e][1] * self.zoom >= PX_GRADE:
                return e
        return folhas.ESCALAS[-1]

    def _linhas_da_grade(self, e):
        lx, ly = folhas.LADO[e]
        ox, oy = self._terra(QPointF(0, 0))
        lx1, ly1 = self._terra(QPointF(self.width(), self.height()))
        c0, l0 = folhas.celula(e, ox, oy)
        c1, l1 = folhas.celula(e, lx1, ly1)
        ls = []
        for lin, a, b in folhas.grade()["grade"][str(e)]:
            a, b = max(a, c0), min(b, c1)
            if not l0 <= lin <= l1 or a > b:
                continue
            p, q = self._tela(-180 + a * lx, 90 - lin * ly), self._tela(-180 + (b + 1) * lx, 90 - (lin + 1) * ly)
            ls += [QLineF(p.x(), p.y(), q.x(), p.y()), QLineF(p.x(), q.y(), q.x(), q.y())]
            passo = lx * ACHATA * self.zoom
            ls += [QLineF(p.x() + i * passo, p.y(), p.x() + i * passo, q.y()) for i in range(b - a + 2)]
        return ls

    def _desenha_fundo(self):
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(QColor(panorama.COR["mar"]))
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        o = self._tela(0, 0)
        t = QTransform(ACHATA * self.zoom, 0, 0, -self.zoom, o.x(), o.y())
        divisa = QPen(QColor(panorama.COR["divisa"]), 1.2)
        divisa.setCosmetic(True)
        p.setTransform(t, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(panorama.COR["terra"]))
        p.drawPath(self.ufs)
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(QPen(QColor(panorama.COR["grade"]), 1))
        p.drawLines(self._linhas_da_grade(self.grade_visivel()))
        lim = self.limites()
        area = QRectF(self.rect())
        for r in self.acervo.da_escala(self.escala):
            q = self._ret(r["escala"], r["col"], r["lin"], PX_FOLHA)
            if not q.intersects(area):
                continue
            nota, sit = nota_de(r, self.conjunto)
            cor = QColor(panorama.cor(nota, sit, lim))
            p.setPen(QPen(QColor(panorama.COR["borda"]), 1) if q.width() > 9 else Qt.PenStyle.NoPen)
            p.setBrush(cor)
            p.drawRect(q)
            if folhas.parecer(nota, sit, lim) == "sem nota":
                p.setBrush(QBrush(QColor(panorama.COR["risco"]), Qt.BrushStyle.BDiagPattern))
                p.drawRect(q)
            if q.width() >= 44:
                p.setPen(QColor(panorama.tinta(cor.name())))
                p.drawText(q, Qt.AlignmentFlag.AlignCenter, relatorio.nt(nota))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setTransform(t, True)
        p.setPen(divisa)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(self.ufs)
        p.end()
        return pm

    def paintEvent(self, ev):
        if self._fundo is None:
            self._fundo = self._desenha_fundo()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(panorama.COR["mar"]))
        p.drawPixmap(self._puxado, self._fundo)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for c, larg in ((self.sob, 1.5), (self.selecao, 3)):
            if c:
                p.setPen(QPen(QColor(panorama.COR["selecao"]), larg))
                p.drawRect(self._ret(self.escala, *c, minimo=PX_FOLHA + 3))
        v = self.grade_visivel()
        if v != self.escala:
            t = f"Grade {folhas.rotulo(v)}. Aproxime para ver a {folhas.rotulo(self.escala)}."
            m = p.fontMetrics()
            r = QRectF(8, self.height() - m.height() - 16, m.horizontalAdvance(t) + 16, m.height() + 8)
            p.fillRect(r, QColor(255, 255, 255, 225))
            p.setPen(QColor("#1c1c1c"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, t)
        p.end()

    # ------------------------------------------------------------- mouse

    def folha_em(self, pos):
        """(coluna, linha) sob o cursor. Folha avaliada pequena na tela vale pelo quadradinho desenhado."""
        c = folhas.celula(self.escala, *self._terra(pos))
        lx, ly = folhas.LADO[self.escala]
        raio = PX_FOLHA / 2 + 1
        nx, ny = (int(raio / (lado * self.zoom)) + 1 for lado in (lx * ACHATA, ly))
        melhor = None
        for col in range(c[0] - nx, c[0] + nx + 1):
            for lin in range(c[1] - ny, c[1] + ny + 1):
                if (self.escala, col, lin) in self.acervo.folhas:
                    q = self._ret(self.escala, col, lin, PX_FOLHA + 2)
                    d = QLineF(q.center(), pos).length()
                    if q.contains(pos) and (melhor is None or d < melhor[0]):
                        melhor = (d, (col, lin))
        if melhor:
            return melhor[1]
        return c if folhas.na_grade(self.escala, *c) else None

    def mouseMoveEvent(self, ev):
        pos, tela = _pos(ev)
        if self._arrasto:
            ini, cx, cy = self._arrasto
            d = pos - ini
            if self._mexendo or d.manhattanLength() > 4:
                self._mexendo = self._mexeu = True
                self.cx, self.cy = cx - d.x() / (ACHATA * self.zoom), cy + d.y() / self.zoom
                self._puxado = d  # com o país cheio, redesenhar a cada movimento travaria: só desloca o que já está pronto
                self.update()
            return
        c = self.folha_em(pos)
        if c != self.sob:
            self.sob = c
            self.update()
        if c:
            QToolTip.showText(tela, dica(self.acervo.folhas.get((self.escala, *c)), self.escala, *c, self.limites()), self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._arrasto = (_pos(ev)[0], self.cx, self.cy)
            self._mexendo = False

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton or not self._arrasto:
            return
        self._arrasto = None
        self._puxado = QPointF(0, 0)
        if self._mexendo:
            self.redesenha()
        else:
            self.seleciona(self.folha_em(_pos(ev)[0]))

    def seleciona(self, c):
        self.selecao = c
        self.update()
        self.clicada.emit(c)

    def leaveEvent(self, ev):
        self.sob = None
        self.update()

    def wheelEvent(self, ev):
        pos = ev.position()
        self.amplia(1.25 ** (ev.angleDelta().y() / 120), pos)
        ev.accept()

    def amplia(self, fator, pos=None):
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        x, y = self._terra(pos)
        self.zoom = min(4000.0, max(6.0, self.zoom * fator))
        x2, y2 = self._terra(pos)
        self.cx, self.cy = self.cx + x - x2, self.cy + y - y2
        self._mexeu = True
        self.redesenha()


def _pos(ev):
    """(posição na peça, posição na tela), em Qt 5 e Qt 6."""
    if hasattr(ev, "position"):
        return ev.position(), ev.globalPosition().toPoint()
    return QPointF(ev.pos()), ev.globalPos()


def dica(reg, e, col, lin, lim):
    """Texto da folha, em HTML simples: o mesmo ao passar o mouse e no painel."""
    t = f"<b><nobr>{html.escape(folhas.nome(e, col, lin)).replace(' · ', '</nobr><br><nobr>')}</nobr></b><br>{folhas.rotulo(e)}"
    if reg is None:
        return t + "<br>Folha ainda sem avaliação."
    x = html.escape
    t += (f"<br>Carta: {x(reg['carta'])}<br>Vetores: {x(reg['data_vetores'] or 'sem data')} · "
          f"imagem: {x(reg['data_imagem'] or 'sem data')}")
    linhas = [(GERAL, reg["nota"], folhas.situacao_geral(reg))] + [(c, v["nota"], v["situacao"]) for c, v in reg["conjuntos"].items()]
    t += "<table cellspacing='0' cellpadding='2'>"
    for nome, nota, sit in linhas:
        cor = panorama.cor(nota, sit, lim)
        n = f"<b>{x(nome)}</b>" if nome == GERAL else x(nome)
        t += (f"<tr><td><span style='background-color:{cor};color:{cor}'>&nbsp;■&nbsp;</span> {n}&nbsp;&nbsp;</td>"
              f"<td align='right'><b>{relatorio.nt(nota).replace(',', ',&#8288;')}</b>&nbsp;&nbsp;</td><td>{folhas.parecer(nota, sit, lim)}</td></tr>")
    t += "</table>"
    if reg["surgiu"]:
        t += f"Surgiu e a carta não tinha: {x(reg['surgiu'])}.<br>"
    if reg["quadros_sem_resposta"]:
        t += f"Avaliação incompleta: faltam {reg['quadros_sem_resposta']} quadros.<br>"
    if reg["revisada"]:
        t += "Marcas revisadas pelo operador.<br>"
    return t


class Pergunta(QDialog):
    """Folha que já tem dados: mostra a que está no mapa e a que chega, lado a lado."""
    SIM, NAO, SIM_TODAS, NAO_TODAS = range(1, 5)

    def __init__(self, pai, atual, nova, lim, em_lote):
        super().__init__(pai)
        self.setWindowTitle("Esta folha já tem dados")
        self.resposta = self.NAO
        v = QVBoxLayout(self)
        e = atual["escala"]
        tit = QLabel(f"<b>{html.escape(folhas.nome(e, atual['col'], atual['lin']))}</b>, {folhas.rotulo(e)}, já está "
                     "preenchida no mapa.<br>Deseja substituir os dados atuais pelos novos?")
        tit.setWordWrap(True)
        v.addWidget(tit)
        linhas = [("Carta", atual["carta"], nova["carta"]),
                  ("Mês/ano dos vetores", atual["data_vetores"] or "sem data", nova["data_vetores"] or "sem data"),
                  ("Mês/ano da imagem", atual["data_imagem"] or "sem data", nova["data_imagem"] or "sem data"),
                  ("Avaliada em", _dia(atual["avaliada_em"]), _dia(nova["avaliada_em"]))]
        notas = [(GERAL, *((r["nota"], folhas.situacao_geral(r)) for r in (atual, nova)))]
        notas += [(c, *((r["conjuntos"][c]["nota"], r["conjuntos"][c]["situacao"]) for r in (atual, nova)))
                  for c in atual["conjuntos"]]
        tab = QTableWidget(len(linhas) + len(notas), 3)
        tab.setHorizontalHeaderLabels(["", "No mapa hoje", "No arquivo novo"])
        tab.verticalHeader().hide()
        tab.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tab.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        for i, vals in enumerate(linhas):
            for j, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setToolTip(t)
                tab.setItem(i, j, it)
        for i, (nome, *pares) in enumerate(notas, len(linhas)):
            tab.setItem(i, 0, QTableWidgetItem(nome))
            for j, (nota, sit) in enumerate(pares, 1):
                par = folhas.parecer(nota, sit, lim)
                it = QTableWidgetItem(par if nota is None else f"{relatorio.nt(nota)}  {par}")
                cor = panorama.cor(nota, sit, lim)
                it.setBackground(QColor(cor))
                it.setForeground(QColor(panorama.tinta(cor)))
                tab.setItem(i, j, it)
        cab = tab.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for j in (1, 2):
            cab.setSectionResizeMode(j, QHeaderView.ResizeMode.Stretch)
        v.addWidget(tab, 1)
        h = QHBoxLayout()
        h.addStretch(1)
        botoes = [("Sim, substituir", self.SIM), ("Não, manter", self.NAO)]
        if em_lote:
            botoes += [("Sim para todas", self.SIM_TODAS), ("Não para todas", self.NAO_TODAS)]
        for texto, r in botoes:
            b = QPushButton(texto)
            b.setAutoDefault(r == self.NAO)
            b.setDefault(r == self.NAO)
            b.clicked.connect(lambda _=False, r=r: self._responde(r))
            h.addWidget(b)
        v.addLayout(h)
        self.resize(620, 500)

    def _responde(self, r):
        self.resposta = r
        self.accept()


def _dia(iso):
    p = iso.split("-")
    return "/".join(reversed(p)) if len(p) == 3 else iso


class Legenda(QWidget):
    """Mesmos itens do HTML exportado; o vermelho escurece conforme a nota cai."""

    def __init__(self, limites):
        super().__init__()
        self.limites = limites
        self.setMinimumHeight(self.fontMetrics().height() * 2 + 14)

    def paintEvent(self, ev):
        p = QPainter(self)
        m = p.fontMetrics()
        h = m.height()
        p.setPen(self.palette().color(self.foregroundRole()))
        x, y = 0, 3
        for amostra, texto in panorama.legenda(self.limites()):
            larg = 60 if len(amostra) > 1 else 18
            total = larg + 6 + m.horizontalAdvance(texto) + 18
            if x and x + total > self.width():
                x, y = 0, y + h + 6
            r = QRectF(x, y + 1, larg, h - 2)
            if len(amostra) > 1:
                g = QLinearGradient(r.topLeft(), r.topRight())
                g.setColorAt(0, QColor(amostra[0]))
                g.setColorAt(1, QColor(amostra[1]))
                p.fillRect(r, QBrush(g))
            else:
                p.fillRect(r, QColor(amostra[0]))
                if amostra[0] == panorama.COR["sem nota"]:
                    p.fillRect(r, QBrush(QColor(panorama.COR["risco"]), Qt.BrushStyle.BDiagPattern))
            p.drawRect(r)
            p.drawText(QPointF(x + larg + 6, y + m.ascent()), texto)
            x += total
        p.end()


class Aba(QWidget):
    """janela precisa ter _limites() e, se já houve avaliação, a pasta de saída em saida.filePath()."""

    def __init__(self, janela, arquivo=None):
        super().__init__()
        self.janela = janela
        arquivo = arquivo or arquivo_do_acervo()
        erro = None
        try:
            self.acervo = folhas.Acervo(arquivo, K.CONJUNTOS)
        except folhas.ErroFolha as e:
            # não perde o que havia: guarda o arquivo ruim ao lado e começa outro
            guardado = arquivo + ".com_erro"
            os.replace(arquivo, guardado)
            self.acervo = folhas.Acervo(arquivo, K.CONJUNTOS)
            erro = f"O mapa guardado não abriu ({e}). Ele foi preservado em {guardado}, e o mapa começou vazio."
        self.mapa = Mapa(self.acervo, janela._limites)
        self.escala, self.conjunto = QComboBox(), QComboBox()
        for e in folhas.ESCALAS:
            self.escala.addItem(folhas.rotulo(e), e)
        self.conjunto.addItems([GERAL] + K.CONJUNTOS)
        self.escala.currentIndexChanged.connect(self._muda)
        self.conjunto.currentIndexChanged.connect(self._muda)
        h = QHBoxLayout()
        for w in (QLabel("Escala:"), self.escala, QLabel("Mostrar:"), self.conjunto):
            h.addWidget(w)
        h.addStretch(1)
        for texto, f in (("+", lambda: self.mapa.amplia(1.6)), ("−", lambda: self.mapa.amplia(1 / 1.6)),
                         ("Brasil inteiro", self.mapa.enquadra_brasil),
                         ("Folhas avaliadas", lambda: self.mapa.enquadra_folhas(self._da_escala()))):
            b = self._botao(texto, f)
            if len(texto) == 1:
                b.setFixedWidth(34)
            h.addWidget(b)
        self.detalhe = QLabel()
        self.detalhe.setWordWrap(True)
        self.detalhe.setTextFormat(Qt.TextFormat.RichText)
        self.detalhe.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.detalhe.setMargin(8)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(self.detalhe)
        self.b_tira = self._botao("Tirar esta folha do mapa", self._tira)
        lado = QWidget()
        lv = QVBoxLayout(lado)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(rolagem, 1)
        lv.addWidget(self.b_tira)
        div = QSplitter()
        div.addWidget(self.mapa)
        div.addWidget(lado)
        div.setStretchFactor(0, 3)
        div.setStretchFactor(1, 1)
        div.setSizes([600, 300])
        self.legenda = Legenda(janela._limites)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        r = QHBoxLayout()
        self.b_importa = self._botao("Importar GeoJSON…", self._importa)
        self.b_importa.setToolTip("O folhas.geojson que a avaliação grava na pasta de saída, ou um compilado exportado aqui.")
        self.b_geojson = self._botao("Exportar GeoJSON compilado…", self._exporta_geojson)
        self.b_geojson.setToolTip("Um arquivo por escala, com todas as folhas que já estão no mapa.")
        self.b_html = self._botao("Exportar HTML interativo…", self._exporta_html)
        self.b_html.setToolTip("Uma página com as quatro escalas, que abre em qualquer navegador, sem internet.")
        for b in (self.b_importa, self.b_geojson, self.b_html):
            r.addWidget(b)
        r.addStretch(1)
        v = QVBoxLayout(self)
        v.addLayout(h)
        v.addWidget(div, 1)
        v.addWidget(self.legenda)
        v.addWidget(self.resumo)
        v.addLayout(r)
        self.mapa.clicada.connect(self._mostra)
        self._atualiza()
        if erro:
            self.resumo.setText(erro)

    @staticmethod
    def _botao(texto, f):
        b = QPushButton(texto)
        b.setAutoDefault(False)
        b.clicked.connect(lambda _=False: f())
        return b

    def showEvent(self, ev):
        # os limites podem ter mudado na aba de resultado
        super().showEvent(ev)
        self.mapa.redesenha()
        self.legenda.update()

    def _da_escala(self):
        return self.acervo.da_escala(self.mapa.escala)

    def _muda(self, *_):
        e = self.escala.currentData()
        if e != self.mapa.escala:
            self.mapa.escala, self.mapa.selecao, self.mapa.sob = e, None, None
        self.mapa.conjunto = self.conjunto.currentText()
        self._atualiza()

    def _atualiza(self):
        self.mapa.redesenha()
        self._mostra(self.mapa.selecao)
        regs, lim = self._da_escala(), self.janela._limites()
        n = {}
        for r in regs:
            p = folhas.parecer(*nota_de(r, self.mapa.conjunto), lim)
            n[p] = n.get(p, 0) + 1
        partes = [f"{n[p]} {rot}" for p, rot in (("atualizar", "a atualizar"), ("olhar com calma", "para olhar com calma"),
                                                (folhas.FALTA_CONJUNTO, "em que falta um conjunto inteiro"), ("em dia", "em dia"), ("só na imagem", "que faltam na carta"), ("sem nota", "sem nota"),
                                                ("não há na carta", "sem essas feições na carta")) if p in n]
        total = sum(f[2] - f[1] + 1 for f in folhas.grade()["grade"][str(self.mapa.escala)])
        self.resumo.setText(f"{folhas.rotulo(self.mapa.escala)}, {self.mapa.conjunto.lower()}: {_mil(len(regs))} de cerca de "
                            f"{_mil(total)} folhas do país avaliadas" + (": " + ", ".join(partes) if partes else "") + ".")
        for b in (self.b_geojson, self.b_html):
            b.setEnabled(bool(self.acervo.folhas))

    def _mostra(self, c):
        reg = self.acervo.folhas.get((self.mapa.escala, *c)) if c else None
        self.detalhe.setText(dica(reg, self.mapa.escala, *c, self.janela._limites()) if c else
                             "Passe o mouse sobre uma folha para ver as notas. Clique para fixá-la aqui.<br><br>"
                             "Arraste para mover o mapa e use a roda do mouse para aproximar.")
        self.b_tira.setEnabled(reg is not None)

    # ------------------------------------------------------------- ações

    def _avisa(self, t):
        QMessageBox.warning(self, "Aderência de Cartas", t)

    def _importa(self):
        s = QgsSettings()
        saida = self.janela.saida.filePath()
        sugestao = os.path.join(saida, "folhas.geojson") if saida else ""
        fs, _ = QFileDialog.getOpenFileNames(self, "GeoJSON das notas", sugestao if os.path.exists(sugestao)
                                             else s.value(GUARDA + "mapa_pasta", ""), "GeoJSON (*.geojson *.json)")
        if fs:
            s.setValue(GUARDA + "mapa_pasta", os.path.dirname(fs[0]))
            self.importa(fs)

    def importa(self, arquivos):
        regs, erros = [], []
        for a in arquivos:
            try:
                regs += folhas.le(a, K.CONJUNTOS)
            except folhas.ErroFolha as e:
                erros.append(f"{os.path.basename(a)}: {e}")
        if erros:
            self._avisa("Não foi importado:\n" + "\n".join(erros))
        if not regs:
            return None
        todas = {"r": None}
        conflitos = sum(1 for r in regs if self.acervo.folhas.get(self.acervo.id(r), r) != r)

        def pergunta(atual, nova):
            if todas["r"] is None:
                d = Pergunta(self, atual, nova, self.janela._limites(), conflitos > 1)
                d.exec()
                if d.resposta in (Pergunta.SIM_TODAS, Pergunta.NAO_TODAS):
                    todas["r"] = d.resposta == Pergunta.SIM_TODAS
                return d.resposta in (Pergunta.SIM, Pergunta.SIM_TODAS)
            return todas["r"]
        try:
            n = self.acervo.importa(regs, pergunta)
        except OSError as e:
            self._avisa(f"O mapa não pôde ser gravado: {e}")
            return None
        escalas = [r["escala"] for r in regs]
        if self.mapa.escala not in escalas:
            self.escala.setCurrentIndex(folhas.ESCALAS.index(max(set(escalas), key=escalas.count)))
        self._atualiza()
        self.mapa._mexeu = True
        self.mapa.enquadra_folhas([r for r in regs if r["escala"] == self.mapa.escala])
        t = [f"{n[k]} {um if n[k] == 1 else varias}" for k, um, varias in (
            ("novas", "folha nova", "folhas novas"), ("substituidas", "substituída", "substituídas"),
            ("mantidas", "mantida como estava", "mantidas como estavam"), ("iguais", "já estava igual", "já estavam iguais")) if n[k]]
        self.resumo.setText("Importação: " + ", ".join(t) + ". " + self.resumo.text())
        return n

    def _tira(self):
        c = self.mapa.selecao
        if QMessageBox.question(self, "Aderência de Cartas", f"Tirar do mapa as notas da folha "
                                f"{folhas.nome(self.mapa.escala, *c)}?") == QMessageBox.StandardButton.Yes:
            self.acervo.remove((self.mapa.escala, *c))
            self._atualiza()

    def _exporta_geojson(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta para os GeoJSON, um por escala", self.janela.saida.filePath())
        if p:
            self._feito(self.exporta_geojson(p), p)

    def exporta_geojson(self, pasta):
        """Um arquivo por escala que tenha folhas. Devolve os nomes gravados."""
        nomes = []
        for e in folhas.ESCALAS:
            regs = self.acervo.da_escala(e)
            if regs:
                nomes.append(f"aderencia_{e // 1000}mil.geojson")
                folhas.grava_json(os.path.join(pasta, nomes[-1]), folhas.geojson(regs, self.janela._limites(), K.CONJUNTOS))
        return nomes

    def _exporta_html(self):
        a, _ = QFileDialog.getSaveFileName(self, "HTML interativo", os.path.join(self.janela.saida.filePath() or "",
                                           "panorama_aderencia.html"), "HTML (*.html)")
        if not a:
            return
        a = a if a.lower().endswith((".html", ".htm")) else a + ".html"
        self.exporta_html(a)
        self._feito([os.path.basename(a)], os.path.dirname(a))
        QDesktopServices.openUrl(QUrl.fromLocalFile(a))

    def exporta_html(self, arquivo):
        panorama.grava(arquivo, list(self.acervo.folhas.values()), self.janela._limites(), K.CONJUNTOS,
                       self.mapa.escala, None if self.mapa.conjunto == GERAL else self.mapa.conjunto)

    def _feito(self, nomes, pasta):
        self.resumo.setText(f"Gravado em {pasta}: {', '.join(nomes)}.")


def _mil(n):
    return f"{n:,}".replace(",", ".")
