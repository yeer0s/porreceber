---
name: porreceber
description: Use when a Portuguese consumer receives a demand for an old debt — a utility bill from years ago, a debt-collector letter, a "regularize a sua situação" SMS — and needs to know whether the limitation period (prescrição) or forfeiture period (caducidade) has run, which article governs, and what would destroy their own defence. The bundled scripts make no network calls.
license: MIT
---

# porreceber — prescrição e caducidade de dívidas em Portugal

> **Isto não é aconselhamento jurídico.** É uma ferramenta de apoio à decisão.
> Os factos, as datas e a decisão são de quem os introduz. Leia o `AVISO-FORMAL.md`.

## O problema que resolve

Chega uma carta a exigir 340 € de uma factura de água de 2021. A pergunta do
utente é simples — *ainda tenho de pagar isto?* — e a resposta real quase nunca
é a que ele espera:

- O prazo **não extingue** a dívida. Cria uma **faculdade de recusar** (art. 304.º n.º 1).
- O tribunal **não pode** conhecer da prescrição sozinho. Tem de ser **invocada** (art. 303.º).
- Quem paga uma dívida prescrita **não reavê o dinheiro** — nem que ignorasse a
  prescrição (art. 304.º n.º 2). Um "pagamento por conta para resolver isto"
  pode custar a defesa inteira.
- Nas prescrições **presuntivas**, a lei presume que a dívida **foi paga**
  (art. 312.º). Quem alegar em juízo que *nunca pagou* confessa a dívida
  (art. 314.º) e destrói a própria defesa. É contra-intuitivo e é onde as
  pessoas se enganam sozinhas.

## Como usar (instruções para o agente)

### 1. Corra a partir da pasta do skill

Todos os comandos abaixo são relativos à pasta onde está este `SKILL.md`. Mude
para ela primeiro; não copie os scripts para outro sítio (precisam de `assets/`).

```bash
python scripts/prescricao.py --categorias   # regimes modelados, e o que cada um exige
python scripts/prescricao.py --recusas      # o que se recusa a analisar, e porquê
python scripts/prescricao.py --caso caso.json --json
python scripts/prescricao.py --categoria servico_publico_essencial --data-inicio 2025-01-15
```

A forma curta (`--categoria` e `--data-inicio`) só serve para casos **sem**
eventos e **sem** factos de recusa. Havendo qualquer um deles, escreva um
ficheiro e use `--caso`. `--hoje AAAA-MM-DD` fixa a data de referência (por
omissão, o dia de hoje).

### 2. Pergunte antes de calcular

O motor não adivinha factos e não verifica a categoria. Não corra nada antes de
ter resposta a estas perguntas — e não as responda pelo utente:

1. **Que dívida é?** Mostre a saída de `--categorias` e escolha com o utente. Cada
   categoria traz um rótulo, o artigo, e as condições de `assets/regimes.json`
   (`exige_confirmacao`, `cuidado`, `nota_condicao`, `ressalva`, `nota_critica`,
   `nota`). Se nenhuma servir claramente, diga-o: `ordinario` (20 anos) não é a resposta por omissão
   para uma dívida que não se percebeu.
2. **Num serviço público essencial (água, luz, gás, comunicações…): não pagou a
   factura, ou pagou menos do que o consumo e exigem-lhe a diferença?** São dois
   prazos diferentes do art. 10.º da Lei 23/96: o n.º 1
   (`servico_publico_essencial`, prescrição, conta da prestação do serviço) e o
   n.º 2 (`servico_publico_essencial_diferenca`, caducidade, conta do pagamento).
   Registe a resposta em `ja_pagou_algo`.
3. **Qual é a data de início?** O que essa data tem de ser depende da categoria e
   vem na linha `inicio` de `--categorias`: `prestacao_do_servico`,
   `pagamento_inferior` ou `exigibilidade`. A data da carta de cobrança **não** é
   nenhuma delas.
4. **Depois dessa data aconteceu alguma destas coisas, e em que dia?** São os
   quatro tipos de evento que o motor conhece (tabela abaixo). Uma data
   aproximada dá um resultado aproximado: diga-o ao utente. Pergunte também por
   pagamentos por conta e acordos de pagamento: `ja_pagou_algo` **não** mexe no
   termo. Se o pagamento foi ou não um reconhecimento (art. 325.º n.º 2) é questão
   que o motor não decide; não a decida pelo utente.
5. **Verifica-se algum dos factos de recusa?** Percorra a tabela de «O que se
   recusa a fazer». Um facto verdadeiro que não seja declarado produz um prazo
   que a lei não dá.

### 3. O ficheiro do `--caso`

Um objecto JSON com **estas chaves e mais nenhuma**:

