# Aderência de Cartas

Plugin do QGIS que compara os vetores de uma ou mais cartas topográficas com uma imagem atual e diz **quais cartas, e quais conjuntos de feições de cada uma, precisam ser atualizados**.

A nota vai de 0 a 1: **1 é carta em dia, 0 é nada mais coincide**.

> **Versão 0.1.0, experimental.** Teste a instalação e a janela, mas ainda não use a nota para decidir o que atualizar. Há [dois problemas graves conhecidos](docs/limites.md#problemas-graves-da-010), em correção.

## O que ele faz

1. Você inclui as cartas (EDGV 3.0, 3.0 Topo, 3.0 Orto ou 2.1.3): arquivos soltos ou uma pasta com vários zips.
2. Escolhe a imagem atual: arquivo local, WMS/XYZ ou camada já aberta no QGIS.
3. O plugin divide cada folha em quadros e desenha os vetores sobre a imagem.
4. Uma IA olha cada quadro e marca, feição a feição, se confere, mudou, sumiu ou se surgiu algo novo. **Ela não dá nota.**
5. O plugin mede o que foi marcado, calcula a nota de cada conjunto e ordena as cartas, da que mais precisa de atualização para a que menos precisa.

São avaliados seis conjuntos: vias de deslocamento, ferrovia, hidrografia, área edificada, edificação e vegetação. É uma triagem: só entram as feições principais, e nada é extraído para uso na carta.

| Nota | Cor | O que fazer |
|---|---|---|
| 0,90 a 1 | verde | em dia |
| 0,75 a 0,90 | amarelo | olhar com calma |
| 0 a 0,75 | vermelho | atualizar |
| sem nota | cinza | não deu para avaliar |

Os limites são provisórios: não foram calibrados e podem ser mudados na janela.

## A fórmula, em uma linha

```
nota = o que ainda confere ÷ (o que está na carta + o que é novo na imagem)
```

Linhas são medidas em metros, áreas em metros quadrados e edificações por quantidade. O caso com partes não visíveis, um exemplo resolvido e as referências estão em [docs/metodo.md](docs/metodo.md).

## Instalar

O QGIS precisa de um zip que contenha a pasta `aderencia_cartas`. Para gerá-lo a partir deste repositório:

```
git clone https://github.com/raphaelperrut/update_analysis_map.git
cd update_analysis_map
git archive --format=zip -o aderencia_cartas.zip HEAD aderencia_cartas
```

No QGIS, vá em **Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP**. O passo a passo está em [docs/instalacao-e-uso.md](docs/instalacao-e-uso.md).

## O que já foi testado

| Carta | Nota | Vias | Hidrografia | Área edificada | Edificação | Vegetação |
|---|---|---|---|---|---|---|
| Barreiras (BA), 1978, 1:100.000 | 0,38 | 0,28 | 0,88 | 0,00 | 0,35 | não há na carta |
| Palmas (TO), 2025, 1:50.000, com erros plantados | 0,96 | 0,89 | 0,99 | 1,00 | 0,97 | 0,98 |

**Isto ainda não prova que a nota separa carta antiga de carta recente.** São duas cartas, quem fez o papel da IA sabia a idade delas, e os problemas da 0.1.0 afetam a nota de Barreiras. De 21 erros plantados em Palmas, 12 foram percebidos por inteiro, 2 em parte e 7 não. Detalhes em [docs/resultados.md](docs/resultados.md).

Falta testar no Windows, com a API de verdade, com um WMS real e dar nota a uma carta 1:25.000.

## Antes de usar com dados não públicos

No caminho da API, os recortes da imagem com os vetores **saem do seu computador**. Leia [docs/dados-e-privacidade.md](docs/dados-e-privacidade.md).

## Documentação

| Documento | Conteúdo |
|---|---|
| [Instalação e uso](docs/instalacao-e-uso.md) | da instalação ao relatório, com revisão das marcas |
| [Método](docs/metodo.md) | fórmula, exemplo, o que entra na conta e referências |
| [Resultados dos testes](docs/resultados.md) | notas, erros plantados, tempo, custo e ressalvas |
| [Limites conhecidos](docs/limites.md) | problemas da versão atual e limites do método |
| [Dados e privacidade](docs/dados-e-privacidade.md) | o que é enviado, para onde, e onde fica a chave |
| [Código](docs/codigo.md) | módulos, arquivos gerados e testes |
| [Histórico de versões](CHANGELOG.md) | o que mudou em cada versão |

## Licença

O repositório está sob a [GPL-3.0](LICENSE). O código do plugin declara GPL-2.0 ou posterior, compatível com ela ([aderencia_cartas/LICENSE](aderencia_cartas/LICENSE)).

Nenhuma carta e nenhuma imagem de teste em formato original é distribuída aqui.
