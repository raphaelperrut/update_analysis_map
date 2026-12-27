# Histórico de versões

## 0.1.0 (27/12/2026)

Primeira versão, experimental.

- Lê cartas em GeoPackage, shapefile ou zip, na EDGV 3.0 (Topo e Orto) e 2.1.3, uma a uma ou em lote.
- Aceita como imagem uma camada do QGIS, um arquivo local ou um WMS/XYZ.
- Confere os quadros pela API da Anthropic ou por um agente já conectado ao computador.
- Calcula a nota por conjunto de feições e por carta, e gera `relatorio.html` e `ranking.csv`.
- Permite corrigir as marcas da IA no mapa e recalcular.

Problemas graves conhecidos, em [docs/limites.md](docs/limites.md#problemas-graves-da-010):

- uma feição nova pequena pode levar um conjunto inteiro a nota 0;
- em 1:100.000 a IA vê a imagem com cerca de 10 m por pixel, pouco para estrada de terra.
