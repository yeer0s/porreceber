# Changelog

Movido do `SKILL.md` em 2026-12-29, para que o skill carregue instruções e não
história. A contagem actual (categorias, portas de recusa, casos dourados,
verificações) vive na secção «Estado» do `SKILL.md`, onde o gate a confere.

## Por publicar — sétima passagem, 2026-12-29

Nenhum prazo, data de termo, estado ou porta de recusa mudou. Há um aviso a mais,
num só caminho, e duas notas novas nesse caminho.

- **Título calado por uma recusa vinda de `factos`.** Essa recusa responde antes de ler
  os eventos, e um título executivo no caso ficava por dizer. Sai agora com ela o
  aviso urgente do art. 303.º, com as datas dos títulos que já existem na data de
  referência. Quando uma das recusas já é sobre o título, o aviso não sai: o texto
  dela já manda procurar advogado com urgência. Neste caminho, um evento de tipo
  desconhecido continua a ser ignorado; um título com data ilegível ou posterior à
  data de referência fica fora do aviso, mas deixa uma nota (ver abaixo).
- **Aviso do título num prazo de caducidade.** Citava o art. 303.º, que é regra da
  prescrição. Num prazo de caducidade (art. 298.º n.º 2) cita agora o art. 333.º: só
  tem de ser invocada se a matéria estiver na disponibilidade das partes (n.º 2); se
  não estiver, o tribunal aprecia-a oficiosamente (n.º 1). O motor não decide qual. O
  texto da prescrição não mudou.
- **Títulos que ficavam de fora em silêncio na recusa por `factos`.** Um título com
  data ilegível deixa uma nota (sem repetir o valor recebido) a dizer que não foi
  considerado e que se confirme a data; um título posterior à data de referência
  deixa a mesma nota que o caminho dos `eventos` já dava. Estado, datas e recusas não
  mudam.
- **Testes:** `recusa-nunca-cala-um-titulo` compara agora o texto inteiro do aviso
  (art. 303.º e art. 333.º) e as notas exactas. Verificação nova
  `aviso-formal-conta-as-recusas-e-limita-a-privacidade`: a contagem por extenso das
  recusas no `AVISO-FORMAL.md` (PT e EN) bate com o motor, e as duas frases «acaba nos
  scripts» / «stops at the scripts» estão lá.
- **Testes:** `recusa-nunca-cala-um-titulo` cobre agora todas as chaves de `factos`. O
  limite «sem `factos`», declarado na sexta passagem, deixou de existir.
- **`AVISO-FORMAL.md`:** são catorze as classes de recusa, não nove. A secção 2 dizia
  que nada é enviado a lado nenhum; isso só vale para os scripts. O que se escreve num
  assistente de IA alojado vai para o fornecedor desse assistente.

Estado: 14 portas de recusa, 39 casos dourados, 47 verificações.

## Por publicar — sexta passagem, 2026-12-29

Nenhum prazo, data de termo, estado, aviso ou porta de recusa mudou. Há duas notas novas.

- **Título anterior ao início de um prazo de prescrição.** A saída trazia só o aviso
  do art. 311.º, mesmo com o prazo decorrido. Uma nota diz agora que se confirmem as
  duas datas, que não se ignore uma execução baseada nesse título, que a prescrição
  tem de ser invocada (art. 303.º) e que se procure advogado com urgência.
- **Título cujo próprio prazo ordinário já passou.** `PRAZO_DECORRIDO` saía sem texto
  urgente. Leva agora uma nota do mesmo género.
- **Testes:** `recusa-nunca-cala-um-titulo` saltava tudo o que não fosse recusa.
  Verifica agora todos os casos com título e sem `factos`, em qualquer estado e nas
  duas ordens do ficheiro. Duas verificações novas fixam o texto, as datas e a
  fronteira das duas notas.

Estado: 14 portas de recusa, 39 casos dourados, 46 verificações.

## Por publicar — quinta passagem, 2026-12-29

Correcções a defeitos das duas passagens anteriores. A aritmética não mudou.

- **Título posterior calado por uma recusa.** As recusas dos arts. 327.º n.º 1 e
  323.º n.º 2 paravam a leitura do caso antes de um título executivo posterior, e a
  primeira dizia que ele não existia. O título decide agora a resposta (recusa
  urgente do art. 303.º). Quando o título é anterior e a recusa é outra, sai com ela
  um aviso urgente. A recusa de um título sobre caducidade diz agora «com urgência»,
  e acompanha a da acção judicial quando o caso tem as duas coisas.
