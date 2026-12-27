# Código

Python puro, sobre a API do QGIS (PyQGIS), sem pacotes externos. Funciona com Qt 5 e Qt 6.

## Módulos

| Arquivo | Papel |
|---|---|
| `plugin.py` | entrada do plugin: menu e botão |
| `dialogo.py` | janela: cartas, imagem, IA e resultado |
| `api.py` | funções para um agente usar o plugin sem cliques |
| `motor.py` | sequência de trabalho: prepara a carta, guarda respostas, calcula e recalcula |
| `leitura.py` | abre GeoPackage, shapefile, pasta ou zip; acha a moldura; recorta e projeta para UTM |
| `classes.py` | tabelas da EDGV reconhecidas e todos os parâmetros da triagem |
| `geometria.py` | junta trechos de linha que seguem em frente nos cruzamentos |
| `quadros.py` | escolhe as feições principais, acha os vãos sem cobertura e desenha as imagens |
| `ia.py` | instruções à IA, formato da resposta e validação |
| `envio.py` | fila de envio à API, com novas tentativas, e o cofre da chave |
| `nota.py` | a fórmula; não depende do QGIS nem da IA |
| `relatorio.py` | relatório HTML, ranking em CSV e cores |

## Fluxo

```mermaid
flowchart LR
    A[Vetores das cartas] --> B[leitura.py]
    B --> C[quadros.py]
    I[Imagem atual] --> C
    C --> D{IA}
    D -->|API| E[respostas]
    D -->|agente| E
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
├── INSTRUCOES.md            só no caminho do agente
└── nome_da_carta/
    ├── tarefa.json          quadros, etiquetas e totais
    ├── carta_lida.gpkg      feições lidas, em UTM
    ├── quadros/             Q01_imagem.jpg, Q01_vetores.jpg, S01_recortes.jpg (ruas), E01_recortes.jpg (edificações)
    ├── respostas/           uma resposta da IA por quadro, em JSON
    ├── INSTRUCOES.md        o que o agente lê
    ├── marcas.gpkg          marcas da IA, editáveis
    └── resultado.json       contas e notas
```

## Testes

Os testes automáticos cobrem a fórmula e a validação das respostas da IA, e não precisam do QGIS:

```
cd aderencia_cartas/testes
python3 -m unittest -v
```

São onze. Entre eles estão o exemplo da documentação e o caso da represa nova que zerava a hidrografia na 0.1.0. A leitura, os quadros e a janela foram testados à mão ([resultados](resultados.md#teste-do-programa)).

## Gerar o zip

```
git archive --format=zip -o aderencia_cartas.zip HEAD aderencia_cartas
```

O comando empacota o último commit; mudanças não commitadas ficam de fora.