| Chave | Obrigatória | Valor |
|---|---|---|
| `categoria` | sim | uma chave de `--categorias` |
| `data_inicio` | sim | `"AAAA-MM-DD"` |
| `eventos` | não | lista de objectos `{"tipo": …, "data": "AAAA-MM-DD"}` — só as chaves `tipo` e `data` |
| `factos` | não | objecto `{chave_de_recusa: true \| false}` |
| `ja_pagou_algo` | não | `true` ou `false` |

Tipos de evento (`tipo`), tal como estão em `assets/regimes.json`:

| `tipo` | O que é | Artigo |
|---|---|---|
| `reconhecimento` | o devedor reconheceu o direito perante o credor | 325.º |
| `citacao_ou_notificacao` | citação ou notificação judicial | 323.º |
| `compromisso_arbitral` | compromisso arbitral | 324.º |
| `titulo_executivo_superveniente` | sentença transitada em julgado ou outro título executivo | 311.º |

Exemplo **sintético** (não é um caso real):

```json
{
  "categoria": "servico_publico_essencial",
  "data_inicio": "2025-01-15",
  "ja_pagou_algo": false,
  "eventos": [
    {"tipo": "reconhecimento", "data": "2025-03-10"}
  ],
  "factos": {
    "alta_tensao": false,
    "devedor_falecido_ou_heranca": false
  }
}
```

```bash
python scripts/prescricao.py --caso caso.json --hoje 2025-08-01 --json
```

Resultado esperado: `PRAZO_A_CORRER`, início efectivo 2025-03-10, termo
2025-09-10 — o reconhecimento reiniciou os seis meses.

**Erros de entrada.** Uma chave desconhecida (`evento` em vez de `eventos`), um
contentor do tipo errado, uma data que não seja `AAAA-MM-DD`, uma categoria, um
tipo de evento ou um facto que não exista, a mesma chave duas vezes no ficheiro,
ou `--caso` junto com `--categoria`/`--data-inicio`: o motor escreve **uma linha em
stderr e sai com código 2**. Corrija o ficheiro e volte a correr. Nunca
apresente ao utente um resultado obtido depois de retirar o que deu erro.

**O que o motor faz sozinho aos eventos**, e diz em `notas`:

- um evento com data **posterior** à data de referência fica de fora do cálculo;
- um acto interruptivo com data **anterior** a `data_inicio` não altera o termo
  (nunca o antecipa) — confirme as datas com o utente;
- num prazo de caducidade, um título executivo **anterior** a `data_inicio` também
  não altera o termo.

Eventos do mesmo dia dão a mesma resposta em qualquer ordem do ficheiro.

### 4. Transmita a saída inteira

A saída não é só uma data. Ao responder ao utente, transmita **tudo** o que
vier nestes campos, sem resumir os avisos até desaparecerem:

- `estado` — `PRAZO_A_CORRER`, `PRAZO_DECORRIDO` ou `RECUSA`;
- `recusas` — o facto, o porquê e o artigo de **cada** recusa. Uma recusa é a
  resposta, não um erro: não tente contorná-la mudando o caso;
- `avisos` — todos, cada um com o seu artigo;
- `notas` — o que o motor deixou de fora ou não aplicou (eventos futuros,
  eventos anteriores ao início, `ja_pagou_algo`, `data_inicio` futura, termo que
  cai a um domingo). Uma nota do art. 279.º al. e) ao lado de `PRAZO_DECORRIDO`
  quer dizer que o prazo pode ainda não ter decorrido: diga as duas coisas juntas;
- `inicio_da_contagem` e `notas_da_categoria` — o que a data de início tem de
  ser e as condições da categoria escolhida;
- `o_que_isto_significa` e, quando existirem,
  `armadilha_prescricao_presuntiva`, `antes_de_pagar_seja_o_que_for`,
  `cuidado_com_a_caducidade`, `confirme_a_categoria_antes_de_pagar`,
  `confirme_a_categoria`;
- `nao_e_aconselhamento_juridico`.

A saída em texto (sem `--json`) traz as mesmas frases; o gate verifica-o.

Nunca diga que a dívida «está extinta», «já não deve» ou «não tem de pagar»: o
motor não o diz, e a lei também não (arts. 303.º e 304.º).

### 5. Diga ao utente onde ficam os dados dele

Os scripts não fazem chamadas de rede. **A conversa consigo não é os scripts**:
se este skill estiver a correr num assistente alojado, o que o utente escrever
vai para o fornecedor desse assistente. Não lhe prometa o contrário.

## A distinção que quase todas as ferramentas erram

A Lei 23/96 art. 10.º **não é um prazo de seis meses**. São três mecanismos:

| N.º | Mecanismo | Interrompe? |
|---|---|---|
| n.º 1 | **prescrição** do preço do serviço | sim — art. 323.º, 325.º |
| n.º 2 | **caducidade** da diferença após pagamento a menos | **não** — art. 328.º |
| n.º 4 | prazo para propor acção/injunção | prazo processual autónomo |