- **Citação posterior ao termo:** a recusa volta a dizer que a prescrição tem de ser
  invocada (art. 303.º).
- **Título anterior ao início de um prazo de caducidade:** deixa de ser recusa. Não
  altera o termo, e uma nota di-lo.
- **Actos do mesmo dia:** a resposta deixou de depender da ordem do ficheiro. O
  título lê-se primeiro.
- **Testes:** ficaram fixadas as duas pontas da janela de 5 dias do art. 279.º al. e),
  o processo pendente de uma citação anterior ao início, e a recusa imediata quando
  há um processo de fim desconhecido.

Estado: 14 portas de recusa, 39 casos dourados, 44 verificações.

## Por publicar — quarta passagem, 2026-12-29

Nenhum prazo, data de termo, estado ou porta de recusa mudou para as entradas que
continuam a ser aceites. Mudam textos, notas e a leitura da entrada.

- **Citação seguida de sentença.** O aviso do art. 327.º n.º 1 («a data de termo
  abaixo assume que o processo já terminou nessa data») ficava na saída depois de a
  sentença passar a contagem para a data dela. Passa a dizer que o título foi
  tratado como o fim do processo. Quando a sentença é posterior ao termo calculado,
  a recusa mantém-se e uma nota diz que o prazo pode nem ter começado a correr.
- **`PRAZO_DECORRIDO` logo a seguir ao termo.** Na segunda-feira seguinte a um termo
  ao domingo, ou no dia seguinte a um feriado, o art. 279.º al. e) pode fazer com
  que o prazo ainda não tenha decorrido. Nos 5 dias seguintes ao termo a saída
  di-lo, e di-lo também de um reconhecimento feito nesses dias. O limite de 5 dias é
  do motor, não da lei. A aritmética não mudou.
- **Reconhecimento tardio em caducidade.** O aviso diz agora que a renúncia (art.
  330.º n.º 1) é questão que o motor não decide.
- **`ja_pagou_algo: true`** deixa nota em todas as categorias de prescrição: não
  entrou no cálculo, e um pagamento pode ser reconhecimento tácito (art. 325.º n.º 2).
- **`nota_critica` e `nota`** de `assets/regimes.json` saem agora com as outras notas
  da categoria — é lá que está «O capital mutuado isolado NAO cabe aqui».
- **`data_inicio` posterior à data de referência** deixa nota.
- **Entrada:** chave repetida no ficheiro, `--caso` com `--categoria` ou
  `--data-inicio`, e `--hoje ""` são erro (exit 2); um ficheiro UTF-8 com BOM, como
  os que o PowerShell 5.1 escreve, passa a ser lido.

Estado: 14 portas de recusa, 31 casos dourados, 41 verificações.

## Por publicar — revisão de 2026-12-29

Terceira passagem de revisão. `ALGORITHM_VERSION` continua em `1.0.0`: a
numeração da versão é decisão de quem publica, e a saída mudou (ver «Formato da
saída», no fim desta entrada).

Os artigos em que estas correcções assentam — Código Civil, arts. 279.º, 302.º,
303.º, 304.º, 311.º, 323.º, 325.º–328.º e 330.º–333.º, e Lei n.º 23/96, art. 10.º
n.os 1–5 — foram confrontados pelo revisor com a versão consolidada do Diário da
República em 2026-12-29 e lêem-se como as capturas em `assets/law/`. A própria
página do DR diz que a consolidação não tem valor legal.

**Seis saídas em que o motor dizia (ou podia dizer) mais do que sabia:**

1. **Processo judicial sem fim conhecido dava `PRAZO_DECORRIDO`.** Depois de uma
   citação ou compromisso arbitral, o motor somava o prazo à data do acto. O art.
   327.º n.º 1 diz que o novo prazo *não começa a correr* enquanto não transitar a
   decisão que ponha termo ao processo. Enquanto a data calculada está no futuro,
   mantém-se o aviso; quando já passou e o caso não tem sentença nem título
   posterior, passou a ser recusa. (Só ficou verdade na quinta passagem: até lá a
   recusa saía também com um título posterior no caso, e negava-o.)
