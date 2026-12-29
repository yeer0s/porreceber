#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""porreceber - motor de analise de prescricao e caducidade (Portugal).

O QUE ESTE MOTOR FAZ
    Recebe os factos de uma divida e devolve uma ANALISE: que mecanismo se aplica,
    que prazo, a partir de quando conta, o que o interrompeu, e se o prazo ja
    decorreu na data de referencia.

O QUE ESTE MOTOR NAO FAZ - e nao pode fazer
    Nao declara dividas extintas. Duas razoes vindas do proprio Codigo Civil:

    1. Art. 303.º - o tribunal NAO pode conhecer da prescricao de oficio. Ela tem
       de ser INVOCADA por quem dela beneficia. Um prazo decorrido sem invocacao
       nao produz efeito nenhum. Por isso a saida diz sempre "pode invocar",
       nunca "esta extinta".
    2. Art. 304.º n.º 1 - o efeito e a FACULDADE DE RECUSAR o cumprimento. A
       obrigacao subsiste como obrigacao natural.

    E ha uma armadilha que so o art. 304.º n.º 2 revela: quem paga uma divida
    prescrita NAO PODE REAVER o que pagou, mesmo que ignorasse a prescricao. O
    mesmo vale para reconhecer a divida ou prestar garantias. Por isso o motor
    avisa ANTES, e nao depois.

DIRECCAO DO ERRO - declarada, nao implicita
    Perante duvida, este motor diz que o prazo AINDA CORRE. Nunca o contrario.
    Ver `direccao_do_erro` em assets/regimes.json para o porque.

