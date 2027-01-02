# Limites conhecidos

## Limites do método

- **Drenagem que falta na carta passa despercebida.** No teste, nenhum dos 8 cursos apagados foi apontado.
- **Rua que falta dentro do bairro é vista só em parte.** Nos dois casos, a nota tende a ficar alta demais.
- O que está sob mata não aparece: fica "não dá para ver" e sai da conta.
- Cartas certas não chegam a 1: a IA também aponta diferenças onde nada foi plantado. Nos testes elas ficaram entre 0,92 e 0,98.
- A vegetação que falta só é avaliada quando a carta fecha o terreno com vegetação, água e área edificada. Se mais de metade da folha não tem cobertura, o relatório avisa.
- Loteamento ralo que a carta mostra casa a casa não conta como área edificada que falta. Se ele adensou, a nota pode ficar alta demais.
- Campo ou cultivo com loteamento ralo por cima pode ser marcado como mudança de tipo e baixar a nota de uma carta em dia.
- Uma carta em dia pode receber amarelo em algum conjunto. Aconteceu com área edificada e vegetação, 0,83 cada, em uma das três folhas de teste.
- Conjunto pequeno oscila muito. Uma represa de 1 ha na carta e outra igual nova dão hidrografia 0,50, mesmo com todos os rios conferindo.
- A IA pode dizer que não existe uma estrada que só está pouco visível.
- Faixa larga em curva suave pode ser tomada por ferrovia. Confira antes de concluir.
- A nota depende das perguntas feitas à IA: só compare cartas avaliadas com a mesma versão do plugin.
- Na fronteira, a divisa do IBGE pode diferir do rio atual em até cerca de 200 m, medidos em um trecho do Guaporé. Confira as marcas perto dela.
- **Calcular notas** sozinho não aplica o recorte a folha de fronteira preparada antes da 0.3.4: clique primeiro em *Preparar quadros* ou *Avaliar cartas*.
- Represa seca pode ser marcada como mudança. Olhe a estação do ano da imagem.
- Se a carta não tem um conjunto, ele não entra na média. **A nota não mede essa falta**: olhe o sinal ▲ e a coluna "o que fazer".
- Ruas novas só entram se a carta tiver malha de ruas em área edificada para estimar o comprimento.
- A nota depende da imagem: resolução baixa ou imagem velha pioram a resposta.
- Os limites 0,75 e 0,90 são provisórios, sem calibração.
- Não foi medido quanto a nota varia quando a mesma carta é avaliada duas vezes.
- A nota não é convertida em anos até a próxima atualização.

## Ainda não testado

- Avaliação completa no Windows
- API da Anthropic de verdade (só um servidor que a imita)
- WMS real
- Zip EDGV 3.0 Topo saído da produção
- Codex
- Agente ligado ao QGIS por MCP, do começo ao fim
- Cartas de outras regiões, produções e imagens
- Carta antiga com gabarito: a única avaliada, de 1978, não tem nota certa conhecida
