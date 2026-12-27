# Aderência de Cartas 0.1.0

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

Se parar no meio, clique em Avaliar de novo: só os quadros que faltam são enviados.

## A fórmula

A IA não dá nota. Para cada feição ela marca uma opção: confere; mudou em parte (25, 50 ou 75% ainda confere); mudou de tipo; não existe; não dá para ver. Também contorna o que é novo. O plugin mede e calcula:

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

## O que entra na conta

Tamanhos em milímetros na escala da carta (1 mm = 50 m em 1:50.000):

| Feição | Entra se tiver pelo menos | Máximo por quadro |
|---|---|---|
| Estradas (trecho contínuo) | 40 mm | 10 |
| Ruas (todas juntas no quadro) | 40 mm somados | 1 |
| Ferrovia | 10 mm | 4 |
| Drenagem | 80 mm, ou 10 mm se tiver nome | 8 |
| Massa d'água | 16 mm² | 6 |
| Área edificada | 25 mm² | 6 |
| Vegetação | 40 mm² | 10 |
| Edificação | todas as que ficam fora de área edificada; dentro, só as que não são genéricas | até 96 por carta |

Quando há mais feições que o máximo, valem as maiores do quadro, e a proporção que confere é estendida ao resto. A coluna "Conferido" do relatório diz quanto foi olhado. As edificações são escolhidas por espaçamento regular no terreno quando passam de 96.

A folha é dividida em 4 × 4 quadros. Uma carta com muitas edificações dá 22 perguntas à IA e 38 imagens.

## Limites conhecidos

- Estradas e caminhos sob mata não aparecem: ficam "não dá para ver" e saem da conta. Se faltarem na carta, a IA não tem como notar.
- Se a carta não tem um conjunto (por exemplo, vegetação), ele não é avaliado e não entra na média.
- Área edificada menor que 25 mm² não conta como existente. Se uma cidade pequena cresceu muito desde então, a nota do conjunto vai a 0.
- Ruas novas só entram se a carta tiver malha de ruas para estimar o comprimento.
- A nota depende da imagem: resolução baixa ou imagem velha baixam a qualidade da resposta.
- Uma carta recente com nota baixa sai marcada como "investigar".

Nomes de camadas tirados dos modelos públicos da DSG (github.com/dsgoficial/modelagens). Licença do plugin: GPL-2.0 ou posterior.