Sem dependencias. Sem rede. stdlib apenas.
"""

import argparse
import datetime as _dt
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
ALGORITHM_VERSION = "1.0.0"

# A saida cita artigos ("304.º"). Numa consola Windows em cp1252 o "º" rebenta ou
# sai como lixo, e um artigo mal impresso e uma citacao errada.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


# ---------------------------------------------------------------- carregamento

def carregar_regimes(caminho=None):
    caminho = caminho or os.path.join(_ROOT, "assets", "regimes.json")
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------ aritmetica

def _add_meses(d, n):
    """Soma n meses mantendo o dia; encurta para o ultimo dia do mes quando preciso.

    31/01 + 1 mes = 28/02 (ou 29/02). E a convencao civil portuguesa para prazos
    fixados em meses: o termo cai no dia correspondente do ultimo mes, e se esse
    dia nao existir, no ultimo dia desse mes.
    """
    total = d.month - 1 + n
    ano = d.year + total // 12
    mes = total % 12 + 1
    dia = d.day
    while True:
        try:
            return _dt.date(ano, mes, dia)
        except ValueError:
            dia -= 1
            if dia < 28:
                raise


def _add_anos(d, n):
    return _add_meses(d, n * 12)


_RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def _parse_data(valor, campo):
    # `datetime` e subclasse de `date`: sem esta porta passava no isinstance abaixo
    # e as comparacoes com datas rebentavam mais tarde com um TypeError. Um prazo
    # conta-se em dias (art. 279.º); uma hora nao tem aqui significado.
    if isinstance(valor, _dt.datetime):
        raise ValueError("campo `%s` tem de ser uma data sem hora (AAAA-MM-DD): %r"
                         % (campo, valor))
    if isinstance(valor, _dt.date):
        return valor
    # So o formato AAAA-MM-DD. `date.fromisoformat` sozinho aceita formatos
    # diferentes consoante a versao do Python (3.11+ aceita "20250101" e datas de
    # semana ISO), e `str(valor)` deixava passar numeros e outros tipos.
    if not isinstance(valor, str) or not _RE_DATA.match(valor):
        raise ValueError("campo `%s` nao e uma data ISO (AAAA-MM-DD): %r" % (campo, valor))
    try:
        return _dt.date.fromisoformat(valor)
    except ValueError:
        raise ValueError("campo `%s` nao e uma data ISO (AAAA-MM-DD): %r" % (campo, valor))


# --------------------------------------------------------------------- recusas
#
# Cada recusa cita o artigo que a obriga. Uma recusa sem artigo e um defeito.
# O motor recusa por DEFEITO (fail-closed): a lista e de casos que o modelo
# reconhece que nao sabe tratar, e reconhecer isso e a funcionalidade.

RECUSAS = [
    ("alta_tensao",
     "Fornecimento de energia electrica em alta tensao.",
     "Lei 23/96 art. 10.º n.º 5 exclui expressamente a alta tensao deste regime. "
     "O prazo aplicavel sera outro e este motor nao o modela.",
     "10.º n.º 5"),

    ("devedor_falecido_ou_heranca",
     "A divida e de uma heranca, ou o devedor faleceu.",
     "Art. 322.º: a prescricao de direitos da heranca ou contra ela nao se completa "
     "antes de decorridos seis meses depois de haver pessoa por quem ou contra quem "
     "os direitos possam ser invocados. Essa data depende da habilitacao de herdeiros "
     "e o motor nao a tem.",
     "322.º"),

    ("fiador_ou_garantia_prestada",
     "Existe fiador, aval ou outra garantia.",
     "O art. 304.º n.º 2 trata a prestacao de garantias como satisfacao irrepetivel, "
     "e o regime da fianca vive fora dos arts. 300.º-333.º. A interaccao entre a "
     "prescricao da divida principal e a do garante nao esta modelada.",
     "304.º n.º 2"),

    ("divida_solidaria",
     "Ha mais do que um devedor obrigado solidariamente.",
     "A propagacao de interrupcao e suspensao entre condevedores solidarios rege-se "
     "pelos arts. 512.º e seguintes, fora do corpo legal capturado neste repositorio.",
     None),

    ("divida_assumida_por_terceiro",
     "A divida foi assumida por um terceiro.",
     "Art. 308.º n.º 2: a prescricao continua a correr em beneficio dele, SALVO se a "
     "assuncao importar reconhecimento interruptivo. Saber se importou e uma questao "
     "de facto que o motor nao pode decidir.",
     "308.º n.º 2"),

    ("relacao_do_artigo_318",
     "Devedor e credor estao numa das relacoes do art. 318.º (conjuges, poder "
     "paternal, tutela, administracao de bens, administradores de pessoa colectiva, "
     "trabalho domestico, usufruto/penhor do credito).",
     "Art. 318.º: nesses casos a prescricao NAO COMECA NEM CORRE. Calcular um prazo "
     "seria inventar um inicio que a lei suspende.",
     "318.º"),

    ("incapaz_menor_ou_maior_acompanhado",
     "O beneficiario e menor ou maior acompanhado sem capacidade para exercer o direito.",
     "Art. 320.º: o efeito NAO e uma pausa - e uma proibicao de COMPLETAR o prazo "
     "antes de decorrido um ano sobre o termo da incapacidade (n.os 1 e 2), e nos "
     "maiores acompanhados a incapacidade considera-se finda passados tres anos "
     "(n.º 3). Modelar isto como suspensao daria um resultado errado.",
     "320.º"),

    ("militar_em_guerra_ou_mobilizacao",
     "O titular e militar em servico durante guerra ou mobilizacao, ou pessoa adstrita "
     "as forcas militares por motivo de servico.",
     "Art. 319.º: a prescricao nao comeca nem corre.",
     "319.º"),

    ("forca_maior_ou_dolo",
     "Houve forca maior ou dolo do obrigado que impediu o exercicio do direito.",
     "Art. 321.º: suspende, mas apenas se ocorrer nos ULTIMOS TRES MESES do prazo. "
     "Apurar isso exige factos e datas que o motor nao pede.",
     "321.º"),

    # As duas portas abaixo nasceram de defeitos reais encontrados por revisao
    # adversarial em 2026-07-27. Antes delas o motor respondia PRAZO_DECORRIDO em
    # casos onde o direito do credor estava vivo - a saida perigosa que este
    # projecto existe para evitar.

    ("accao_judicial_sobre_prazo_de_caducidade",
     "Foi proposta accao ou injuncao em juizo, e o prazo em causa e de CADUCIDADE.",
     "O art. 328.º proibe suspensao e interrupcao da caducidade - mas NAO proibe o "
     "impedimento. O art. 331.º n.º 1 diz que IMPEDE a caducidade a pratica, dentro "
     "do prazo, do acto a que a lei atribua efeito impeditivo, e o art. 332.º n.º 1 "
     "manda aplicar o art. 327.º n.º 3 quando a accao foi tempestivamente proposta. "
     "Tratar a accao como 'sem efeito' faria o motor declarar decorrido um prazo que "
     "o credor preservou. Saber se o acto tem efeito impeditivo e questao juridica "
     "que o motor nao decide.",
     "331.º n.º 1"),

    ("titulo_executivo_ou_sentenca_apos_o_prazo",
     "Ja existe sentenca transitada ou titulo executivo contra si, obtido DEPOIS de "
     "o prazo aparentar ter decorrido.",
     "Se a prescricao nao foi invocada no processo e houve condenacao, o caso julgado "
     "consolidou-se (art. 303.º conjugado com o art. 305.º n.º 3 a contrario) e o "
     "decurso do prazo deixou de ser oponivel. Dizer aqui 'pode invocar' levaria "
     "alguem a ignorar uma execucao. Procure advogado com urgencia.",
     "303.º"),

    # As tres portas abaixo nasceram da revisao de 2026-12-29. Em todas o motor
    # respondia (ou podia responder) com um prazo decorrido ou requalificado a
    # partir de um facto que nao tinha. Cada uma cita o artigo, lido na versao
    # consolidada do Diario da Republica nessa data, que torna o facto necessario.

    ("processo_judicial_ou_arbitral_sem_decisao_final",
     "Houve citacao, notificacao judicial ou compromisso arbitral, e o motor nao consegue "
     "saber, pelo caso, quando passou em julgado a decisao que pos termo ao processo.",
     "Art. 327.º n.º 1: se a interrupcao resultar de citacao, notificacao ou acto "
     "equiparado, ou de compromisso arbitral, o novo prazo de prescricao NAO COMECA A "
     "CORRER enquanto nao passar em julgado a decisao que puser termo ao processo. O "
     "motor nao sabe se o processo terminou nem quando, e a unica data de termo que "
     "consegue calcular assume que terminou no proprio dia do acto. Com essa data o "
     "prazo apareceria como decorrido; se o processo ainda corre, o novo prazo nem "
     "sequer comecou. Por isso o motor nao diz que decorreu. Se o processo acabou por "
     "desistencia, absolvicao da instancia ou desercao a regra e a do n.º 2, e tambem "
     "depende de factos que o motor nao tem.",
     "327.º n.º 1"),

    ("citacao_posterior_ao_termo_calculado",
     "Houve citacao ou notificacao judicial em data posterior ao termo calculado.",
     "Art. 323.º n.º 2: se a citacao ou notificacao se nao fizer dentro de cinco dias "
     "depois de ter sido requerida, por causa nao imputavel ao requerente, tem-se a "
     "prescricao por interrompida logo que decorram os cinco dias. O caso so tem a "
     "data em que a citacao foi FEITA, nao a data em que foi REQUERIDA: se o "
     "requerimento foi anterior ao termo, a prescricao pode ter sido interrompida a "
     "tempo. Sem esse facto o motor nao diz que o prazo decorreu. E se a prescricao se "
     "tiver completado, nao opera sozinha: o art. 303.º diz que o tribunal nao a pode "
     "suprir de oficio e que, para ser eficaz, tem de ser invocada, judicial ou "
     "extrajudicialmente, por aquele a quem aproveita. Ha um processo em juizo contra "
     "si: procure advogado.",
     "323.º n.º 2"),

    ("titulo_executivo_sobre_prazo_de_caducidade",
     "Existe sentenca transitada em julgado ou outro titulo executivo, e o prazo em "
     "causa e de CADUCIDADE.",
     "O art. 311.º n.º 1 sujeita ao prazo ordinario o direito para cuja PRESCRICAO a "
     "lei estabeleca um prazo mais curto: fala de prescricao, e o prazo aqui e de "
     "caducidade, pelo que o motor nao aplica essa requalificacao. Que efeito tem a "
     "sentenca ou o titulo sobre um prazo de caducidade - incluindo saber se houve "
     "acto com efeito impeditivo praticado dentro do prazo (art. 331.º n.º 1) - e "
     "questao juridica que o motor nao decide. Com um titulo executivo contra si, "
     "procure advogado com urgencia.",
     "311.º n.º 1"),
]

RECUSAS_POR_CHAVE = {r[0]: r for r in RECUSAS}

# As recusas cujo motivo E o titulo executivo. O texto delas ja traz o aviso urgente.
RECUSAS_SOBRE_O_TITULO = ("titulo_executivo_ou_sentenca_apos_o_prazo",
                          "titulo_executivo_sobre_prazo_de_caducidade")


# ---------------------------------------------------------------------- motor

class Analise(object):
    def __init__(self):
        self.recusado = False
        self.recusas = []
        self.avisos = []
        self.passos = []
        # `notas` nao sao `avisos`. Um aviso cita um artigo e diz ao utilizador o
        # que a lei faz ao caso dele; uma nota diz o que o MOTOR fez com os dados
        # (ignorou um evento futuro, nao aplicou uma regra). Vivem separadas porque
        # os casos dourados fixam o conjunto EXACTO de avisos.
        self.notas = []

    def nota(self, texto):
        self.notas.append(texto)

    def recusar(self, chave):
        r = RECUSAS_POR_CHAVE[chave]
        self.recusado = True
        self.recusas.append({"chave": r[0], "facto": r[1], "porque": r[2], "artigo": r[3]})

    def aviso(self, texto, artigo=None):
        self.avisos.append({"texto": texto, "artigo": artigo})

    def passo(self, texto):
        self.passos.append(texto)


# As unicas chaves que um caso pode ter. Uma chave fora desta lista REBENTA em vez
# de ser ignorada: `evento` (sem o s) fazia desaparecer um reconhecimento e o motor
# respondia PRAZO_DECORRIDO a uma divida cujo prazo tinha sido reiniciado.
CHAVES_DO_CASO = ("categoria", "data_inicio", "eventos", "factos", "ja_pagou_algo")
CHAVES_DO_EVENTO = ("tipo", "data")

# Os actos que o art. 327.º n.º 1 nomeia: "citacao, notificacao ou acto equiparado,
# ou compromisso arbitral".
ACTOS_DO_ARTIGO_327 = ("citacao_ou_notificacao", "compromisso_arbitral")

# Campos de assets/regimes.json que condicionam a escolha da categoria e que a
# saida mostra VERBATIM (JSON, texto e `--categorias`). Ate 2026-12-29 existiam no
# ficheiro e ninguem os via. `nota_critica` e `nota` tambem condicionam a escolha: e
# la que esta "O capital mutuado isolado NAO cabe aqui" (art. 310.º al. e)).
CAMPOS_DE_NOTA_DA_CATEGORIA = ("exige_confirmacao", "cuidado", "nota_condicao", "ressalva",
                               "nota_critica", "nota")

# Quantos dias depois do termo calculado se lembra o art. 279.º al. e). E um limite de
# ENGENHARIA, nao da lei: cobre um domingo ou feriado colado a um fim-de-semana. As
# ferias judiciais podem ser mais longas; ficam declaradas como ponto cego.
DIAS_DE_ALERTA_279 = 5


def _notas_da_categoria(cat):
    return [{"campo": k, "texto": cat[k]} for k in CAMPOS_DE_NOTA_DA_CATEGORIA if k in cat]


def _nota_do_primeiro_dia_util(a, o_que, data, termo):
    """Nota quando `data` cai logo a seguir ao termo e o art. 279.º al. e) pode contar.

    O motor nao transfere o termo. Mas dizer "decorreu" na segunda-feira seguinte a um
    termo ao domingo, sem mais, e afirmar o que a alinea e) contraria.
    """
    dias = (data - termo).days
    if 0 < dias <= DIAS_DE_ALERTA_279:
        a.nota("%s (%s) fica a %d dia(s) do termo calculado (%s). O art. 279.º al. e) "
               "transfere para o primeiro dia util o prazo que termine em domingo ou dia "
               "feriado, e equipara-lhes as ferias judiciais se o acto sujeito a prazo "
               "tiver de ser praticado em juizo. O motor NAO aplica essa transferencia "
               "nem verifica feriados: se ela se aplicar, o prazo pode ainda nao ter "
               "decorrido nessa data. Confirme o dia antes de o dar por decorrido."
               % (o_que, data.isoformat(), dias, termo.isoformat()))


def _retirar_avisos_do_processo(a):
    # O aviso do art. 327.º emitido na citacao fala da "data de termo abaixo". Deixa de
    # ser verdade quando um titulo muda essa data, e nao tem objecto numa recusa.
    a.avisos = [w for w in a.avisos if w["artigo"] != "327.º"]


def _avisar_do_titulo(a, titulos, mecanismo):
    """Uma recusa por outro motivo nao pode calar um titulo que esta no caso.

    O art. 303.º e regra da PRESCRICAO. Num prazo de caducidade (art. 298.º n.º 2) quem
    diz se tem de ser invocada e o art. 333.º, e a resposta depende de a materia estar
    ou nao na disponibilidade das partes - coisa que o motor nao decide.
    """
    if not titulos:
        return
    abertura = ("O caso indica sentenca transitada em julgado ou outro titulo executivo "
                "(%s). A recusa acima e por outro motivo e NAO lhe retira importancia"
                % ", ".join(d.isoformat() for d in titulos))
    if mecanismo == "caducidade":
        a.aviso(abertura + ". A caducidade so tem de ser invocada se a materia estiver na "
                "disponibilidade das partes (art. 333.º n.º 2); se nao estiver, o tribunal "
                "aprecia-a oficiosamente (n.º 1). O motor nao decide que efeito tem o "
                "titulo. Nao ignore uma execucao. Procure advogado com urgencia.", "333.º")
        return
    a.aviso(abertura + ": se a prescricao nao foi invocada no processo (art. 303.º), o "
            "decurso do prazo pode ja nao ser oponivel. Nao ignore uma execucao. Procure "
            "advogado com urgencia.", "303.º")


def _nota_do_evento_futuro(a, tipo, data, hoje):
    # A mesma frase no caminho dos `eventos` e no da recusa por `factos`.
    a.nota("O evento '%s' tem data %s, posterior a data de referencia (%s). "
           "Nessa data ainda nao tinha acontecido e NAO foi considerado no "
           "calculo." % (tipo, data.isoformat(), hoje.isoformat()))


def _titulos_legiveis(a, eventos_brutos, regimes, hoje):
    """Datas, por ordem, dos titulos que ja existem em `hoje`. Nunca rebenta.

    So serve a recusa por `factos`, que responde antes de os eventos serem validados: ali
    um evento de tipo desconhecido e ignorado, e continua a ser. Um TITULO que fica de
    fora (data ilegivel, ou posterior a `hoje`) deixa nota: nao sai em silencio. A nota
    da data ilegivel nao repete o valor recebido - as notas so mostram datas ja lidas.
    """
    datas = []
    ilegivel = False
    for ev in eventos_brutos:
        tipo = ev["tipo"]
        if not isinstance(tipo, str) or tipo not in regimes["eventos"]:
            continue
        if regimes["eventos"][tipo]["efeito"] != "requalifica_para_ordinario":
            continue
        try:
            data = _parse_data(ev["data"], "evento.data")
        except ValueError:
            ilegivel = True
            continue
        if data <= hoje:
            datas.append(data)
        else:
            _nota_do_evento_futuro(a, tipo, data, hoje)
    if ilegivel:
        a.nota("O caso indica uma sentenca transitada em julgado ou outro titulo executivo "
               "cuja data nao foi possivel ler. Esse titulo NAO foi considerado. Confirme a "
               "data do titulo (AAAA-MM-DD).")
    return sorted(datas)


def _validar_caso(caso):
    """Forma do caso: chaves conhecidas e contentores do tipo certo. Rebenta, nao ignora."""
    if not isinstance(caso, dict):
        raise ValueError("o caso tem de ser um objecto JSON com as chaves %s; recebido: %s"
                         % (", ".join(CHAVES_DO_CASO), type(caso).__name__))
    estranhas = sorted(str(k) for k in caso if k not in CHAVES_DO_CASO)
    if estranhas:
        raise ValueError("chaves desconhecidas no caso: %s. Aceites: %s"
                         % (", ".join(estranhas), ", ".join(CHAVES_DO_CASO)))

    factos = caso.get("factos")
    if factos is None:
        factos = {}
    if not isinstance(factos, dict):
        raise ValueError("`factos` tem de ser um objecto {chave_de_recusa: true|false}; "
                         "recebido: %s" % type(factos).__name__)

    eventos = caso.get("eventos")
    if eventos is None:
        eventos = []
    if not isinstance(eventos, (list, tuple)):
        raise ValueError("`eventos` tem de ser uma lista de {\"tipo\": ..., \"data\": ...}; "
                         "recebido: %s" % type(eventos).__name__)
    for i, ev in enumerate(eventos):
        if not isinstance(ev, dict):
            raise ValueError("eventos[%d] tem de ser um objecto {\"tipo\": ..., \"data\": ...}; "
                             "recebido: %s" % (i, type(ev).__name__))
        a_mais = sorted(str(k) for k in ev if k not in CHAVES_DO_EVENTO)
        if a_mais:
            raise ValueError("eventos[%d] tem chaves desconhecidas: %s. Aceites: %s"
                             % (i, ", ".join(a_mais), ", ".join(CHAVES_DO_EVENTO)))
        em_falta = [k for k in CHAVES_DO_EVENTO if k not in ev]
        if em_falta:
            raise ValueError("eventos[%d] nao tem: %s" % (i, ", ".join(em_falta)))

    ja_pagou = caso.get("ja_pagou_algo")
    if ja_pagou is not None and not isinstance(ja_pagou, bool):
        raise ValueError("`ja_pagou_algo` tem de ser true ou false; recebido: %r" % (ja_pagou,))
    return factos, eventos, ja_pagou


def analisar(caso, regimes=None, hoje=None):
    """Analisa um caso. Devolve um dict serializavel.

    `caso` e um dict com, no minimo:
        categoria             chave de regimes["categorias"]
        data_inicio           AAAA-MM-DD (prestacao do servico / exigibilidade)
    e opcionalmente:
        eventos               [{"tipo": ..., "data": "AAAA-MM-DD"}]
        factos                {chave_de_recusa: true, ...}
        ja_pagou_algo         bool  (relevante para Lei 23/96 art. 10.º n.º 2)

    Qualquer outra chave, ou um contentor do tipo errado, levanta ValueError.
    """
    regimes = regimes or carregar_regimes()
    a = Analise()

    # ---- 0. forma do caso e data de referencia, antes de tudo o resto ---------
    factos, eventos_brutos, ja_pagou = _validar_caso(caso)
    # A data de referencia le-se PRIMEIRO: decide que eventos ja aconteceram.
    # So `None` quer dizer "o dia de hoje": um `--hoje ""` (variavel vazia num script)
    # e uma data invalida, nao um pedido da data de hoje.
    hoje = _parse_data(_dt.date.today() if hoje is None else hoje, "hoje")

    # ---- 1. portas de recusa, antes de qualquer aritmetica -------------------
    desconhecidas = sorted(str(k) for k in factos if k not in RECUSAS_POR_CHAVE)
    if desconhecidas:
        raise ValueError("factos desconhecidos (nao ha porta de recusa definida): %s"
                         % ", ".join(desconhecidas))
    for chave, valor in sorted(factos.items()):
        if not isinstance(valor, bool):
            raise ValueError("facto `%s` tem de ser true ou false; recebido: %r"
                             % (chave, valor))
        if valor:
            a.recusar(chave)

    categoria = caso.get("categoria")
    if not isinstance(categoria, str) or categoria not in regimes["categorias"]:
        raise ValueError("categoria desconhecida: %r. Conhecidas: %s"
                         % (categoria, ", ".join(sorted(regimes["categorias"]))))
    cat = regimes["categorias"][categoria]
    mec = regimes["mecanismos"][cat["mecanismo"]]

    if a.recusado:
        # Se uma das recusas ja e sobre o titulo, o texto dela manda procurar advogado com
        # urgencia, e o aviso ("a recusa acima e por outro motivo") seria falso.
        # As notas dos titulos que ficam de fora saem nos dois casos.
        titulos_factos = _titulos_legiveis(a, eventos_brutos, regimes, hoje)
        if not any(r["chave"] in RECUSAS_SOBRE_O_TITULO for r in a.recusas):
            _avisar_do_titulo(a, titulos_factos, cat["mecanismo"])
        return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)

    # ---- 2. prazo base -------------------------------------------------------
    if "data_inicio" not in caso:
        raise ValueError("falta `data_inicio` (AAAA-MM-DD)")
    inicio = _parse_data(caso["data_inicio"], "data_inicio")
    if inicio > hoje:
        a.nota("`data_inicio` (%s) e posterior a data de referencia (%s): nessa data a "
               "contagem ainda nao tinha comecado. Onde esta saida diz que o prazo "
               "`ainda corre`, leia-se que ainda nao comecou. Confirme as duas datas: "
               "uma delas pode estar errada." % (inicio.isoformat(), hoje.isoformat()))
    # `meses_actuais` e o prazo EM VIGOR, nao o prazo da categoria. A distincao
    # existe porque o art. 326.º n.º 2 manda a nova prescricao seguir "o prazo da
    # prescricao primitiva, SALVO O DISPOSTO NO ARTIGO 311.º": depois de um titulo
    # executivo requalificar para 20 anos, uma interrupcao posterior reinicia os
    # 20 anos - nao o prazo curto original. Recalcular a partir da categoria fazia
    # o motor imprimir "20 anos (requalificado)" e um termo de 2 anos na mesma saida.
    meses_actuais = cat["meses"] if "meses" in cat else cat["anos"] * 12
    if "meses" in cat:
        termo = _add_meses(inicio, cat["meses"])
        prazo_txt = "%d meses" % cat["meses"]
    else:
        termo = _add_anos(inicio, cat["anos"])
        prazo_txt = "%d anos" % cat["anos"]
    cite = "%s art. %s" % (cat["diploma"], cat["artigo"])
    if cat.get("alinea"):
        cite += " al. %s)" % cat["alinea"]
    a.passo("Prazo base: %s a contar de %s (%s) -> termo em %s."
            % (prazo_txt, inicio.isoformat(), cite, termo.isoformat()))

    # ---- 2b. Lei 23/96 art. 10.º: o n.º 1 e o n.º 2 nao sao o mesmo prazo ------
    # `ja_pagou_algo` era lido e deitado fora: com true ou false a resposta era a
    # mesma. O art. 10.º n.º 2 diz que, paga importancia inferior ao consumo, o
    # direito a DIFERENCA caduca seis meses apos esse pagamento - outra categoria,
    # outro mecanismo, outra data de inicio. O motor nao decide pelo utilizador
    # (nao sabe se o que lhe exigem e o preco ou a diferenca): avisa.
    if ja_pagou and categoria == "servico_publico_essencial":
        a.aviso("Indicou que ja pagou alguma coisa (`ja_pagou_algo`). Este resultado e "
                "o do n.º 1 do art. 10.º da Lei 23/96: prescricao do preco do servico, "
                "contada da sua prestacao. Se o que pagou foi importancia INFERIOR a "
                "que corresponde ao consumo e o que lhe exigem agora e a DIFERENCA, "
                "aplica-se o n.º 2: o direito do prestador ao recebimento da diferenca "
                "CADUCA dentro de seis meses apos aquele pagamento. Isso e a categoria "
                "`servico_publico_essencial_diferenca` (caducidade, contada do "
                "pagamento), nao esta. O motor NAO decide qual das duas se aplica: "
                "confirme o que lhe esta a ser exigido e, se for a diferenca, corra de "
                "novo com essa categoria e a data do pagamento.", "10.º n.º 2")
    # Num prazo de prescricao, um pagamento por conta pode ser um reconhecimento tacito
    # (art. 325.º n.º 2) e reiniciar tudo. Se foi ou nao, o motor nao decide; o que nao
    # pode e receber `true` e responder "decorrido" como se nada lhe tivessem dito.
    if ja_pagou and cat["mecanismo"] != "caducidade":
        a.nota("`ja_pagou_algo: true` NAO entrou no calculo do termo. Um pagamento so "
               "conta para o motor se for indicado em `eventos`, com a sua data, como "
               "`reconhecimento`. O art. 325.º n.º 2 diz que o reconhecimento tacito so "
               "e relevante quando resulte de factos que inequivocamente o exprimam: "
               "saber se este pagamento o foi e questao que o motor nao decide. Se foi, "
               "o termo calculado aqui pode estar errado.")

    # ---- 3. eventos ----------------------------------------------------------
    # Tipos e datas sao validados TODOS antes de qualquer efeito, incluindo os dos
    # eventos que a seguir ficam de fora por serem posteriores a data de referencia.
    eventos = []
    for ev in eventos_brutos:
        tipo = ev["tipo"]
        if not isinstance(tipo, str) or tipo not in regimes["eventos"]:
            raise ValueError("evento desconhecido: %r. Conhecidos: %s"
                             % (tipo, ", ".join(sorted(regimes["eventos"]))))
        eventos.append((_parse_data(ev["data"], "evento.data"), tipo))
    # A resposta nao pode depender da ordem do ficheiro. No mesmo dia vale a ordem
    # alfabetica INVERSA do tipo: titulo, reconhecimento, compromisso, citacao. O titulo
    # vem primeiro porque e ele que traz o aviso urgente.
    eventos.sort(key=lambda e: e[1], reverse=True)
    eventos.sort(key=lambda e: e[0])
    # Os titulos que ja existem na data de referencia. Nenhuma recusa os pode calar.
    titulos = [d for d, t in eventos if d <= hoje
               and regimes["eventos"][t]["efeito"] == "requalifica_para_ordinario"]

    # Art. 327.º n.º 1: depois de citacao, notificacao ou compromisso arbitral o novo
    # prazo nao comeca a correr ate transitar a decisao que ponha termo ao processo.
    # O caso so sabe dizer que o processo terminou atraves de um titulo executivo
    # posterior. Enquanto isto for True, o termo calculado e um LIMITE INFERIOR.
    processo_sem_fim_conhecido = False
    # A data do ultimo titulo que requalificou o prazo (art. 311.º n.º 1), se houver.
    titulo_que_requalificou = None

    for data_ev, tipo in eventos:
        spec = regimes["eventos"][tipo]

        # Um evento posterior a data de referencia ainda nao aconteceu nessa data.
        # Fica de fora - com nota, nao em silencio e nao com erro: perguntar "como
        # estava isto em Fevereiro?" com um caso que tem um titulo de Maio e uma
        # pergunta legitima, e a resposta de Fevereiro nao pode vir com 20 anos.
        if data_ev > hoje:
            _nota_do_evento_futuro(a, tipo, data_ev, hoje)
            continue

        # --- caducidade: o art. 328.º nao e o fim da historia -------------------
        # O art. 328.º proibe SUSPENSAO e INTERRUPCAO. Nao proibe o IMPEDIMENTO,
        # que e um terceiro mecanismo (arts. 331.º e 332.º). Tratar todos os actos
        # como "sem efeito" fazia o motor declarar decorrido um prazo que o credor
        # tinha preservado ao propor accao a tempo - a saida perigosa que este
        # projecto existe para evitar.
        if cat["mecanismo"] == "caducidade":
            if tipo in ACTOS_DO_ARTIGO_327:
                a.recusar("accao_judicial_sobre_prazo_de_caducidade")
                if any(d >= data_ev for d in titulos):
                    a.recusar("titulo_executivo_sobre_prazo_de_caducidade")
                return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)
            if spec["efeito"] == "requalifica_para_ordinario" and data_ev < inicio:
                # Um titulo anterior ao inicio nao sobrevem a este prazo: nao ha nada
                # que recusar. Fica de fora do calculo, com nota.
                a.nota("O titulo executivo de %s e anterior ao inicio da contagem (%s): nao "
                       "sobreveio a este prazo e NAO altera o termo calculado. Confirme as "
                       "duas datas. Se houver uma execucao com base nesse titulo, nao a "
                       "ignore: procure advogado com urgencia."
                       % (data_ev.isoformat(), inicio.isoformat()))
                a.passo("Titulo executivo de %s anterior ao inicio da contagem: nao altera "
                        "o termo." % data_ev.isoformat())
                continue
            if spec["efeito"] == "requalifica_para_ordinario":
                # O art. 311.º n.º 1 fala do direito "para cuja PRESCRICAO" a lei
                # estabelece prazo mais curto. Aplicado a um prazo de caducidade
                # dava "20 anos (ordinario, requalificado)" a um prazo de seis meses
                # que o art. 328.º nao deixa sequer interromper. Recusa-se.
                a.recusar("titulo_executivo_sobre_prazo_de_caducidade")
                return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)
            if spec["efeito"] == "interrompe" and data_ev > termo:
                # Art. 331.º n.º 1: so impede a caducidade o acto praticado DENTRO
                # do prazo. Um reconhecimento posterior ao termo nao pode ser
                # descrito como possivelmente impeditivo.
                a.aviso("O evento '%s' ocorreu em %s, DEPOIS do termo calculado (%s). "
                        "Nao interrompe nem suspende (art. 328.º). E tambem nao e acto "
                        "praticado dentro do prazo: o art. 331.º n.º 1 so atribui efeito "
                        "impeditivo ao acto praticado dentro do prazo legal ou "
                        "convencional. O motor nao o conta como causa impeditiva da "
                        "caducidade. ATENCAO: o art. 330.º n.º 1 admite que se RENUNCIE "
                        "a caducidade, contanto que nao se trate de materia subtraida a "
                        "disponibilidade das partes. Se este acto vale como renuncia e "
                        "questao juridica que o motor NAO decide; a data calculada "
                        "assume que nao vale."
                        % (tipo, data_ev.isoformat(), termo.isoformat()), "331.º n.º 1")
                _nota_do_primeiro_dia_util(a, "O evento '%s'" % tipo, data_ev, termo)
                a.passo("Evento '%s' em %s posterior ao termo: nao interrompe (art. "
                        "328.º) e nao foi praticado dentro do prazo (art. 331.º n.º 1)."
                        % (tipo, data_ev.isoformat()))
                continue
            if spec["efeito"] == "interrompe":
                # Fica o reconhecimento. Nao interrompe (art. 328.º) - mas o art.
                # 331.º n.º 2 admite que IMPECA a caducidade quando o prazo respeita
                # a direito disponivel. Se e esse o caso da Lei 23/96 art. 10.º n.º 2
                # e questao contestada; o motor nao a decide num sentido nem noutro.
                a.aviso("O evento '%s' de %s nao INTERROMPE: o art. 328.º proibe a "
                        "interrupcao e a suspensao da caducidade. Num prazo de "
                        "prescricao teria reiniciado a contagem do zero. ATENCAO: isto "
                        "nao significa que seja irrelevante - o art. 331.º n.º 2 admite "
                        "que o reconhecimento IMPECA a caducidade quando o prazo respeita "
                        "a direito disponivel. Se o prazo do art. 10.º n.º 2 da Lei 23/96 "
                        "cabe nessa hipotese e questao juridica em aberto, e o motor NAO "
                        "a decide. O calculo do termo assume que nao impediu."
                        % (tipo, data_ev.isoformat()), "331.º n.º 2")
                a.passo("Evento '%s' em %s nao interrompe (art. 328.º); possivel efeito "
                        "impeditivo por art. 331.º n.º 2 nao decidido."
                        % (tipo, data_ev.isoformat()))
                continue

        if data_ev > termo:
            # Um titulo executivo obtido DEPOIS do termo nao e um reconhecimento.
            # Se houve condenacao sem a prescricao ter sido invocada, o caso julgado
            # consolidou-se e dizer "pode invocar" levaria alguem a ignorar uma
            # execucao. Recusa-se, em vez de emitir um aviso de renuncia tacita
            # redigido para outro facto.
            if spec["efeito"] == "requalifica_para_ordinario":
                if processo_sem_fim_conhecido:
                    # O percurso normal de uma accao: citacao, e a sentenca muito depois.
                    # O texto da recusa fala de um prazo que aparenta ter decorrido, e
                    # aqui pode nem ter comecado. A recusa mantem-se; diz-se porque.
                    _retirar_avisos_do_processo(a)
                    a.nota("O termo ultrapassado por este titulo (%s) nao conta com a "
                           "duracao do processo judicial ou arbitral indicado no caso. O "
                           "art. 327.º n.º 1 diz que o novo prazo nao comeca a correr "
                           "enquanto nao passar em julgado a decisao que puser termo ao "
                           "processo. Se o titulo de %s e essa decisao, pode ter "
                           "sobrevindo ANTES de o prazo decorrer, e nao depois. O motor "
                           "nao sabe se e." % (termo.isoformat(), data_ev.isoformat()))
                a.recusar("titulo_executivo_ou_sentenca_apos_o_prazo")
                return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)
            # As duas recusas abaixo param a leitura do caso. Se ha um titulo mais
            # adiante, e ele que decide a resposta (ramo acima, com o aviso urgente):
            # parar aqui escondia-o. Os eventos vem ordenados, por isso o titulo
            # tambem e posterior ao termo e chega sempre a esse ramo.
            if ((processo_sem_fim_conhecido or tipo == "citacao_ou_notificacao")
                    and any(d >= data_ev for d in titulos)):
                a.nota("O evento '%s' de %s e posterior ao termo calculado (%s). O motor nao "
                       "diz que efeito teve: o caso tem uma sentenca ou outro titulo "
                       "executivo posterior, e e dele que trata a recusa."
                       % (tipo, data_ev.isoformat(), termo.isoformat()))
                continue
            # Ha um processo cujo fim o caso nao indica, e o "termo" que este evento
            # ultrapassou assume que o processo acabou no dia do acto (art. 327.º
            # n.º 1). Dizer que o evento veio "depois de o prazo decorrer" seria
            # afirmar o que o motor nao sabe. Como `hoje >= data_ev > termo`, o
            # resultado final seria PRAZO_DECORRIDO: recusa-se ja.
            if processo_sem_fim_conhecido:
                return _recusar_por_processo_sem_fim(caso, cat, mec, a, titulos, hoje, regimes)
            # Uma citacao posterior ao termo nao e um reconhecimento nem uma
            # renuncia: e um acto do CREDOR. E nao prova que o prazo decorreu sem
            # interrupcao, porque o art. 323.º n.º 2 da a prescricao por
            # interrompida cinco dias depois de a citacao ter sido REQUERIDA, e o
            # caso so tem a data em que foi feita.
            if tipo == "citacao_ou_notificacao":
                a.recusar("citacao_posterior_ao_termo_calculado")
                _avisar_do_titulo(a, titulos, cat["mecanismo"])
                return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)
            a.aviso("O evento '%s' ocorreu em %s, DEPOIS do termo projectado (%s). "
                    "Nao interrompe um prazo ja decorrido - mas o art. 302.º admite "
                    "RENUNCIA a prescricao depois de decorrido o prazo, e essa renuncia "
                    "PODE SER TACITA. Reconhecer a divida nesse momento pode ter "
                    "eliminado a faculdade de recusa."
                    % (tipo, data_ev.isoformat(), termo.isoformat()), "302.º")
            _nota_do_primeiro_dia_util(a, "O evento '%s'" % tipo, data_ev, termo)
            a.passo("Evento '%s' em %s posterior ao termo: nao interrompe; possivel "
                    "renuncia tacita (art. 302.º)." % (tipo, data_ev.isoformat()))
            continue

        if spec["efeito"] == "requalifica_para_ordinario":
            # Art. 311.º n.º 1: so vale se o titulo SOBREVIER. Um titulo anterior ao
            # inicio do prazo curto nao "sobrevem" a coisa nenhuma.
            if data_ev < inicio:
                a.aviso("Titulo executivo datado de %s, ANTERIOR ao inicio do prazo "
                        "(%s). O art. 311.º n.º 1 exige que a sentenca ou titulo "
                        "SOBREVENHA; um titulo anterior nao requalifica o prazo."
                        % (data_ev.isoformat(), inicio.isoformat()), "311.º")
                # O aviso explica o prazo; nao diz o que fazer a quem tem o titulo contra
                # si. Vai em nota: os casos dourados fixam o conjunto exacto de avisos.
                a.nota("O titulo executivo de %s e anterior ao inicio da contagem (%s) e NAO "
                       "altera o termo calculado. Confirme as duas datas: uma delas pode "
                       "estar errada. Se houver uma execucao com base nesse titulo, nao a "
                       "ignore: o tribunal nao conhece da prescricao de oficio, ela tem de "
                       "ser invocada (art. 303.º). Nesse caso, procure advogado com urgencia."
                       % (data_ev.isoformat(), inicio.isoformat()))
                a.passo("Titulo anterior ao inicio: art. 311.º nao se aplica.")
                continue
            ord_anos = regimes["categorias"]["ordinario"]["anos"]
            termo = _add_anos(data_ev, ord_anos)
            inicio = data_ev
            titulo_que_requalificou = data_ev
            # O prazo EM VIGOR passa a ser o ordinario. Uma interrupcao posterior
            # tem de reiniciar ESTE prazo, por forca do "salvo o disposto no artigo
            # 311.º" do art. 326.º n.º 2.
            meses_actuais = ord_anos * 12
            # Sentenca transitada ou outro titulo executivo posterior a citacao: e
            # o unico facto do caso que da um fim conhecido ao processo. O aviso da
            # citacao falava de um termo que ja nao e este: troca-se pelo que e verdade.
            if processo_sem_fim_conhecido:
                _retirar_avisos_do_processo(a)
                a.aviso("O titulo executivo de %s foi tratado como a decisao que pos "
                        "termo ao processo judicial ou arbitral indicado no caso, e o "
                        "novo prazo conta-se da data do titulo. Se NAO for essa decisao "
                        "e o processo ainda correr, o art. 327.º n.º 1 impede que o novo "
                        "prazo comece a correr enquanto nao passar em julgado a decisao "
                        "que lhe puser termo." % data_ev.isoformat(), "327.º n.º 1")
            processo_sem_fim_conhecido = False
            prazo_txt = "%d anos (ordinario, requalificado)" % ord_anos
            a.aviso("Existe titulo executivo superveniente (%s): o prazo curto passa a "
                    "ser o ordinario de %d anos (art. 311.º n.º 1). Prestacoes ainda "
                    "nao devidas a data do titulo mantem o prazo curto (n.º 2) - "
                    "verifique se e o seu caso."
                    % (data_ev.isoformat(), ord_anos), "311.º")
            a.passo("Art. 311.º: requalificado para %d anos desde %s -> termo %s."
                    % (ord_anos, data_ev.isoformat(), termo.isoformat()))
            continue

        if spec["efeito"] == "interrompe":
            # Art. 326.º n.º 1: a interrupcao INUTILIZA todo o tempo anterior e o
            # prazo recomeca do zero. Nao e uma pausa.
            #
            # Art. 326.º n.º 2: o novo prazo e "o da prescricao primitiva, SALVO O
            # DISPOSTO NO ARTIGO 311.º". Por isso reinicia-se `meses_actuais` e nao
            # o prazo da categoria: se um titulo executivo ja requalificou para 20
            # anos, sao 20 anos que recomecam.
            #
            # Um acto interruptivo ANTERIOR ao inicio da contagem nao pode
            # "inutilizar o tempo decorrido": ainda nao tinha decorrido nenhum.
            # Recomecar o prazo nessa data ANTECIPAVA o termo (reconhecimento em
            # 2024 sobre um servico de 2025 dava o prazo por decorrido em 2024) -
            # a violacao directa da `direccao_do_erro` de assets/regimes.json. O
            # evento fica de fora do calculo, com nota. So chega aqui um evento
            # anterior a `data_inicio`: os eventos vem ordenados e `inicio` so
            # avanca para datas de eventos ja processados.
            if data_ev < inicio:
                a.nota("O evento '%s' tem data %s, anterior ao inicio da contagem (%s). "
                       "Nao altera o termo calculado. Confirme a data de inicio e a "
                       "data do evento: uma das duas pode estar errada."
                       % (tipo, data_ev.isoformat(), inicio.isoformat()))
                a.passo("Evento '%s' em %s anterior ao inicio da contagem: nao altera "
                        "o termo." % (tipo, data_ev.isoformat()))
                if tipo in ACTOS_DO_ARTIGO_327:
                    # Continua a haver um processo de que nao se conhece o fim.
                    processo_sem_fim_conhecido = True
                continue
            inicio = data_ev
            termo = _add_meses(data_ev, meses_actuais)
            a.passo("Evento '%s' em %s interrompe (art. %s): art. 326.º n.º 1 inutiliza "
                    "todo o tempo anterior; art. 326.º n.º 2 manda reiniciar o prazo em "
                    "vigor (%d meses) -> termo %s."
                    % (tipo, data_ev.isoformat(), spec["artigo"], meses_actuais,
                       termo.isoformat()))
            # O art. 327.º n.º 1 nomeia expressamente "citacao, notificacao ou acto
            # equiparado, OU compromisso arbitral" - os dois, nao so o primeiro.
            if tipo in ACTOS_DO_ARTIGO_327:
                processo_sem_fim_conhecido = True
                a.aviso("Interrupcao por %s: o art. 327.º n.º 1 impede que o novo prazo "
                        "comece a correr enquanto nao passar em julgado a decisao que "
                        "puser termo ao processo. A data de termo abaixo assume que o "
                        "processo ja terminou nessa data - se ainda corre, o prazo NAO "
                        "ESTA A CORRER e a data e prematura."
                        % ("citacao/notificacao" if tipo == "citacao_ou_notificacao"
                           else "compromisso arbitral"), "327.º")

    # ---- 4. processo sem fim conhecido e prazo aparentemente decorrido --------
    # Enquanto o termo calculado esta no futuro, o aviso do art. 327.º n.º 1 chega:
    # "ainda corre" e verdade nas duas hipoteses (processo acabado ou pendente). Ja
    # PRAZO_DECORRIDO so e verdade numa delas, e e a saida perigosa. A fronteira e
    # a mesma de `_saida` (`hoje > termo`, art. 279.º c)).
    if processo_sem_fim_conhecido and hoje > termo:
        return _recusar_por_processo_sem_fim(caso, cat, mec, a, titulos, hoje, regimes)

    # O prazo ordinario do proprio titulo tambem ja passou. So aqui se sabe: um acto
    # posterior ao titulo pode te-lo reiniciado.
    if titulo_que_requalificou is not None and hoje > termo:
        a.nota("O caso tem um titulo executivo (%s), e o prazo ordinario a que ele sujeitou "
               "a divida tambem aparenta ter decorrido, em %s. Confirme a data do titulo e "
               "se houve depois dele algum acto que tenha interrompido a prescricao. Se "
               "houver uma execucao com base nesse titulo, nao a ignore: o tribunal nao "
               "conhece da prescricao de oficio, ela tem de ser invocada (art. 303.º). "
               "Nesse caso, procure advogado com urgencia."
               % (titulo_que_requalificou.isoformat(), termo.isoformat()))

    return _saida(caso, cat, mec, a, inicio, termo, prazo_txt, hoje, regimes)


def _recusar_por_processo_sem_fim(caso, cat, mec, a, titulos, hoje, regimes):
    # O aviso do art. 327.º emitido no evento fala da "data de termo abaixo", que
    # numa recusa nao existe. A recusa diz o mesmo, por inteiro; sai o aviso.
    _retirar_avisos_do_processo(a)
    a.recusar("processo_judicial_ou_arbitral_sem_decisao_final")
    _avisar_do_titulo(a, titulos, cat["mecanismo"])
    return _saida(caso, cat, mec, a, None, None, None, hoje, regimes)


def _saida(caso, cat, mec, a, inicio, termo, prazo_txt, hoje, regimes):
    hoje = _parse_data(hoje or _dt.date.today(), "hoje")

    if a.recusado:
        estado = "RECUSA"
    elif hoje > termo:
        # Art. 279.º c) (aplicavel por forca do art. 296.º): o prazo "termina as 24
        # HORAS do dia que corresponda". No proprio dia do termo o prazo ainda NAO
        # decorreu - o credor pode citar validamente nesse dia. Um `>=` aqui dava um
        # dia a mais ao devedor e contradizia o ramo dos eventos, que ja aceita como
        # interruptivo um acto praticado no dia do termo.
        estado = "PRAZO_DECORRIDO"
        _nota_do_primeiro_dia_util(a, "A data de referencia", hoje, termo)
    else:
        estado = "PRAZO_A_CORRER"

    out = {
        "algorithm_version": ALGORITHM_VERSION,
        "estado": estado,
        "categoria": caso.get("categoria"),
        "rotulo": cat["rotulo"],
        "mecanismo": cat["mecanismo"],
        "mecanismo_descricao": mec["descricao"],
        "diploma": cat["diploma"],
        "artigo": cat["artigo"],
        "data_referencia": hoje.isoformat(),
        # O que `data_inicio` tem de ser nesta categoria, e as condicoes que
        # assets/regimes.json poe a escolha dela - verbatim, sem reescrita.
        "inicio_da_contagem": cat.get("inicio"),
        "notas_da_categoria": _notas_da_categoria(cat),
        "recusas": a.recusas,
        "avisos": a.avisos,
        "notas": list(a.notas),
        "passos": a.passos,
        "direccao_do_erro": regimes["direccao_do_erro"]["politica"],
    }
    if not a.recusado:
        out["data_inicio_efectiva"] = inicio.isoformat()
        out["prazo"] = prazo_txt
        out["data_termo"] = termo.isoformat()
        out["dias_ate_ao_termo"] = (termo - hoje).days
        # Art. 279.º e): o prazo que termine em domingo ou dia feriado transfere-se
        # para o primeiro dia util. O motor NAO faz essa transferencia (a aritmetica
        # fica como esta: mexer-lhe e decisao juridica, nao de codigo) - mas deixa
        # de o calar. So o domingo e detectavel sem uma tabela de feriados.
        if termo.weekday() == 6:
            out["notas"].append(
                "O termo calculado (%s) cai a um domingo. O art. 279.º al. e) diz que o "
                "prazo que termine em domingo ou dia feriado se transfere para o "
                "primeiro dia util. O motor NAO aplica essa transferencia: a data "
                "acima e a do dia correspondente (al. c)). Feriados e ferias judiciais "
                "nao sao verificados." % termo.isoformat())

    # As frases que impedem o utilizador de se enganar sozinho. A caducidade e a
    # prescricao NAO partilham estas frases: citar o art. 303.º ou o art. 304.º n.º 2
    # num caso de caducidade e uma citacao errada, porque a caducidade extingue o
    # proprio direito e pode ser apreciada oficiosamente (art. 333.º n.º 1).
    if estado == "PRAZO_DECORRIDO" and cat["mecanismo"] == "caducidade":
        out["o_que_isto_significa"] = (
            "O prazo de caducidade aparenta ter-se completado em %s. Ao contrario da "
            "prescricao, a caducidade extingue o PROPRIO DIREITO. Se o prazo estiver "
            "estabelecido em materia excluida da disponibilidade das partes, o tribunal "
            "aprecia-a OFICIOSAMENTE e pode ser alegada em qualquer fase do processo "
            "(art. 333.º n.º 1); caso contrario aplica-se o art. 303.º e tem de ser "
            "invocada. Qual das hipoteses vale aqui e questao juridica que este motor "
            "nao decide." % termo.isoformat())
        out["cuidado_com_a_caducidade"] = (
            "O art. 328.º proibe suspender e interromper a caducidade - mas NAO o "
            "impedimento. O art. 331.º n.º 1 diz que a pratica tempestiva do acto a que "
            "a lei atribua efeito impeditivo IMPEDE a caducidade, e o art. 331.º n.º 2 "
            "estende isso ao reconhecimento quando o direito e disponivel. Se houve "
            "accao em juizo, ou reconhecimento, o prazo pode nao ter caducado de todo.")
    elif estado == "PRAZO_DECORRIDO":
        out["o_que_isto_significa"] = (
            "O prazo aparenta ter decorrido em %s. Isto NAO extingue a divida. "
            "O art. 303.º proibe o tribunal de conhecer da prescricao de oficio: "
            "ela tem de ser INVOCADA, judicial ou extrajudicialmente. Sem invocacao, "
            "o decurso do prazo nao produz efeito nenhum." % termo.isoformat())
        if mec.get("ilidivel_por_confissao"):
            out["armadilha_prescricao_presuntiva"] = (
                "ATENCAO - esta e uma prescricao PRESUNTIVA (art. 312.º): a lei presume "
                "que a divida FOI PAGA. Nao presume que se extinguiu. Consequencia "
                "pratica que apanha muita gente: se alegar em juizo que nunca pagou, "
                "esta a praticar acto incompativel com a presuncao de cumprimento e a "
                "divida considera-se CONFESSADA (art. 314.º) - destroi a sua propria "
                "defesa. A confissao extrajudicial so releva por escrito (art. 313.º n.º 2).")
        out["antes_de_pagar_seja_o_que_for"] = (
            "O art. 304.º n.º 2 e definitivo: pagamento feito espontaneamente em "
            "cumprimento de obrigacao prescrita NAO PODE SER REPETIDO, ainda que feito "
            "com ignorancia da prescricao. O mesmo vale para reconhecer a divida ou "
            "prestar garantias. Um pagamento por conta, um acordo de pagamento ou um "
            "'so para resolver isto' podem custar-lhe a defesa inteira.")
    elif estado == "PRAZO_A_CORRER" and cat["mecanismo"] == "caducidade":
        # A caducidade a correr tem o seu proprio texto. O ramo abaixo dizia-lhe que
        # um reconhecimento "reinicia a contagem do zero (art. 325.º com art. 326.º
        # n.º 1)" - o contrario do art. 328.º - e mandava confirmar a categoria por
        # causa do art. 304.º n.º 2, que e regra da prescricao. Aqui so entram os
        # arts. 328.º e 331.º, e `confirme_a_categoria_antes_de_pagar` NAO existe.
        out["o_que_isto_significa"] = (
            "O prazo de caducidade ainda corre; termo projectado em %s (faltam %d "
            "dias). Um prazo de caducidade nao se suspende nem se interrompe senao nos "
            "casos em que a lei o determine (art. 328.º): reconhecer a divida NAO "
            "reinicia esta contagem. Pode, isso sim, ser IMPEDIDA: pela pratica, "
            "dentro do prazo, do acto a que a lei atribua efeito impeditivo (art. "
            "331.º n.º 1) e, se o prazo respeitar a direito disponivel, tambem pelo "
            "reconhecimento do direito (art. 331.º n.º 2). Se alguma dessas coisas "
            "aconteceu, a data acima pode nao valer."
            % (termo.isoformat(), (termo - hoje).days))
        out["confirme_a_categoria"] = (
            "Este resultado depende inteiramente da categoria escolhida (%s, %s art. "
            "%s). Se a divida encaixar noutra categoria, o mecanismo e o prazo sao "
            "outros e este resultado nao vale. Corra `--categorias` e confirme antes "
            "de agir." % (caso.get("categoria"), cat["diploma"], cat["artigo"]))
    elif estado == "PRAZO_A_CORRER":
        out["o_que_isto_significa"] = (
            "O prazo ainda corre; termo projectado em %s (faltam %d dias). Qualquer "
            "reconhecimento da divida ate la reinicia a contagem do zero (art. 325.º "
            "com art. 326.º n.º 1) - nao a suspende."
            % (termo.isoformat(), (termo - hoje).days))
        # "Ainda corre" e a resposta que o utilizador aceita sem discutir, e por isso
        # e onde uma categoria mal escolhida passa despercebida: um credito ao consumo
        # metido em `ordinario` da 20 anos em vez dos 5 do art. 310.º al. e), e a
        # pessoa paga uma divida que ja podia recusar - irreversivelmente, pelo art.
        # 304.º n.º 2. O aviso vive aqui exactamente por isso.
        out["confirme_a_categoria_antes_de_pagar"] = (
            "Este resultado depende inteiramente da categoria escolhida (%s, %s art. %s). "
            "Se a divida encaixar numa categoria de prazo mais curto, o prazo pode ja ter "
            "decorrido e este 'ainda corre' esta errado. Casos frequentes: prestacoes de "
            "credito com juros sao 5 anos (art. 310.º al. e), nao 20; servicos de "
            "profissionais liberais sao 2 anos (art. 317.º al. c); agua, luz, gas e "
            "telecomunicacoes sao 6 meses (Lei 23/96 art. 10.º n.º 1). Corra "
            "`--categorias` e confirme antes de pagar: o art. 304.º n.º 2 torna "
            "irrepetivel o pagamento de uma divida ja prescrita."
            % (caso.get("categoria"), cat["diploma"], cat["artigo"]))
    else:
        out["o_que_isto_significa"] = (
            "O motor RECUSA analisar este caso. Isto nao e uma falha: e o motor a "
            "reconhecer que os factos indicados caem fora do que consegue modelar "
            "com o corpo legal que tem verificado. Cada recusa cita o artigo que a "
            "obriga.")

    out["nao_e_aconselhamento_juridico"] = (
        "Esta analise e uma ferramenta de apoio a decisao. Nao e aconselhamento "
        "juridico. Os factos, as datas e a decisao sao da responsabilidade de quem "
        "os introduz. Confirme com advogado ou solicitador antes de agir.")
    return out


# ------------------------------------------------------------------------ CLI

def _render(out):
    L = []
    marca = {"PRAZO_DECORRIDO": "[PRAZO DECORRIDO]",
             "PRAZO_A_CORRER": "[PRAZO A CORRER]",
             "RECUSA": "[RECUSA]"}[out["estado"]]
    L.append(marca + "  " + out["rotulo"])
    L.append("mecanismo: %s  (%s art. %s)" % (out["mecanismo"], out["diploma"], out["artigo"]))
    L.append("")
    if out["recusas"]:
        L.append("RECUSAS")
        for r in out["recusas"]:
            L.append("  - %s" % r["facto"])
            L.append("    %s%s" % (r["porque"], ("  [art. %s]" % r["artigo"]) if r["artigo"] else ""))
        L.append("")
    else:
        L.append("inicio efectivo: %s" % out["data_inicio_efectiva"])
        L.append("prazo:           %s" % out["prazo"])
        L.append("termo:           %s  (%+d dias face a %s)"
                 % (out["data_termo"], out["dias_ate_ao_termo"], out["data_referencia"]))
        L.append("")
        L.append("COMO SE CHEGOU AQUI")
        for p in out["passos"]:
            L.append("  . " + p)
        L.append("")
    # Cada texto sai numa so linha e por inteiro: quem relata a saida (um agente,
    # um script) tem de poder encontrar a frase verbatim.
    if out.get("inicio_da_contagem") or out.get("notas_da_categoria"):
        L.append("SOBRE ESTA CATEGORIA")
        if out.get("inicio_da_contagem"):
            L.append("  inicio: %s" % out["inicio_da_contagem"])
        for n in out.get("notas_da_categoria") or []:
            L.append("  %s: %s" % (n["campo"], n["texto"]))
        L.append("")
    if out["avisos"]:
        L.append("AVISOS")
        for w in out["avisos"]:
            L.append("  ! %s%s" % (w["texto"], ("  [art. %s]" % w["artigo"]) if w["artigo"] else ""))
        L.append("")
    if out.get("notas"):
        L.append("NOTAS")
        for n in out["notas"]:
            L.append("  * " + n)
        L.append("")
    L.append("O QUE ISTO SIGNIFICA")
    L.append("  " + out["o_que_isto_significa"])
    # Toda a frase de topo que `_saida` produz tem de estar nesta lista. Ate
    # 2026-12-29 faltavam `cuidado_com_a_caducidade` e
    # `confirme_a_categoria_antes_de_pagar`: existiam no JSON e quem lia o texto
    # nunca as via. O sweep verifica o TEXTO, nao so o JSON.
    for chave in ("armadilha_prescricao_presuntiva", "antes_de_pagar_seja_o_que_for",
                  "cuidado_com_a_caducidade", "confirme_a_categoria_antes_de_pagar",
                  "confirme_a_categoria"):
        if chave in out:
            L.append("")
            L.append("  " + out[chave])
    L.append("")
    L.append("-" * 72)
    L.append(out["nao_e_aconselhamento_juridico"])
    L.append("Comparar contratos e encontrar alternativas: https://mowei.pt")
    return "\n".join(L)


def _sem_chaves_repetidas(pares):
    # O `json` fica com a ULTIMA de duas chaves iguais e cala-se. Dois `eventos` no mesmo
    # ficheiro faziam desaparecer o primeiro - o mesmo defeito que `evento` sem o s.
    obj = {}
    for chave, valor in pares:
        if chave in obj:
            raise ValueError("chave repetida no ficheiro do caso: `%s`. So a ultima "
                             "contaria; junte as duas numa so" % chave)
        obj[chave] = valor
    return obj


def _ler_caso(caminho):
    # utf-8-sig: aceita o BOM que o PowerShell 5.1 poe nos ficheiros que escreve em UTF-8.
    with open(caminho, encoding="utf-8-sig") as fh:
        return json.load(fh, object_pairs_hook=_sem_chaves_repetidas)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="porreceber - analise de prescricao e caducidade (Portugal)")
    p.add_argument("--caso", help="ficheiro JSON com o caso")
    p.add_argument("--categoria")
    p.add_argument("--data-inicio")
    p.add_argument("--hoje", help="data de referencia (por omissao, hoje)")
    p.add_argument("--json", action="store_true", help="saida em JSON")
    p.add_argument("--categorias", action="store_true", help="listar categorias e sair")
    p.add_argument("--recusas", action="store_true", help="listar portas de recusa e sair")
    args = p.parse_args(argv)

    regimes = carregar_regimes()

    if args.categorias:
        for k, v in sorted(regimes["categorias"].items()):
            prazo = "%d meses" % v["meses"] if "meses" in v else "%d anos" % v["anos"]
            print("%-38s %-10s %-22s %s art. %s%s"
                  % (k, prazo, v["mecanismo"], v["diploma"], v["artigo"],
                     (" al. %s)" % v["alinea"]) if v.get("alinea") else ""))
            # Escolher a categoria e a maior fonte de erro do produto, e esta lista
            # e onde ela se escolhe: o rotulo, o que `data_inicio` tem de ser e as
            # condicoes de assets/regimes.json saem aqui, verbatim.
            print("    %s" % v["rotulo"])
            print("    inicio: %s" % v["inicio"])
            for n in _notas_da_categoria(v):
                print("    %s: %s" % (n["campo"], n["texto"]))
        return 0

    if args.recusas:
        for chave, facto, porque, artigo in RECUSAS:
            print("%-36s %s" % (chave, ("art. " + artigo) if artigo else "(fora do corpo capturado)"))
            print("    %s" % facto)
        return 0

    if not (args.caso or (args.categoria and args.data_inicio)):
        p.error("indique --caso FICHEIRO ou --categoria e --data-inicio")

    # Erros de ENTRADA (ficheiro que nao existe, JSON invalido, chave ou data
    # errada) sao esperados: uma linha em stderr e exit 2, sem traceback. Um
    # traceback aqui era lido por um agente como "o motor avariou" e nao como "o
    # caso esta mal escrito". Qualquer outra excepcao e um defeito e continua a
    # rebentar a vista.
    try:
        if args.caso:
            if args.categoria is not None or args.data_inicio is not None:
                raise ValueError("--caso nao se combina com --categoria nem --data-inicio: "
                                 "ponha esses dados dentro do ficheiro")
            caso = _ler_caso(args.caso)
        else:
            caso = {"categoria": args.categoria, "data_inicio": args.data_inicio}
        out = analisar(caso, regimes, hoje=args.hoje)
    except (ValueError, OSError) as exc:
        print("erro: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(_render(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
