# Aderência de Cartas 0.2.0

Plugin do QGIS que compara os vetores de uma ou mais cartas com uma imagem atual e diz quais cartas e quais conjuntos de feições precisam ser atualizados. É uma triagem: olha as feições principais da folha inteira e não extrai feições novas para uso na carta.

**Nota de 0 a 1: 1 é carta em dia, 0 é nada mais coincide.**

| Nota | Legenda | O que fazer |
|---|---|---|
| 0,90 a 1 | verde | em dia |
| 0,75 a 0,90 | amarelo | olhar com calma |
| 0 a 0,75 | vermelho | atualizar |
| sem nota | cinza | não deu para avaliar |

Os limites são **provisórios**: foram escolhidos sem calibração com cartas da DSG e podem ser mudados na aba Resultado.

## Como usar

1. Instale em Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP. Testado no QGIS 3.34 e no QGIS 4.4 (Linux); ainda não testado no Windows.
2. **Cartas:** adicione zips, GeoPackages ou shapefiles, um a um ou uma pasta com muitos zips. Aceita EDGV 3.0 (Topo e Orto) e 2.1.3. Confira a escala. O mês e o ano dos vetores são informativos: não entram na nota nem são enviados à IA pela API.
3. **Imagem:** escolha uma camada já aberta no QGIS, um arquivo local ou um WMS/XYZ.
4. **IA:** há dois caminhos.
   - *API da Anthropic*, com a sua chave. Os recortes da imagem com os vetores **saem do computador**, por isso há uma autorização a marcar. O modelo padrão, Claude Opus 5.6, exige que a Anthropic retenha os dados por 30 dias. Verifique se isso é permitido antes de usar material não público.
   - *Agente já conectado*, que lê os quadros e grava as respostas na pasta de saída, seguindo o arquivo INSTRUCOES.md. O agente vê o nome das pastas: não ponha o ano no nome do arquivo da carta.
5. Clique em **Avaliar cartas**. No fim, a aba Resultado mostra o ranking, da menor nota para a maior, e a pasta de saída recebe `relatorio.html` e `ranking.csv`.
6. Para corrigir a IA, carregue as marcas no mapa, edite, salve e clique em Recalcular.

**Sem cliques, por um agente ligado ao QGIS (MCP):** o módulo `aderencia_cartas.api` tem as funções `preparar`, `pendentes`, `pergunta`, `responder` e `calcular`. Exemplo no começo de `api.py`. Nenhuma delas altera a carta.

Se parar no meio, clique em Avaliar de novo: só os quadros que faltam são enviados.

## A fórmula

A IA não dá nota. Para cada feição ela marca uma opção: confere; mudou em parte (25, 50 ou 75% ainda confere); mudou de tipo; não existe; não dá para ver. Para o que falta na carta, ela só diz a célula do quadro (de A1 a F6) e uma opção fechada. **Ela não desenha, não dá coordenadas e não extrai nada.** O plugin mede e calcula:

- **T**: tamanho das feições principais na carta (metros, m² ou quantidade)
- **V**: parte de T conferida e visível
- **X**: parte de T conferida que não deu para ver
- **C**: tamanho que confere, dentro de V
- **N**: tamanho do que é novo na imagem e falta na carta

```
p  = C / V
T' = T × V / (V + X)
nota = p × T' / (T' + N)
```

Quando tudo foi conferido e visto, vira **nota = C / (T + N)**: o que coincide dividido por tudo o que existe na carta ou na imagem.

**Exemplo:** a carta tem 100 km de estrada. 60 km conferem, 20 km conferem pela metade e 20 km não existem mais. Há 40 km novos. C = 60 + 10 = 70. Nota = 70 / (100 + 40) = **0,50**.

É a mesma ideia do índice de Jaccard (interseção sobre união) e da medida "quality" usada para avaliar extração de estradas, TP / (TP + FP + FN).

- Jaccard, P. (1912). The distribution of the flora in the alpine zone. *New Phytologist*, 11(2), 37-50. https://doi.org/10.1111/j.1469-8137.1912.tb05611.x
- Heipke, C.; Mayer, H.; Wiedemann, C.; Jamet, O. (1997). Evaluation of Automatic Road Extraction. https://www.unibw.de/visual-computing/publikationen-vortraege/publikationen-1/pdf-dateien-publikationen/isprs-1997-xxxii-part3-4w2.pdf/@@download/file/ISPRS-1997-XXXII-part3-4W2.pdf

