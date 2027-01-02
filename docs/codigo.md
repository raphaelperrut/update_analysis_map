# Código

Python puro, sobre a API do QGIS (PyQGIS), sem pacotes externos. Funciona com Qt 5 e Qt 6.

## Módulos

| Arquivo | Papel |
|---|---|
| `plugin.py` | entrada do plugin: menu, botão e Processamento |
| `dialogo.py` | janela: cartas, imagem, IA e resultado |
| `processamento.py` | item da Caixa de Ferramentas de Processamento, que abre a janela |
| `api.py` | funções para um agente usar o plugin sem cliques |
| `motor.py` | sequência de trabalho: prepara a carta, guarda respostas, calcula e recalcula |
| `leitura.py` | abre GeoPackage, shapefile, pasta ou zip; acha a moldura; recorta e projeta para UTM |
| `limite.py` | recorta as folhas de fronteira pelo limite do Brasil |
| `classes.py` | tabelas da EDGV reconhecidas e todos os parâmetros da triagem |
| `geometria.py` | junta trechos de linha que seguem em frente nos cruzamentos |
| `quadros.py` | escolhe as feições principais, acha os vãos sem cobertura e desenha as imagens |
| `ia.py` | instruções à IA, formato da resposta e validação |
| `envio.py` | fila de envio à API, com novas tentativas, e o cofre da chave |
| `nota.py` | a fórmula; não depende do QGIS nem da IA |
| `folhas.py` | enquadramento das folhas, MI e INOM, e leitura e gravação do GeoJSON |
| `mapa_brasil.py` | aba do mapa do Brasil |
| `panorama.py` | página interativa do mapa |
| `dados/` | grade das folhas, limite do Brasil e modelo da página |
| `relatorio.py` | relatório HTML, ranking em CSV e cores |

## Fluxo

```mermaid
flowchart LR
    A[Vetores das cartas] --> B[leitura.py]
    B --> C[quadros.py]
    I[Imagem atual] --> C
    C --> D{IA}
    D -->|API| E[respostas]
    D -->|Claude Code ou agente| E
    E --> F[motor.py: mede e desconta]
    F --> G[nota.py]
    G --> H[relatorio.html e ranking.csv]
    F --> M[marcas.gpkg]
    M -->|revisão do operador| G
```

## Pasta de saída

```
saída/
├── relatorio.html
├── ranking.csv
├── folhas.geojson           para a aba do mapa
├── INSTRUCOES.md            só no caminho do Claude Code ou Codex
└── nome_da_carta/
    ├── criada_pelo_plugin.txt  sem ele, o plugin não apaga nada aqui
    ├── tarefa.json          quadros, etiquetas e totais
    ├── carta_lida.gpkg      feições lidas, em UTM
    ├── quadros/             Q01_imagem.jpg, Q01_vetores.jpg, S01_recortes.jpg (ruas), E01_recortes.jpg (edificações)
    ├── respostas/           uma resposta da IA por quadro, em JSON
    ├── INSTRUCOES.md        o que o agente lê
    ├── marcas.gpkg          marcas da IA, editáveis
    └── resultado.json       contas e notas
```

## Testes

Os testes automáticos cobrem a fórmula, a validação das respostas da IA, as folhas, o GeoJSON e o limite do Brasil, e não precisam do QGIS:

```
cd aderencia_cartas/testes
python3 -m unittest -v
```

São 22. Entre eles estão o exemplo da documentação, a represa nova que zerava a hidrografia na 0.1.0 e a cidade nova que não era apontada na 0.2.0. A leitura, os quadros e a janela foram testados à mão ([resultados](resultados.md#teste-do-programa)).

## Grade das folhas

`ferramentas/gera_grade_brasil.py` gera `aderencia_cartas/dados/grade_brasil.json` a partir de dados públicos da ANA e do IBGE. Só é preciso rodar de novo se a articulação mudar. As fontes e o uso estão no começo do arquivo. Precisa do GDAL.

`aderencia_cartas/dados/limite_brasil.json` é o trecho terrestre do contorno do país em `BR_Pais_2025`, da Malha Municipal Digital 2025 do IBGE, da foz do arroio Chuí à foz do Oiapoque, simplificado a 5 m. Os valores são inteiros em 0,00001 grau: o primeiro ponto e depois as diferenças.

## Publicar uma versão

O zip para instalar fica só na página de [Releases](https://github.com/raphaelperrut/update_analysis_map/releases), nunca dentro do repositório.

1. Atualize `version` em `aderencia_cartas/metadata.txt` e o [histórico](../CHANGELOG.md), e leve para o `main`.
2. Gere o zip a partir do `main`, com o número da versão no nome:

   ```
   git archive --format=zip -o aderencia_cartas_X.Y.Z.zip HEAD aderencia_cartas
   ```

   O comando empacota o último commit; mudanças não commitadas ficam de fora.
3. Crie a release com a tag `vX.Y.Z` sobre o `main`, anexe o zip e marque-a como a mais recente (*latest*). Não a marque como *pre-release*, porque o link do README ignora essas.
