# Aderência de Cartas 0.3.5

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

1. Baixe `aderencia_cartas_X.Y.Z.zip` em https://github.com/raphaelperrut/update_analysis_map/releases/latest. O botão "Download ZIP" da página do código **não** instala no QGIS. Instale em Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP. Testado no QGIS 3.34 e no QGIS 4.4, em Linux. No Windows, a 0.3.2 instalou e abriu; a avaliação completa ainda não foi testada lá.
2. **Cartas:** adicione zips, GeoPackages ou shapefiles, um a um ou uma pasta com muitos zips. Aceita EDGV 3.0 (Topo e Orto) e 2.1.3. Confira a escala. O mês e o ano dos vetores são informativos: não entram na nota nem são enviados à IA pela API.
3. **Imagem:** escolha uma camada já aberta no QGIS, um arquivo local ou um WMS/XYZ.
4. **Quem confere:** há dois caminhos.
   - *Claude Code ou Codex, aberto por você.* Não usa chave de API. O plugin **não abre** o Claude: ele desenha os quadros e mostra um pedido pronto para colar. Passo a passo:
     1. Escolha a pasta de saída e clique em **Preparar quadros**.
     2. Abra o Claude Code na pasta de saída, copie o pedido e cole nele. Ele lê as imagens e grava as respostas nessa pasta.
     3. Quando ele terminar, volte ao plugin e clique em **Calcular notas**.

     Esse caminho só usa arquivos e não precisa do MCP. O Claude Code vê o nome das pastas: não ponha o ano no nome do arquivo da carta. Com o Codex, ainda não foi testado.
   - *API da Anthropic*, com a sua chave. O plugin envia sozinho quando você clica em **Avaliar cartas**. Há uma autorização a marcar. O modelo padrão, Claude Opus 5.6, exige que a Anthropic retenha os dados por 30 dias.

   Nos dois casos, os recortes da imagem com os vetores **saem do computador**. Verifique se isso é permitido antes de usar material não público.
5. Escolha uma pasta de saída só para isso. O plugin não mexe em pasta que não criou. No fim, a aba Resultado mostra o ranking, das que mais precisam de atualização para as que menos precisam, e a pasta de saída recebe `relatorio.html` e `ranking.csv`.
6. Para corrigir a IA, carregue as marcas no mapa, edite, salve e clique em Recalcular.

**Para abrir o plugin:** use o ícone na barra, o menu Complementos > Aderência de Cartas ou o item Aderência de Cartas na Caixa de Ferramentas de Processamento. Os três abrem a mesma janela, com as abas Cartas e imagem, Resultado e Mapa do Brasil.

**Sem cliques, por um agente ligado ao QGIS (MCP):** o módulo `aderencia_cartas.api` tem as funções `preparar`, `pendentes`, `pergunta`, `responder` e `calcular`. Exemplo no começo de `api.py`. Nenhuma delas altera a carta.

Durante o processamento, os botões e campos das abas Cartas e imagem e Resultado que mexem na avaliação ficam desabilitados. A tabela de cartas continua rolando, e **Parar** continua ativo. Se parar no meio, clique de novo no mesmo botão: só o que falta é refeito.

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

**Quando falta um conjunto inteiro (▲).** Se a carta não tem um conjunto entre as feições principais e a imagem mostra, não há o que comparar: o conjunto fica sem nota e fora da média. Para uma cidade nova não passar despercebida, a carta ganha o sinal ▲ ao lado da nota e **sobe para o primeiro grupo do ranking**, seja qual for a nota, quando o que surgiu tem pelo menos:

| Conjunto | Tamanho na escala da carta | Em 1:50.000 | Em 1:100.000 |
|---|---|---|---|
| Estrada, ferrovia, drenagem | 100 mm | 5 km | 10 km |
| Massa d'água | 160 mm² | 40 ha | 160 ha |
| Área edificada | 250 mm² | 62 ha | 250 ha |
| Vegetação | 400 mm² | 100 ha | 400 ha |
| Edificação | 10 construções | 10 | 10 |

Abaixo disso, aparece só na coluna "o que fazer". Esses tamanhos também são provisórios.

**Ordem do ranking:** primeiro as cartas a atualizar e as com ▲, depois as de olhar com calma, depois as em dia. Em cada grupo, da menor nota para a maior.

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

## Folhas de fronteira

A conferência é feita só dentro do Brasil. Em folha cortada pela divisa com outro país:

- o lado de fora aparece em cinza para a IA, e os quadros que ficam todos fora não são perguntados;
- as feições da carta são cortadas na divisa, com uma folga de 2 mm na escala da carta (no mínimo 100 m), para não perder o rio ou a estrada que corre sobre ela. Rio de divisa desenhado como linha fica inteiro quando pelo menos metade dele está nessa folga;
- falta em célula partida pela divisa conta só na proporção que está no Brasil;
- o relatório avisa quanto da folha entrou.