**Do conjunto à carta.** Vias de deslocamento ficam com a menor nota entre estradas e ruas; hidrografia, com a menor entre drenagem e massa d'água. A nota da carta é a média simples dos conjuntos avaliados.

## O que a IA responde

| Pergunta | Opções |
|---|---|
| Cada feição principal, com etiqueta, ainda bate com a imagem? | confere, mudou em parte, mudou de tipo, não existe, não dá para ver |
| Recortes ampliados ao longo das ruas: as linhas caem nas ruas? | as mesmas, menos mudou de tipo |
| Recortes ampliados das edificações: há construção no lugar? | confere, não existe, não dá para ver |
| Vãos: pedaços da folha sem nenhuma cobertura na carta, achados pelo próprio plugin. O que há ali? | nada a representar, vegetação ou cultivo, água, ou só uma parte |
| Faltas: em qual das 36 células do quadro há algo que a carta não tem? | estrada, ferrovia, drenagem, ruas, água, área edificada, edificação |

## Como a falta vira tamanho (N)

| Falta | Quanto soma em N |
|---|---|
| Estrada, ferrovia, drenagem | o lado da célula, uma vez por célula |
| Água, área edificada | a parte da célula informada (10, 25, 50, 75 ou 100%), menos o que a carta já tem ali |
| Área edificada onde a carta já mostra as casas uma a uma | desconta 2 mm em volta de cada edificação da carta |
| Ruas | a parte da célula vezes os metros de rua por m² de área edificada, medidos na própria carta |
| Edificação | o número de construções |
| Vegetação (vãos) | a área exata do vão |

É uma medida grossa, própria para triagem. Em 1:25.000 a célula tem perto de 580 m.

## O que entra na conta

Tamanhos em milímetros na escala da carta (1 mm = 50 m em 1:50.000):

| Feição | Entra se tiver pelo menos | Máximo |
|---|---|---|
| Estradas (trecho contínuo) | 40 mm | 10 por quadro |
| Ruas | 40 mm somados na folha | 48 recortes de 10 mm por carta |
| Ferrovia | 10 mm | 4 por quadro |
| Drenagem | 80 mm, ou 10 mm se tiver nome | 8 por quadro |
| Massa d'água | 16 mm² | 6 por quadro |
| Área edificada | 25 mm² | 6 por quadro |
| Vegetação | 40 mm² | 10 por quadro, mais até 10 vãos |
| Edificação | todas as que ficam fora de área edificada; dentro, só as que não são genéricas | 96 por carta |

Quando há mais feições que o máximo, valem as maiores do quadro, e a proporção que confere é estendida ao resto. A coluna "Conferido" do relatório diz quanto foi olhado. **Ruas e edificações são conferidas por amostra**, a distâncias iguais; estradas, água, área edificada e vegetação são conferidas na folha inteira.

A folha é dividida em 4 × 4 quadros até 1:50.000 e em 8 × 8 nas escalas menores. Uma carta 1:25.000 ou 1:50.000 dá até 25 perguntas à IA, com 41 imagens. Nos testes, um agente do Claude levou de 4 a 8 minutos por carta.

## Limites conhecidos

- **Drenagem que falta na carta passa despercebida.** No teste, nenhum dos 8 cursos apagados foi apontado.
- Rua que falta dentro do bairro é vista só em parte.
- O que está sob mata não aparece: fica "não dá para ver" e sai da conta.
- Os vãos só funcionam quando a carta fecha o terreno com vegetação, água e área edificada. Se mais de metade da folha não tem cobertura, a vegetação que falta não é avaliada, e o relatório avisa.
- Loteamento ralo que a carta mostra casa a casa não conta como área edificada que falta. Se ele adensou, a nota pode ficar alta demais.
- Campo ou cultivo com loteamento ralo por cima pode ser marcado como mudança de tipo e baixar a nota da vegetação de uma carta em dia.
- Represa seca pode ser marcada como mudança. Olhe a estação do ano da imagem.
- Se a carta não tem um conjunto, ele não é avaliado e não entra na média. O que só aparece na imagem é listado como "só na imagem".
- Ruas novas só entram se a carta tiver malha de ruas em área edificada para estimar o comprimento.
- A nota depende da imagem: resolução baixa ou imagem velha pioram a resposta.
- Uma carta recente com nota baixa sai marcada como "investigar".

Nomes de camadas tirados dos modelos públicos da DSG (github.com/dsgoficial/modelagens). Licença do plugin: GPL-2.0 ou posterior.
