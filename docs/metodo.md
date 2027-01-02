# Método

A IA não dá nota. Ela responde perguntas fechadas sobre cada feição, e o plugin faz a conta em [`nota.py`](../aderencia_cartas/nota.py), que só tem aritmética.

## O que a IA responde

Cada folha é dividida em quadros: 4 × 4 até 1:50.000 e 8 × 8 em 1:100.000. De cada quadro a IA recebe duas imagens do mesmo lugar: uma limpa e outra com os vetores. As feições principais levam etiqueta; o resto da carta aparece fino, para ela saber o que já está lá.

| Pergunta | Opções |
|---|---|
| Cada feição com etiqueta ainda bate com a imagem? | confere, mudou em parte, mudou de tipo, não existe, não dá para ver |
| Recortes ampliados ao longo das ruas: as linhas caem nas ruas? | as mesmas, menos mudou de tipo |
| Recortes ampliados das edificações: há construção no lugar? | confere, não existe, não dá para ver |
| Vãos, pedaços da folha sem nenhuma cobertura na carta, achados pelo plugin: o que há ali? | nada a representar, vegetação ou cultivo, água, ou só uma parte |
| Faltas: em qual das 36 células do quadro (A1 a F6) há algo que a carta não tem? | estrada, ferrovia, drenagem, ruas, água, área edificada, edificação |

**Ela não desenha, não dá coordenadas e não extrai nada.** Quanto vale cada marca:

| Marca | Quanto confere |
|---|---|
| confere | 100% |
| mudou em parte | 25, 50 ou 75% |
| mudou de tipo, não existe | 0% |
| não dá para ver | fica fora da conta |

![Recortes ampliados de rua da folha MI 1644-1, com as ruas da carta em amarelo](figuras/S01_recortes.jpg)

*Recortes de rua que a IA confere.*

As instruções completas estão em [`ia.py`](../aderencia_cartas/ia.py).

## A fórmula

Para cada componente:

- **T**: tamanho das feições principais na carta (metros, m² ou quantidade)
- **V**: parte de T conferida e visível
- **X**: parte de T conferida que não deu para ver
- **C**: tamanho que confere, dentro de V
- **N**: tamanho do que é novo na imagem e falta na carta

```
p    = C / V                  proporção que confere
T'   = T × V / (V + X)        tamanho da carta que dá para avaliar
nota = p × T' / (T' + N)
```

Quando tudo foi conferido e visto, vira **nota = C / (T + N)**: o que coincide dividido por tudo o que existe na carta ou na imagem.

**Exemplo.** A carta tem 100 km de estrada: 60 km conferem, 20 km conferem pela metade e 20 km não existem mais. A imagem mostra 40 km novos. C = 60 + 10 = 70, e a nota é 70 / (100 + 40) = **0,50**. Este exemplo é um dos testes automáticos.

É a mesma ideia do índice de Jaccard, a interseção sobre a união (IoU), e da medida *quality* usada para avaliar extração de estradas, TP / (TP + FP + FN).

Quando a carta não tem nenhuma feição principal de um componente (T = 0) e a imagem mostra uma nova, não há aderência a medir: o componente sai como "só na imagem", sem nota, e fica fora da média. O relatório lista o que surgiu.

## Quando falta um conjunto inteiro

A nota não mede essa falta. Para uma cidade nova não passar despercebida, a carta ganha o sinal ▲ e sobe para o primeiro grupo do ranking, seja qual for a nota, quando o que surgiu tem pelo menos:

| O que surgiu | Tamanho na escala da carta | Em 1:50.000 | Em 1:100.000 |
|---|---|---|---|
| Estrada, ferrovia, drenagem | 100 mm | 5 km | 10 km |
| Massa d'água | 160 mm² | 40 ha | 160 ha |
| Área edificada | 250 mm² | 62 ha | 250 ha |
| Vegetação | 400 mm² | 100 ha | 400 ha |
| Edificação | 10 construções | 10 | 10 |

Esses tamanhos também são provisórios.

## Folhas de fronteira