Um reconhecimento de dívida reinicia o n.º 1 do zero e **não o interrompe** no n.º 2.
Colapsar os dois num único "seis meses" produz respostas erradas nos dois
sentidos. O caso dourado `cad-01` existe só para isso.

**Mas o art. 328.º não é o fim da história**, e a primeira versão deste motor
errou aqui. O art. 328.º proíbe **suspensão e interrupção** — não proíbe o
**impedimento**, que é um terceiro mecanismo:

- **art. 331.º n.º 1** — impede a caducidade a prática, dentro do prazo, do acto
  a que a lei atribua efeito impeditivo;
- **art. 331.º n.º 2** — e também o reconhecimento, quando o prazo respeita a
  direito disponível;
- **art. 332.º n.º 1** — acção tempestivamente proposta convoca o art. 327.º n.º 3.

Por isso o motor **recusa** analisar acções judiciais e títulos executivos sobre
prazos de caducidade, e o aviso do reconhecimento feito dentro do prazo diz que
a questão está em aberto em vez de a fechar. Um prazo de caducidade ainda a
correr recebe o texto da caducidade (arts. 328.º e 331.º), nunca o da prescrição.

## O que se recusa a fazer

O motor **recusa** casos que não consegue modelar, e cada recusa cita o artigo
que a obriga. Isto é a funcionalidade, não uma limitação. A primeira coluna é a
chave a usar em `factos`; as cinco últimas também são accionadas pelo próprio
motor a partir dos `eventos`.

| Chave em `factos` | Facto | Porquê | Artigo |
|---|---|---|---|
| `alta_tensao` | alta tensão | excluída do regime | Lei 23/96 art. 10.º n.º 5 |
| `devedor_falecido_ou_heranca` | herança / devedor falecido | não se completa antes de 6 meses após haver quem represente | 322.º |
| `fiador_ou_garantia_prestada` | fiador ou garantia prestada | regime fora dos arts. 300.º–333.º | 304.º n.º 2 |
| `divida_solidaria` | dívida solidária | propagação rege-se pelos arts. 512.º e ss. | — |
| `divida_assumida_por_terceiro` | dívida assumida por terceiro | a assunção pode ser reconhecimento interruptivo | 308.º n.º 2 |
| `relacao_do_artigo_318` | relação do art. 318.º | a prescrição **não começa nem corre** | 318.º |
| `incapaz_menor_ou_maior_acompanhado` | menor / maior acompanhado | não é pausa: é proibição de **completar** | 320.º |
| `militar_em_guerra_ou_mobilizacao` | militar em guerra | não começa nem corre | 319.º |
| `forca_maior_ou_dolo` | força maior ou dolo | só nos últimos três meses do prazo | 321.º |
| `accao_judicial_sobre_prazo_de_caducidade` | acção judicial sobre prazo de **caducidade** | o art. 328.º não exclui o **impedimento** | 331.º n.º 1 |
| `titulo_executivo_ou_sentenca_apos_o_prazo` | título executivo obtido **depois** da data calculada | se a prescrição não foi invocada no processo, o caso julgado consolidou-se; dizer "pode invocar" levaria a ignorar uma execução. Se houve antes citação ou arbitragem, uma nota diz que o prazo pode nem ter começado a correr (art. 327.º n.º 1) | 303.º |
| `processo_judicial_ou_arbitral_sem_decisao_final` | citação ou arbitragem, sem se saber quando transitou a decisão final, e a data calculada já passou | o novo prazo não começa a correr enquanto não transitar a decisão que ponha termo ao processo; o motor não sabe quando foi | 327.º n.º 1 |
| `citacao_posterior_ao_termo_calculado` | citação feita **depois** da data calculada | a prescrição tem-se por interrompida cinco dias depois de a citação ser *requerida*; o caso só tem a data em que foi feita. Se a prescrição se completou, tem ainda de ser invocada (art. 303.º) | 323.º n.º 2 |
| `titulo_executivo_sobre_prazo_de_caducidade` | título executivo, não anterior ao início, sobre prazo de **caducidade** | o art. 311.º n.º 1 é regra da prescrição; o motor não requalifica um prazo de caducidade | 311.º n.º 1 |

Quando o motor recusa — a partir dos `eventos` ou a partir de `factos` — e o caso
tem um título executivo com data legível que já existe na data de referência, a
saída diz sempre «procure advogado com urgência». Transmita-o em primeiro lugar. Na
recusa a partir de `factos`, a frase vem no texto da própria recusa, quando ela é
sobre o título, ou num aviso ao lado dela; esse aviso cita o art. 303.º num prazo de
prescrição e o art. 333.º num prazo de caducidade, e não diz se a matéria está na
disponibilidade das partes. Nesse caminho, um título com data ilegível ou posterior
à data de referência não entra no aviso: sai uma nota a dizer que não foi considerado.

