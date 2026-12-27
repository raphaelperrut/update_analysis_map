# Resultados dos testes

Versão 0.1.0, 27/12/2026. Prova de conceito com o Google Satélite, imagem de data desconhecida. Nenhuma imagem do Google está neste repositório.

## Notas

| Carta | Nota | Vias | Hidrografia | Área edificada | Edificação | Vegetação |
|---|---|---|---|---|---|---|
| Barreiras (MI 1891), 1:100.000, 1978 | **0,38** | 0,28 | 0,88 | 0,00 | 0,35 | não há na carta |
| Palmas (MI 1644-1), 1:50.000, 2025, com erros plantados | **0,96** | 0,89 | 0,99 | 1,00 | 0,97 | 0,98 |

Nenhuma das duas tem ferrovia.

### Barreiras: leia com cuidado

- **Área edificada 0,00** é efeito da regra. As manchas urbanas de 1978 têm menos de 25 mm² na carta e não contam como existentes, enquanto a imagem mostra 1.944 ha novos. Houve crescimento, mas o zero vem do [problema 1](limites.md#problemas-graves-da-010). Sem esse conjunto, a média da carta seria 0,50, e não 0,38.
- **Vias 0,28** pode misturar mudança real com estrada que não se vê a 10 m por pixel, o [problema 2](limites.md#problemas-graves-da-010). Nenhuma estrada foi marcada como "não dá para ver". Uma revisão posterior, com zoom maior, de 18 pontos de estrada marcados "não existe" achou a estrada bem visível em 3 e um traço fraco em outros 4. Ou seja, parte das marcas estava errada e a nota saiu baixa demais. O teste está sendo refeito com 5,1 m por pixel.
- Os 520,6 km de **estradas novas** não foram verificados. No mapa são sobretudo linhas retas entre lavouras: podem ser estradas, divisas ou aceiros.
- **Hidrografia 0,88**: os rios continuam no lugar; o que mudou foram represas e reservatórios novos (91 ha).
- **Edificação** vem de uma amostra de 96 das 291.

### Palmas

- Vias deu 0,89 por causa das estradas erradas plantadas. Sem as feições plantadas, a proporção que confere fica entre 0,96 e 1,00 em todos os componentes, sem contar feições novas.
- **Edificação** vem de uma amostra de 96 das 3.365.

## A IA percebe erros?

Um programa sorteou e plantou 21 erros em Palmas. As respostas foram dadas sem abrir o gabarito.

| Erro plantado | Plantados | Percebidos | Observação |
|---|---|---|---|
| Massa d'água inventada | 3 | 3 | |
| Vegetação com tipo trocado | 8 | 5 | as 3 que faltaram não foram mostradas à IA: não estavam entre as 10 maiores do quadro |
| Estrada fora do lugar | 5 | 4 | a quinta foi vista, mas marcada na etiqueta de uma estrada vizinha |
| Estrada apagada da carta | 5 | 2, em parte | cerca de 40% do comprimento; as outras 3 passam em boa parte sob mata ou são trilhas estreitas |

**Resumo: 12 de 21 percebidos por inteiro, 2 em parte, 7 não.** O ponto fraco é a estrada que falta na carta. Como ela passa despercebida, N tende a sair baixo e a nota de vias, **mais alta do que deveria**.

Fora dos erros plantados, 13 feições foram marcadas como diferentes: 8 pedaços de estrada, 2 de vegetação e 3 edificações. Não se verificou em campo se são erros reais da carta ou da IA.

## Mudanças feitas depois de ver o resultado

1. As etiquetas das linhas passaram a ficar longe das linhas vizinhas.
2. Ruas e estradas passaram a ter notas separadas: os 1.023 km de ruas escondiam os erros nos 462 km de estradas. A nota de vias de Palmas foi de 0,97 para 0,89. **É um ajuste posterior ao resultado.**
3. A palavra "antiga" saiu da instrução dada à IA.

A primeira e a terceira mudança não foram testadas de novo com a IA.

## O que o teste não prova

- Quem respondeu como IA foi o Claude, pelo caminho do agente conectado, **sabendo a idade das duas cartas e que Palmas tinha erros plantados**. Isso pode ter influenciado as respostas. A API de verdade ainda não foi usada.
- São só duas cartas. Os limites 0,75 e 0,90 não estão calibrados.

O teste mostra que o programa roda e que a conta funciona. **Não mostra que a nota separa cartas antigas de recentes.**

## Tempo e custo

| Etapa | Valor | Como foi obtido |
|---|---|---|
| Preparar os quadros de uma carta | 6 a 30 s | medido em quatro cartas |
| Perguntas por carta | 22, com 38 imagens, se houver muitas edificações | contado |
| Custo por carta, Claude Opus 5.6 | cerca de US$ 2 | **estimado**, supondo 3 mil tokens por resposta |
| Custo por carta, Claude Sonnet 5.6 | cerca de US$ 1 | **estimado**, mesma suposição |
| Tempo da IA por carta | não medido | depende da API |

## Teste do programa

A janela foi percorrida do começo ao fim no QGIS 3.34.4 (Qt 5) e no 4.4.1 (Qt 6), em Linux, com um recorte 1:25.000 da região de Seropédica (RJ) feito da base BC25_RJ do IBGE (EDGV 2.1.3), imagem CBERS-4A de 2 m e um servidor que imita a API. Foram exercitados: chave errada, limite de envio, resposta cortada, resposta lenta, cancelamento, revisão de marca e recálculo. Tudo passou.

Falta testar no Windows, com um WMS real e com um zip EDGV 3.0 Topo saído da produção.

## Origem dos dados

- **Barreiras**, folha SD.23-V-B-III: IBGE, conversão digital da carta da SUDENE, 1ª edição, 1978. Nomes de camadas convertidos para a EDGV 2.1.3 para o teste.
- **Palmas**, MI 1644-1: generalização de folhas 1:25.000 da DSG com imagem de 07/2025, licença CC-BY-SA 4.0. Os vetores usados contêm erros plantados e não são distribuídos.