2. **Citação posterior ao termo recebia o aviso de renúncia tácita do art. 302.º**
   — redigido para o reconhecimento, que é acto do devedor — e o estado ficava
   `PRAZO_DECORRIDO`. O art. 323.º n.º 2 dá a prescrição por interrompida cinco
   dias depois de a citação ser *requerida*; o caso só tem a data em que foi
   feita. Passou a ser recusa.
3. **Um título executivo requalificava um prazo de caducidade para 20 anos.** O
   art. 311.º n.º 1 fala do direito «para cuja prescrição» a lei estabelece prazo
   mais curto. Passou a ser recusa.
4. **Um reconhecimento posterior ao termo de um prazo de caducidade era descrito
   como possivelmente impeditivo.** O art. 331.º n.º 1 só dá efeito impeditivo ao
   acto praticado dentro do prazo.
5. **Caducidade a correr recebia o texto da prescrição**: «qualquer
   reconhecimento reinicia a contagem do zero (art. 325.º com art. 326.º n.º 1)» —
   o contrário do art. 328.º — e um aviso de categoria fundado no art. 304.º n.º 2.
   Tem agora texto próprio (arts. 328.º e 331.º).
6. **Um acto interruptivo anterior a `data_inicio` antecipava o termo.** Um
   reconhecimento de 2024 sobre um serviço de 2025 dava o prazo por decorrido em
   2024, sem aviso — a violação directa da direcção do erro declarada. O evento
   fica agora de fora do cálculo, com nota.

**Entrada que era ignorada em silêncio:**

- Chaves desconhecidas no caso (`evento` por `eventos`, `facto` por `factos`) e
  contentores do tipo errado eram deitados fora. Com `evento`, um reconhecimento
  desaparecia e a resposta passava de `PRAZO_A_CORRER` a `PRAZO_DECORRIDO`. Passou
  a ser erro.
- Eventos posteriores à data de referência contavam: um título de Maio dava 20
  anos a quem perguntava por Fevereiro. Ficam de fora, com nota.
- `ja_pagou_algo` era lido e não fazia nada. Com `true` num serviço público
  essencial, o motor avisa agora que a factura paga a menos é o n.º 2 do art. 10.º
  (outra categoria) — e não decide pelo utilizador.
- Erros de entrada na linha de comandos davam um traceback. Dão uma linha em
  stderr e código de saída 2. `_parse_data` deixou de aceitar `datetime` e só
  aceita `AAAA-MM-DD`.

**O que existia e ninguém via:**

- A saída em texto não imprimia `cuidado_com_a_caducidade` nem
  `confirme_a_categoria_antes_de_pagar`. Imprime; e a segunda, que cita o art.
  304.º n.º 2, deixou de existir em saídas de caducidade.
- `exige_confirmacao`, `cuidado`, `nota_condicao`, `ressalva` e `inicio` de
  `assets/regimes.json` saem agora, verbatim, no JSON, no texto e em
  `--categorias` (que passou também a mostrar o rótulo e a alínea).

**Correcção a uma nota sobre a lei:** `assets/law/cc-300-333.md` dizia que o art.
279.º al. e) «só vale para actos a praticar em juízo». O texto capturado diz que
o prazo que termine em domingo ou feriado se transfere para o primeiro dia útil;
a condição «em juízo» respeita só à equiparação das férias judiciais. O motor
continua a **não** aplicar a alínea (a aritmética não mudou), mas declara-o como
ponto cego e junta uma nota quando o termo cai a um domingo. Feriados e férias
judiciais não são verificados.

**Auditoria offline:** passavam `from importlib import …`, `os.execvp`/`execlp`/
`execvpe`/`execlpe`, e qualquer membro proibido atrás de um alias (`import os as
o`) ou de um from-import (`from os import system`). O self-test ganhou sondas
para cada um e deixou de abandonar a sua pasta temporária.

**Documentação que tinha envelhecido:** os banners diziam 26 verificações e 34
artigos; o `SECURITY.md` nomeava um check que já não existia; o comentário do
cron em `gates.yml` prometia detectar alterações à lei, o que nenhum job faz; a
afirmação de privacidade dos READMEs cobria mais do que os scripts.

**Formato da saída** — o que muda para quem a consome:

- chaves novas no JSON: `notas`, `inicio_da_contagem`, `notas_da_categoria` e,
  em caducidade a correr, `confirme_a_categoria`;
- três chaves de recusa novas:
  `processo_judicial_ou_arbitral_sem_decisao_final`,
  `citacao_posterior_ao_termo_calculado`,
  `titulo_executivo_sobre_prazo_de_caducidade`;