## Como se sabe que está certo

Não se sabe por a suite estar verde. Sabe-se por ela **saber ficar vermelha**:

```bash
python scripts/oracle.py --crosscheck      # 1836 combinações, dois caminhos independentes
python scripts/oracle.py --mutation-test   # prova que o crosscheck detecta aritmética corrompida
python scripts/oracle.py --blind-spots     # o que este motor NÃO cobre
python scripts/sweep.py --self-test        # prova que o gate sabe falhar e voltar a passar
python scripts/mutants.py                  # mutantes contra os invariantes de produto
python scripts/sweep.py                    # 47 verificações
python scripts/offline_audit.py            # auditoria estática: os scripts não têm caminho para a rede
```

- **Dois caminhos independentes.** `prescricao.py` soma meses ao calendário;
  `oracle.py` resolve o termo por pesquisa binária sobre uma contagem de meses
  completos, sem aritmética de datas. Concordarem por acidente exigiria que
  ambos errassem da mesma maneira.
- **Oráculo de conjunto exacto.** Os avisos esperados de cada caso dourado são
  um conjunto **exacto**: um aviso a mais reprova tanto quanto um a menos. Sem
  isto, o motor podia deixar de emitir o aviso do art. 304.º n.º 2 e continuar verde.
- **Invariantes de produto**, não só de aritmética: nunca declarar uma dívida
  extinta; avisar sempre do art. 304.º n.º 2 quando uma **prescrição** decorreu;
  avisar da confissão nas presuntivas; a caducidade nunca ser *interrompida*; e
  uma saída de caducidade nunca citar regras da prescrição.
- **O texto é verificado, não só o JSON**: cada frase de topo, aviso e recusa do
  JSON tem de aparecer na saída que o utente lê.
- **Pontos cegos declarados**, incluindo o maior de todos: o motor não verifica
  se a **categoria escolhida** é a juridicamente correcta para os factos.
  Qualificar mal a dívida produz um prazo errado que os dois caminhos confirmam
  alegremente. Outros: o art. 279.º al. e) (termo em domingo ou feriado) não é
  aplicado, e o motor não tem a data em que uma citação foi requerida.

## Direcção do erro — declarada, e verificada

Perante dúvida, o motor diz que o prazo **ainda corre** ou **recusa**. Nunca diz
que decorreu.

O dano é assimétrico: dizer "já prescreveu" a quem tem uma dívida viva leva a
ignorar uma citação e a uma condenação à revelia. Dizer "ainda corre" a quem já
podia recusar custa, no máximo, um pagamento — e por isso o motor avisa **antes**
de qualquer pagamento, ao abrigo do art. 304.º n.º 2.

Isto era, até 2026-07-27, apenas uma **declaração**: havia uma verificação, mas
ela só lia a string `"conservadora_para_o_devedor"` do JSON. Ficou verde durante
as três violações reais que a revisão adversarial encontrou. Uma política
afirmada não é uma política testada.

Hoje existem duas verificações: uma lê a declaração, a outra testa
**comportamento** — adiantar o relógio nunca pode transformar `DECORRIDO` em
`A_CORRER`, e um acto do credor dentro do prazo nunca pode aproximar o termo.

## Offline

Sem dependências, sem rede, sem telemetria — **nos scripts**. `offline_audit.py`
verifica-o por análise da AST, não por promessa: é uma auditoria estática, não
uma sandbox. Os scripts não enviam nenhuma dívida, data ou nome para fora da
máquina. O que o utente escreve na conversa com um assistente alojado segue as
regras desse assistente (ver «Diga ao utente onde ficam os dados dele»).

## Fontes

Texto legal capturado verbatim em `assets/law/`, com data e método:

- Código Civil, **arts. 300.º–333.º** — os 34 artigos, sem lacunas
- Código Civil, **arts. 279.º, 296.º–299.º** — a convenção de contagem e a
  qualificação prescrição/caducidade
- **Lei n.º 23/96**, arts. 1.º e 10.º

Fonte: PGDLisboa (compilação privada). **Para efeitos legais vale o Diário da
República.** O gate falha se algum regime citar um artigo que não esteja nas capturas.

## Estado

12 categorias, 3 mecanismos, **14 portas de recusa**, **39 casos dourados**,
**47 verificações**, e uma verificação que falha se este ficheiro desactualizar
a contagem. O histórico de versões, com os defeitos que cada revisão encontrou,
está em [`CHANGELOG.md`](CHANGELOG.md).

---

🔗 Comparar contratos, tarifas e alternativas: **[mowei.pt](https://mowei.pt)**
☕ [Buy me a coffee](https://buymeacoffee.com/letsmoweis) · [Ko-fi](https://ko-fi.com/letsmowei)