A conferência é feita só dentro do Brasil. Em folha cortada pela divisa com outro país:

- **Imagem:** o lado de fora aparece em cinza para a IA. Quadro todo fora do Brasil não é perguntado.
- **Feições da carta:** são cortadas na divisa, com uma folga de 2 mm na escala da carta e no mínimo 100 m. São 100 m em 1:50.000 e 200 m em 1:100.000. Rio desenhado como linha fica inteiro quando pelo menos metade dele está dentro do Brasil ou nessa folga.
- **O que falta na carta:** em célula partida pela divisa, conta só na proporção que está no Brasil.
- **Aviso:** o relatório diz quanto da folha entrou na conferência. Folha toda fora do Brasil é recusada.

Só a divisa terrestre recorta. No litoral nada muda, e folha toda no Brasil passa sem nenhum efeito.

O limite é o da Malha Municipal Digital 2025 do IBGE (`BR_Pais_2025`), trecho terrestre, simplificado a 5 m. Comparado com imagem atual em oito pontos da fronteira, acompanha o rio ou a rua da divisa. Onde o rio mudou de curso, como em um trecho do Guaporé, a diferença chega a cerca de 200 m. **É uma referência para triagem, não a demarcação oficial.**

## Como a falta vira tamanho (N)

| Falta | Quanto soma em N |
|---|---|
| Estrada, ferrovia, drenagem | o lado da célula, uma vez por célula |
| Água, área edificada | a parte da célula informada (10, 25, 50, 75 ou 100%), menos o que a carta já tem ali |
| Área edificada onde a carta já mostra as casas uma a uma | desconta 2 mm em volta de cada edificação da carta |
| Ruas | a parte da célula vezes os metros de rua por m² de área edificada, medidos na própria carta |
| Edificação | o número de construções |
| Vegetação (vãos) | a área do vão que não confere |

É uma medida grossa, própria para triagem. A célula tem perto de 580 m em 1:25.000 e de 1,2 km em 1:50.000.

## Do componente à carta

| Conjunto | Componentes | Nota do conjunto |
|---|---|---|
| Vias de deslocamento | estradas; ruas | a menor das duas |
| Hidrografia | drenagem; massa d'água | a menor das duas |
| Ferrovia, área edificada, edificação, vegetação | um só | a do componente |

A nota da carta é a média simples das notas dos conjuntos avaliados. A idade da carta não entra na conta.

## O que entra na conta

Tamanhos em milímetros na escala da carta (1 mm = 25 m em 1:25.000, 50 m em 1:50.000 e 100 m em 1:100.000):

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

Quando há mais feições que o máximo, valem as maiores do quadro, e a proporção que confere é estendida ao resto. **Ruas e edificações são conferidas por amostra**, a distâncias iguais. A coluna "Conferido" do relatório diz quanto foi olhado.

Esses valores ficam em [`classes.py`](../aderencia_cartas/classes.py).

## Resolução que a IA vê

Cada imagem de quadro tem 1.512 pixels de lado, seja qual for a resolução da imagem original:

| Escala | Metros por pixel, cerca de |
|---|---|
| 1:25.000 | 2,6 |
| 1:50.000 | 5,2 |
| 1:100.000 | 5,2 |

Em 1:250.000 a resolução é pior. O relatório informa o valor de cada carta e avisa quando passa de 6 m. Os recortes de rua e de edificação são bem mais ampliados.

## Referências

- Jaccard, P. (1912). The distribution of the flora in the alpine zone. *New Phytologist*, 11(2), 37-50. <https://doi.org/10.1111/j.1469-8137.1912.tb05611.x>
- Heipke, C.; Mayer, H.; Wiedemann, C.; Jamet, O. (1997). Evaluation of Automatic Road Extraction. [PDF](https://www.unibw.de/visual-computing/publikationen-vortraege/publikationen-1/pdf-dateien-publikationen/isprs-1997-xxxii-part3-4w2.pdf/@@download/file/ISPRS-1997-XXXII-part3-4W2.pdf)
- Nomes de camadas: modelos públicos da DSG, <https://github.com/dsgoficial/modelagens>