Só a divisa terrestre recorta: no litoral nada muda. Folha toda no Brasil dá a mesma nota da 0.3.3. Folha de fronteira preparada na 0.3.3 ou antes é refeita, com novas respostas da IA, quando se clica em Preparar quadros ou Avaliar cartas.

Limite: IBGE, Malha Municipal Digital 2025 (`BR_Pais_2025`), trecho terrestre, simplificado a 5 m. Comparado com imagem atual em oito pontos da fronteira, acompanha o rio ou a rua da divisa; onde o rio mudou de curso, como em um trecho do Guaporé, a diferença chega a cerca de 200 m. É uma referência para triagem, não a demarcação oficial.

## Mapa do Brasil (aba 3)

1. Ao calcular as notas, o plugin grava `folhas.geojson` na pasta de saída, com uma folha por carta avaliada.
2. Na aba 3, clique em **Importar GeoJSON**. As cartas entram na folha e na escala delas. Aceita vários arquivos de uma vez.
3. Folha vazia aceita direto. Se a folha já tem dados naquela escala, o plugin mostra os atuais e os novos lado a lado e pergunta se deve substituir.
4. Escolha a escala e o que mostrar: a nota geral ou um conjunto de feições. Passe o mouse para ver as notas da folha; clique para fixá-la no painel.
5. **Exportar GeoJSON compilado** grava um arquivo por escala, com tudo o que já está no mapa. Ele pode ser importado em outro computador.
6. **Exportar HTML interativo** grava uma página só, com as quatro escalas e todos os conjuntos. Abre em qualquer navegador, sem internet, e não leva imagem de satélite nem chave.

O mapa fica guardado no perfil do QGIS, em `aderencia_cartas/mapa_brasil.geojson`, e continua lá quando o QGIS fecha ou o plugin é atualizado.

A cor segue os limites da aba Resultado. Folha sem cor não foi avaliada, o que não quer dizer que esteja em dia. Só entram cartas no enquadramento padrão da escala; as outras aparecem no relatório, mas não no mapa.

Articulação: folhas 1:100.000 e MI da ANA; conferência com 6.634 registros do Mapa Índice Digital do IBGE (5ª edição, 2021); limites das malhas do IBGE. O INOM é calculado e coincidiu com o do IBGE em todos, menos em um produto que junta duas folhas em uma. Onde ANA e IBGE divergem no MI (litoral de Cabo Frio), vale o do IBGE. Duas folhas 1:100.000, com as partes delas nas escalas maiores, e 107 das 559 folhas 1:250.000 aparecem só com o INOM, porque as fontes públicas não confirmam o número. Ilhas oceânicas não têm grade, mas aceitam cartas importadas.

## Limites conhecidos

- **Drenagem que falta na carta passa despercebida.** No teste, nenhum dos 8 cursos apagados foi apontado.
- Rua que falta dentro do bairro é vista só em parte.
- O que está sob mata não aparece: fica "não dá para ver" e sai da conta.
- Os vãos só funcionam quando a carta fecha o terreno com vegetação, água e área edificada. Se mais de metade da folha não tem cobertura, a vegetação que falta não é avaliada, e o relatório avisa.
- Loteamento ralo que a carta mostra casa a casa não conta como área edificada que falta. Se ele adensou, a nota pode ficar alta demais.
- Campo ou cultivo com loteamento ralo por cima pode ser marcado como mudança de tipo e baixar a nota da vegetação de uma carta em dia.
- Conjunto pequeno oscila muito: uma represa de 1 ha na carta e outra igual nova dão 0,50 na hidrografia, mesmo com todos os rios conferindo.
- Uma carta em dia pode receber amarelo em algum conjunto. No teste, uma folha certa teve 0,83 em área edificada e em vegetação.
- Faixa larga em curva suave pode ser tomada por ferrovia. Confira antes de concluir.
- Represa seca pode ser marcada como mudança. Olhe a estação do ano da imagem.
- Se a carta não tem um conjunto, ele não é avaliado e não entra na média. O que só aparece na imagem é listado como "só na imagem".
- Ruas novas só entram se a carta tiver malha de ruas em área edificada para estimar o comprimento.
- A nota depende da imagem: resolução baixa ou imagem velha pioram a resposta.
- Uma carta recente com nota baixa sai marcada como "investigar".

Nomes de camadas tirados dos modelos públicos da DSG (github.com/dsgoficial/modelagens). Licença do plugin: GPL-2.0 ou posterior.