- o texto ganhou as secções `SOBRE ESTA CATEGORIA` e `NOTAS`;
- um caso com chaves desconhecidas deixou de produzir resultado.

Estado: 12 categorias, 3 mecanismos, 14 portas de recusa, 31 casos dourados,
39 verificações.

**Limites desta revisão:**

- Nenhuma das correcções foi derivada de uma sentença. Continuam a ser leitura do
  texto legal.
- O caso não tem onde indicar a data em que uma citação foi requerida, nem que um
  processo terminou por desistência, absolvição da instância ou deserção (art.
  327.º n.º 2). Nesses casos o motor recusa onde, com esses factos, poderia
  responder.
- Um compromisso arbitral posterior ao termo continua a receber o aviso do art.
  302.º, cujo texto fala de «reconhecer a dívida». Não foi alterado: o art. 324.º
  não estava entre os artigos confrontados nesta revisão.

## v1.0.0 — 2026-07-27

Versão inicial. Publicada **depois** de uma revisão adversarial que a rejeitou —
o que segue descreve o que essa revisão encontrou, porque a versão que ela
rejeitou parecia tão saudável como esta: 26/26 verificações verdes, crosscheck
1683/1683, seis mutantes mortos, auditoria offline limpa.

**Três defeitos que faziam o motor declarar decorrido um prazo vivo** — exactamente
a saída perigosa contra a qual o projecto foi desenhado:

1. **Acção tempestiva sobre um prazo de caducidade era ignorada.** O motor lia o
   art. 328.º ("não se suspende nem se interrompe") como "nenhum acto produz
   efeito", e nunca mencionava o **impedimento** dos arts. 331.º e 332.º. Um
   consumidor que propôs acção em Janeiro era informado em Julho de que o direito
   do prestador tinha caducado em Maio. Passou a ser recusa fundamentada.
2. **A requalificação do art. 311.º evaporava-se na interrupção seguinte.** Depois
   de um título executivo elevar o prazo a 20 anos, um reconhecimento posterior
   reiniciava o prazo *curto*, porque o cálculo voltava à categoria. O art. 326.º
   n.º 2 manda seguir o prazo primitivo *"salvo o disposto no artigo 311.º"*. A
   saída chegava a imprimir `20 anos (requalificado)` e um termo de 2 anos na
   mesma página — contradizia-se a si própria e nada reparou.
3. **Fronteira invertida.** `hoje >= termo` dava o prazo por decorrido no próprio
   dia do termo. O art. 279.º al. c) diz que termina *"às 24 horas do dia que
   corresponda"*. Pior: o caso dourado `spe-03` afirmava o lado errado, pelo que
   **o gate passou a impor o defeito**. A convenção de contagem que todo o motor
   implementa estava, além disso, fora do corpo legal capturado.

**Mais quatro correcções:** título executivo posterior ao termo recebia o aviso
de renúncia tácita redigido para o *reconhecimento* (agora recusa); saídas de
caducidade citavam os arts. 303.º e 304.º n.º 2, que são regras da *prescrição*;
o compromisso arbitral não recebia o aviso do art. 327.º n.º 1, apesar de o
artigo o nomear expressamente; e faltava a categoria do **art. 310.º al. e)**
(prestações de crédito com juros) — a dívida mais comum nas cartas de cobrança,
que sem categoria própria caía em `ordinário` e rendia 20 anos em vez de 5.

**Duas verificações eram teatro** e foram substituídas: a "direcção do erro" só
lia uma string do JSON (ficou verde durante as três violações acima), e a
verificação de promessas de aconselhamento estava ancorada a fim de linha,
deixando passar qualquer promessa no meio de uma frase.

Estado final dessa versão: 12 categorias, 3 mecanismos, **11 portas de recusa**,
**26 casos dourados**, **28 verificações**.

**Limites honestos desta versão:**

- Nenhum caso dourado vem de uma sentença real. O corpus prova coerência com o
  texto legal, não com a prática dos tribunais.
- A revisão adversarial que produziu esta lista correu numa **só linhagem** de
  modelo — a segunda não arrancou. Um segundo par de olhos independente ainda
  não passou por aqui.
- Se o prazo do art. 10.º n.º 2 da Lei 23/96 é matéria disponível para efeitos do
  art. 331.º n.º 2 é questão contestada. O motor não a decide, e di-lo.
