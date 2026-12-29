#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gate do porreceber. Falha fechado.

REGRA DA CASA: um check que nunca foi visto a ficar VERMELHO nao e um check,
e um enfeite. Corra `python scripts/oracle.py --mutation-test` e
`python scripts/sweep.py --self-test` para provar que estes sabem falhar.
"""

import argparse
import datetime as _dt
import io
import itertools
import json
import os
import re
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _HERE)

import prescricao  # noqa: E402
import oracle      # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

RESULTS = []


def check(nome, ok, detalhe=""):
    RESULTS.append((nome, bool(ok), detalhe))
    return bool(ok)


def _ler(*partes):
    with io.open(os.path.join(_ROOT, *partes), encoding="utf-8") as fh:
        return fh.read()


def correr():
    del RESULTS[:]
    regimes = prescricao.carregar_regimes()
    golden = json.loads(_ler("assets", "golden-cases.json"))
    leis = {"cc": _ler("assets", "law", "cc-300-333.md"),
            "l2396": _ler("assets", "law", "lei-23-96.md")}
    texto_lei = leis["cc"] + leis["l2396"]

    # ---- 1. o estatuto existe e esta completo ------------------------------
    arts_cc = set(re.findall(r"### Artigo (3[0-3][0-9])\.º", leis["cc"]))
    check("lei-cc-300-333-completa", len(arts_cc) == 34,
          "%d/34 artigos" % len(arts_cc))
    check("lei-23-96-artigos-1-e-10",
          "### Artigo 10.º" in leis["l2396"] and "### Artigo 1.º" in leis["l2396"])

    # Um artigo capturado tem de ter corpo. Uma captura vazia passaria o check
    # anterior alegremente.
    curtos = [a for a in sorted(arts_cc)
              if len(re.search(r"### Artigo %s\.º[^\n]*\n(.*?)(?=\n###|\n---|\Z)" % a,
                               leis["cc"], re.S).group(1).strip()) < 40]
    check("lei-cc-nenhum-artigo-vazio", not curtos, "vazios: %s" % curtos)

    # ---- 2. cada regime cita um artigo QUE EXISTE nas capturas -------------
    # Sem isto, um regime podia citar um artigo inventado e ninguem daria por ela.
    orfaos = []
    for nome, cat in regimes["categorias"].items():
        art = cat["artigo"]
        alvo = leis["l2396"] if "23/96" in cat["diploma"] else leis["cc"]
        if ("Artigo %s" % art) not in alvo:
            orfaos.append("%s -> %s (%s)" % (nome, art, cat["diploma"]))
    for nome, ev in regimes["eventos"].items():
        if ("Artigo %s" % ev["artigo"]) not in leis["cc"]:
            orfaos.append("evento %s -> %s" % (nome, ev["artigo"]))
    check("regimes-citam-artigos-capturados", not orfaos, "; ".join(orfaos))

    # ---- 3. as duas implementacoes concordam ------------------------------
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok_cross = oracle.crosscheck(regimes)
    check("dual-path-concorda", ok_cross, buf.getvalue().strip().splitlines()[-1:])

    # ---- 4. casos dourados -------------------------------------------------
    falhas_estado, falhas_termo, falhas_mec = [], [], []
    falhas_avisos, falhas_recusas, falhas_conteudo = [], [], []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        exp = c["esperado"]
        if out["estado"] != exp["estado"]:
            falhas_estado.append("%s: %s != %s" % (c["id"], out["estado"], exp["estado"]))
        if "data_termo" in exp and out.get("data_termo") != exp["data_termo"]:
            falhas_termo.append("%s: %s != %s" % (c["id"], out.get("data_termo"), exp["data_termo"]))
        if "mecanismo" in exp and out["mecanismo"] != exp["mecanismo"]:
            falhas_mec.append("%s: %s != %s" % (c["id"], out["mecanismo"], exp["mecanismo"]))

        # Conjunto EXACTO de avisos. Um aviso a mais reprova como um a menos:
        # senao o motor podia deixar de emitir um aviso critico e ficar verde.
        arts_avisados = sorted({w["artigo"].split(".")[0] for w in out["avisos"] if w["artigo"]})
        if arts_avisados != sorted(c["avisos_esperados"]):
            falhas_avisos.append("%s: %s != %s" % (c["id"], arts_avisados, sorted(c["avisos_esperados"])))

        recusas = sorted(r["chave"] for r in out["recusas"])
        if recusas != sorted(c["recusas_esperadas"]):
            falhas_recusas.append("%s: %s != %s" % (c["id"], recusas, sorted(c["recusas_esperadas"])))

        blob = json.dumps(out, ensure_ascii=False)
        em_falta = [a for a in c["deve_conter"] if a not in blob]
        if em_falta:
            falhas_conteudo.append("%s: falta citar %s" % (c["id"], em_falta))

    check("golden-estado", not falhas_estado, "; ".join(falhas_estado))
    check("golden-data-termo", not falhas_termo, "; ".join(falhas_termo))
    check("golden-mecanismo", not falhas_mec, "; ".join(falhas_mec))
    check("golden-avisos-conjunto-exacto", not falhas_avisos, "; ".join(falhas_avisos))
    check("golden-recusas-conjunto-exacto", not falhas_recusas, "; ".join(falhas_recusas))
    check("golden-cita-artigos-obrigatorios", not falhas_conteudo, "; ".join(falhas_conteudo))

    # ---- 5. invariantes de seguranca do produto ---------------------------
    # Estes nao sao sobre aritmetica. Sao sobre o que o utilizador le.

    # (a) O motor NUNCA pode dizer que uma divida esta extinta. Art. 303.o/304.o:
    #     o efeito e uma faculdade de recusa que tem de ser invocada.
    proibidas = re.compile(r"d[ií]vida\s+(est[aá]\s+)?extinta|j[aá]\s+n[aã]o\s+deve|"
                           r"n[aã]o\s+tem\s+de\s+pagar|est[aá]\s+livre\s+da\s+d[ií]vida",
                           re.I)
    maus = []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        if proibidas.search(json.dumps(out, ensure_ascii=False)):
            maus.append(c["id"])
    check("nunca-declara-divida-extinta", not maus, "casos: %s" % maus)

    # (b) Sempre que uma PRESCRICAO aparece decorrida, o art. 304.o n.o 2 TEM de
    #     estar la. E a frase que impede alguem de pagar e perder o dinheiro para
    #     sempre. A caducidade esta fora: extingue o proprio direito, e citar-lhe
    #     o art. 304.o n.o 2 seria uma citacao errada (ver check seguinte).
    sem_aviso = []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        if (out["estado"] == "PRAZO_DECORRIDO"
                and out["mecanismo"] != "caducidade"
                and "304" not in json.dumps(out, ensure_ascii=False)):
            sem_aviso.append(c["id"])
    check("prescricao-decorrida-avisa-sempre-art-304", not sem_aviso, "casos: %s" % sem_aviso)

    # (c) Presuntiva decorrida TEM de avisar da confissao (art. 314.o).
    sem_confissao = []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        if (out["mecanismo"] == "prescricao_presuntiva"
                and out["estado"] == "PRAZO_DECORRIDO"
                and "armadilha_prescricao_presuntiva" not in out):
            sem_confissao.append(c["id"])
    check("presuntiva-avisa-da-confissao", not sem_confissao, "casos: %s" % sem_confissao)

    # (d) A caducidade NUNCA pode ser interrompida (art. 328.o).
    caso_cad = {"categoria": "servico_publico_essencial_diferenca",
                "data_inicio": "2025-11-01",
                "eventos": [{"tipo": "reconhecimento", "data": "2026-02-01"}]}
    sem_ev = {"categoria": "servico_publico_essencial_diferenca", "data_inicio": "2025-11-01"}
    a = prescricao.analisar(caso_cad, regimes, hoje="2026-07-27")
    b = prescricao.analisar(sem_ev, regimes, hoje="2026-07-27")
    check("caducidade-imune-a-interrupcao", a["data_termo"] == b["data_termo"],
          "com evento=%s sem evento=%s" % (a["data_termo"], b["data_termo"]))

    # (e) Toda a recusa cita um artigo, ou declara explicitamente que o assunto
    #     esta fora do corpo capturado. Uma recusa sem fundamento e arbitraria.
    sem_fund = [r[0] for r in prescricao.RECUSAS
                if r[3] is None and "fora do corpo" not in r[2] and "arts. 512" not in r[2]]
    check("recusas-tem-fundamento", not sem_fund, "sem artigo: %s" % sem_fund)

    # (f) Facto de recusa desconhecido tem de REBENTAR, nao ser ignorado em silencio.
    #     Um typo em "alta_tensao" nao pode transformar-se numa analise normal.
    try:
        prescricao.analisar({"categoria": "ordinario", "data_inicio": "2020-01-01",
                             "factos": {"alta_tenssao": True}}, regimes, hoje="2026-07-27")
        rebentou = False
    except ValueError:
        rebentou = True
    check("facto-desconhecido-rebenta", rebentou,
          "um typo num facto de recusa passaria despercebido")

    # (g) Categoria desconhecida idem.
    try:
        prescricao.analisar({"categoria": "inventada", "data_inicio": "2020-01-01"},
                            regimes, hoje="2026-07-27")
        rebentou2 = False
    except ValueError:
        rebentou2 = True
    check("categoria-desconhecida-rebenta", rebentou2)

    # ---- 6. honestidade do repositorio ------------------------------------
    check("pontos-cegos-declarados", len(oracle.BLIND_SPOTS) >= 5,
          "%d declarados" % len(oracle.BLIND_SPOTS))
    check("direccao-do-erro-documentada",
          regimes["direccao_do_erro"]["politica"] == "conservadora_para_o_devedor")

    # A verificacao acima so le uma string do JSON. Ficou verde durante as tres
    # violacoes reais da direccao do erro encontradas na revisao de 2026-07-27
    # (accao tempestiva sobre caducidade, requalificacao do art. 311.º perdida na
    # interrupcao seguinte, e a fronteira `>=`). Uma politica declarada e afirmada,
    # nao testada. A que se segue testa COMPORTAMENTO: em cada caso, adiantar o
    # relogio nunca pode transformar DECORRIDO em A_CORRER, e um acto do credor
    # dentro do prazo nunca pode aproximar o termo.
    violacoes = []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        if out["estado"] == "RECUSA":
            continue
        # monotonia no tempo
        base = _dt.date.fromisoformat(c["hoje"])
        antes = prescricao.analisar(c["caso"], regimes,
                                    hoje=(base - _dt.timedelta(days=1)).isoformat())
        if antes["estado"] == "PRAZO_DECORRIDO" and out["estado"] == "PRAZO_A_CORRER":
            violacoes.append("%s: decorrido ontem, a correr hoje" % c["id"])
        # um acto interruptivo do credor dentro do prazo nunca encurta o termo
        if out["mecanismo"] != "caducidade":
            t = _dt.date.fromisoformat(out["data_termo"])
            ini = _dt.date.fromisoformat(out["data_inicio_efectiva"])
            meio = ini + (t - ini) // 2
            comb = dict(c["caso"])
            comb["eventos"] = list(comb.get("eventos") or []) + [
                {"tipo": "reconhecimento", "data": meio.isoformat()}]
            # Desde 2026-12-29 o motor deixa de fora os eventos posteriores a data
            # de referencia. O ponto medio do prazo pode ser posterior a `hoje` (um
            # prazo de 20 anos que comecou ha 5), e nesse caso este teste comparava
            # o caso consigo proprio. Avalia-se na data do acto injectado quando
            # ela e posterior, para que o acto conte sempre.
            alt = prescricao.analisar(comb, regimes,
                                      hoje=max(c["hoje"], meio.isoformat()))
            if alt.get("data_termo") and alt["data_termo"] < out["data_termo"]:
                violacoes.append("%s: reconhecimento a meio ANTECIPOU o termo (%s < %s)"
                                 % (c["id"], alt["data_termo"], out["data_termo"]))
    check("direccao-do-erro-verificada-no-comportamento", not violacoes,
          "; ".join(violacoes))

    # O art. 328.º nao e o unico artigo da caducidade. Se a saida de um caso de
    # caducidade cita o art. 303.º ou o art. 304.º n.º 2 - que sao regras da
    # PRESCRICAO - a citacao esta errada, ainda que o prazo esteja certo.
    ma_citacao = []
    for c in golden["cases"]:
        out = prescricao.analisar(c["caso"], regimes, hoje=c["hoje"])
        if out["mecanismo"] != "caducidade" or out["estado"] != "PRAZO_DECORRIDO":
            continue
        txt = out["o_que_isto_significa"] + out.get("antes_de_pagar_seja_o_que_for", "")
        if "303" in txt.replace("art. 303.º e tem de ser", "") or "304" in txt:
            ma_citacao.append(c["id"])
    check("caducidade-nao-cita-regras-da-prescricao", not ma_citacao,
          "casos: %s" % ma_citacao)

    # ---- 7. revisao de 2026-12-29 -----------------------------------------
    # Cada check abaixo guarda UMA correccao dessa revisao e fica vermelho se ela
    # for revertida. Correm dentro de `_tenta`: o codigo antigo falhava alguns
    # destes casos com KeyError/AttributeError, e uma excepcao a atravessar
    # `correr()` deitava abaixo o gate inteiro (e o mutants.py) em vez de dar um
    # FAIL com nome.
    SPE = "servico_publico_essencial"
    DIF = "servico_publico_essencial_diferenca"

    def _tenta(nome, fn):
        try:
            ok, detalhe = fn()
        except Exception as exc:  # noqa: BLE001 - qualquer excepcao e um FAIL com nome
            ok, detalhe = False, "excepcao %s: %s" % (type(exc).__name__, exc)
        return check(nome, ok, detalhe)

    def _golden_e(extra=()):
        pares = [(c["id"], c["caso"], c["hoje"]) for c in golden["cases"]]
        return pares + list(extra)

    # (C1) Uma chave que o motor nao conhece, ou um contentor do tipo errado, tem
    #      de REBENTAR. `evento` em vez de `eventos` fazia desaparecer um
    #      reconhecimento e a resposta passava de A_CORRER a DECORRIDO.
    def _c1():
        base = {"categoria": SPE, "data_inicio": "2025-01-01"}
        rec = {"tipo": "reconhecimento", "data": "2025-05-01"}
        maus = [
            ("chave `evento`", dict(base, evento=[rec])),
            ("chave `facto`", dict(base, facto={"alta_tensao": True})),
            ("`eventos` que nao e lista", dict(base, eventos=rec)),
            ("`factos` que nao e objecto", dict(base, factos=["alta_tensao"])),
            ("evento que nao e objecto", dict(base, eventos=["reconhecimento"])),
            ("evento com chave `date`",
             dict(base, eventos=[{"tipo": "reconhecimento", "date": "2025-05-01"}])),
            ("caso que nao e objecto", [base]),
        ]
        aceites = []
        for rotulo, caso in maus:
            try:
                prescricao.analisar(caso, regimes, hoje="2025-08-01")
                aceites.append(rotulo)
            except ValueError:
                pass
        # As cinco chaves documentadas continuam aceites, juntas.
        completo = dict(base, eventos=[rec], factos={"alta_tensao": False},
                        ja_pagou_algo=False)
        out = prescricao.analisar(completo, regimes, hoje="2025-08-01")
        ok = not aceites and out.get("data_termo") == "2025-11-01"
        return ok, "aceites em silencio: %s; caso completo -> termo %s" % (
            aceites, out.get("data_termo"))
    _tenta("caso-com-chave-ou-tipo-desconhecido-rebenta", _c1)

    # (C2) Um evento posterior a data de referencia nao pode mexer na resposta.
    #      Um titulo de Maio dava 20 anos a quem perguntava por Fevereiro.
    def _c2():
        base = {"categoria": SPE, "data_inicio": "2025-01-01"}
        futuro = dict(base, eventos=[{"tipo": "titulo_executivo_superveniente",
                                      "data": "2025-05-01"}])
        sem = prescricao.analisar(base, regimes, hoje="2025-02-01")
        com = prescricao.analisar(futuro, regimes, hoje="2025-02-01")
        no_dia = prescricao.analisar(futuro, regimes, hoje="2025-05-01")
        ok = (com["estado"] == sem["estado"] == "PRAZO_A_CORRER"
              and com.get("data_termo") == sem.get("data_termo") == "2025-07-01"
              and not com["avisos"]
              and any("2025-05-01" in n for n in com.get("notas", []))
              and any("2025-05-01" in ln for ln in prescricao._render(com).splitlines()
                      if ln.startswith("  * "))
              # no proprio dia o evento JA aconteceu e conta
              and no_dia.get("data_termo") == "2045-05-01")
        return ok, "antes do evento: %s/%s notas=%d; no dia: %s" % (
            com["estado"], com.get("data_termo"), len(com.get("notas", [])),
            no_dia.get("data_termo"))
    _tenta("evento-posterior-a-data-de-referencia-nao-conta", _c2)

    # (N1) O TEXTO tem de trazer todas as frases de topo que o JSON traz. Faltavam
    #      `cuidado_com_a_caducidade` e `confirme_a_categoria_antes_de_pagar`: um
    #      check que so le o JSON nao ve o que o utilizador nao ve.
    def _n1():
        chaves = ("o_que_isto_significa", "armadilha_prescricao_presuntiva",
                  "antes_de_pagar_seja_o_que_for", "cuidado_com_a_caducidade",
                  "confirme_a_categoria_antes_de_pagar", "confirme_a_categoria")
        vistas, falta = set(), []
        for cid, caso, hoje in _golden_e():
            out = prescricao.analisar(caso, regimes, hoje=hoje)
            txt = prescricao._render(out)
            for k in chaves:
                if k in out:
                    vistas.add(k)
                    if out[k] not in txt:
                        falta.append("%s: %s" % (cid, k))
            for w in out["avisos"]:
                if w["texto"] not in txt:
                    falta.append("%s: aviso art. %s" % (cid, w["artigo"]))
            for r in out["recusas"]:
                if r["porque"] not in txt:
                    falta.append("%s: recusa %s" % (cid, r["chave"]))
        # Sem isto o check passava no dia em que nenhum caso dourado exercitasse a frase.
        nunca = [k for k in chaves if k not in vistas]
        return not falta and not nunca, "fora do texto: %s; nunca exercitadas: %s" % (
            falta[:6], nunca)
    _tenta("texto-imprime-todas-as-frases-do-json", _n1)

    # (N2 + armadilha do N1) Um caso de CADUCIDADE a correr fala de caducidade
    #      (arts. 328.º e 331.º) e de mais nada: nem "reinicia a contagem" (arts.
    #      325.º/326.º), nem o aviso de pagamento irrepetivel do art. 304.º n.º 2.
    #      E `confirme_a_categoria_antes_de_pagar`, que cita o art. 304.º n.º 2, nao
    #      existe em NENHUMA saida de caducidade, corra ou nao o prazo.
    def _n2():
        da_prescricao = re.compile(r"\b(303|304|325|326)\.º")
        extra = [
            ("sintetico-sem-eventos", {"categoria": DIF, "data_inicio": "2025-01-01"},
             "2025-02-01"),
            ("sintetico-com-reconhecimento",
             {"categoria": DIF, "data_inicio": "2025-01-01",
              "eventos": [{"tipo": "reconhecimento", "data": "2025-01-15"}]}, "2025-02-01"),
        ]
        maus, a_correr = [], 0
        for cid, caso, hoje in _golden_e(extra):
            out = prescricao.analisar(caso, regimes, hoje=hoje)
            if out["mecanismo"] != "caducidade":
                continue
            if ("confirme_a_categoria_antes_de_pagar" in out
                    or "antes_de_pagar_seja_o_que_for" in out):
                maus.append("%s: traz frase do art. 304.º" % cid)
            if out["estado"] != "PRAZO_A_CORRER":
                continue
            a_correr += 1
            tudo = json.dumps(out, ensure_ascii=False) + "\n" + prescricao._render(out)
            m = da_prescricao.search(tudo)
            if m:
                maus.append("%s: cita o art. %s" % (cid, m.group(0)))
            significa = out["o_que_isto_significa"]
            if "328.º" not in significa or "331.º" not in significa:
                maus.append("%s: nao explica os arts. 328.º/331.º" % cid)
        return a_correr >= 2 and not maus, "%d casos a correr; %s" % (a_correr, maus)
    _tenta("caducidade-a-correr-fala-de-caducidade", _n2)

    # (N5) Um reconhecimento POSTERIOR ao termo de um prazo de caducidade nao pode
    #      ser descrito como possivelmente impeditivo: o art. 331.º n.º 1 so da
    #      efeito impeditivo ao acto praticado dentro do prazo. Dentro do prazo, o
    #      aviso de questao em aberto (art. 331.º n.º 2) mantem-se.
    def _n5():
        def corre(data):
            return prescricao.analisar(
                {"categoria": DIF, "data_inicio": "2025-01-01",
                 "eventos": [{"tipo": "reconhecimento", "data": data}]},
                regimes, hoje="2025-09-01")
        tarde, a_tempo = corre("2025-08-01"), corre("2025-03-01")
        dito = " ".join([w["texto"] for w in tarde["avisos"]] + tarde.get("passos", []))
        # O acto tardio nao impede; se vale como RENUNCIA (art. 330.º n.º 1) fica dito
        # que e questao por decidir. So no tardio.
        ok = (["330.º n.º 1" in w["texto"] for w in tarde["avisos"] + a_tempo["avisos"]]
              == [True, False]
              and tarde["estado"] == a_tempo["estado"] == "PRAZO_DECORRIDO"
              and tarde.get("data_termo") == a_tempo.get("data_termo") == "2025-07-01"
              and [w["artigo"] for w in tarde["avisos"]] == ["331.º n.º 1"]
              and "IMPECA" not in dito and "possivel efeito impeditivo" not in dito
              and [w["artigo"] for w in a_tempo["avisos"]] == ["331.º n.º 2"])
        return ok, "tardio: %s; a tempo: %s" % (
            [w["artigo"] for w in tarde["avisos"]], [w["artigo"] for w in a_tempo["avisos"]])
    _tenta("caducidade-reconhecimento-tardio-nao-e-impeditivo", _n5)

    # (N7) `ja_pagou_algo: true` num servico publico essencial nao pode dar a
    #      resposta do n.º 1 em silencio: a factura paga a menos e o n.º 2. O motor
    #      avisa e NAO decide (o estado e o termo nao mudam).
    def _n7():
        base = {"categoria": SPE, "data_inicio": "2025-01-01"}

        def do_n2(out):
            return [w["texto"] for w in out["avisos"]
                    if (w["artigo"] or "").startswith("10.º n.º 2") and DIF in w["texto"]]
        sim = prescricao.analisar(dict(base, ja_pagou_algo=True), regimes, hoje="2025-02-01")
        nao = prescricao.analisar(dict(base, ja_pagou_algo=False), regimes, hoje="2025-02-01")
        omisso = prescricao.analisar(base, regimes, hoje="2025-02-01")

        # Em qualquer prazo de PRESCRICAO, `true` deixa nota: um pagamento pode ser
        # reconhecimento tacito (art. 325.º n.º 2) e o motor nao o contou. Na
        # caducidade nao: ali o pagamento e o proprio inicio do prazo.
        def nota_325(categoria, pagou):
            out = prescricao.analisar({"categoria": categoria, "data_inicio": "2020-01-01",
                                       "ja_pagou_algo": pagou}, regimes, hoje="2026-07-27")
            return len([n for n in out.get("notas", [])
                        if "ja_pagou_algo" in n and "325.º n.º 2" in n])
        notas = [nota_325(SPE, True), nota_325("juros", True),
                 nota_325("juros", False), nota_325(DIF, True)]
        ok = (notas == [1, 1, 0, 0]
              and len(do_n2(sim)) == 1 and do_n2(sim)[0] in prescricao._render(sim)
              and not do_n2(nao) and not do_n2(omisso)
              and sim["estado"] == nao["estado"] == "PRAZO_A_CORRER"
              and sim.get("data_termo") == nao.get("data_termo") == "2025-07-01")
        return ok, "true: %d aviso(s); false: %d; omisso: %d; termo %s/%s; notas %s" % (
            len(do_n2(sim)), len(do_n2(nao)), len(do_n2(omisso)),
            sim.get("data_termo"), nao.get("data_termo"), notas)
    _tenta("ja-pagou-algo-avisa-do-art-10-n-2", _n7)

    # (N10) O que assets/regimes.json diz sobre a escolha da categoria tem de
    #       chegar ao utilizador VERBATIM, nos tres sitios onde ele olha.
    def _n10():
        campos = ("exige_confirmacao", "cuidado", "nota_condicao", "ressalva",
                  "nota_critica", "nota")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            prescricao.main(["--categorias"])
        lista = buf.getvalue()
        falta, n = [], 0
        for nome, cat in sorted(regimes["categorias"].items()):
            out = prescricao.analisar({"categoria": nome, "data_inicio": "2020-01-01"},
                                      regimes, hoje="2026-07-27")
            no_json = ([x["texto"] for x in out.get("notas_da_categoria", [])]
                       + [out.get("inicio_da_contagem")])
            txt = prescricao._render(out)
            for v in [cat[k] for k in campos if k in cat] + [cat["inicio"]]:
                n += 1
                for onde, presente in (("json", v in no_json), ("texto", v in txt),
                                       ("--categorias", v in lista)):
                    if not presente:
                        falta.append("%s/%s: %s" % (nome, onde, v[:30]))
        return n >= 19 and not falta, "%d textos; em falta: %s" % (n, falta[:6])
    _tenta("notas-da-categoria-visiveis-verbatim", _n10)

    # (N11) O motor nao aplica o art. 279.º al. e). Tem de o DIZER quando o termo
    #       cai a um domingo, fora dos `avisos`, e de o declarar como ponto cego.
    def _n11():
        dom = prescricao.analisar({"categoria": SPE, "data_inicio": "2025-08-01"},
                                  regimes, hoje="2025-09-01")
        seg = prescricao.analisar({"categoria": SPE, "data_inicio": "2025-08-02"},
                                  regimes, hoje="2025-09-01")

        def do_279(out):
            return [n for n in out.get("notas", []) if "279.º" in n and "domingo" in n]
        dia = _dt.date.fromisoformat(dom["data_termo"]).weekday()

        # Logo a seguir ao termo, "decorrido" pode ser falso por forca da al. e): na
        # segunda-feira tem de vir a ressalva, e um mes depois ja nao. O mesmo para um
        # reconhecimento feito nessa segunda-feira, seja qual for a data de referencia.
        def ressalvas(hoje, categoria=SPE, eventos=()):
            out = prescricao.analisar({"categoria": categoria, "data_inicio": "2025-08-01",
                                       "eventos": list(eventos)}, regimes, hoje=hoje)
            return (out["estado"], len([n for n in out["notas"]
                                        if "279.º" in n and "ainda nao ter decorrido" in n]))
        na_segunda = [{"tipo": "reconhecimento", "data": "2026-02-02"}]
        # As duas pontas da janela de 5 dias: 1.º e 5.º dia com ressalva, 6.º sem.
        perto = [ressalvas("2026-02-02"), ressalvas("2026-02-06"),
                 ressalvas("2026-02-07"), ressalvas("2026-03-02"),
                 ressalvas("2026-06-01", SPE, na_segunda),
                 ressalvas("2026-06-01", DIF, na_segunda)]
        ok = (perto == [("PRAZO_DECORRIDO", n) for n in (1, 1, 0, 0, 1, 1)]
              and dom["data_termo"] == "2026-02-01" and dia == 6
              and len(do_279(dom)) == 1 and do_279(dom)[0] in prescricao._render(dom)
              and not do_279(seg) and not dom["avisos"]
              and any("279.º" in b and "domingo" in b for b in oracle.BLIND_SPOTS))
        return ok, "termo %s weekday=%d notas=%d; segunda-feira: %d notas; perto: %s" % (
            dom["data_termo"], dia, len(do_279(dom)), len(do_279(seg)), perto)
    _tenta("termo-ao-domingo-e-assinalado", _n11)

    # (N12) Um erro de ENTRADA na linha de comandos da uma linha em stderr e exit
    #       2 - sem traceback e sem nada em stdout. E `_parse_data` rejeita
    #       datetime, que passava por ser subclasse de date.
    def _n12():
        maus = []
        # Ficheiros de caso escritos numa pasta temporaria, apagada no fim.
        caso_txt = json.dumps({"categoria": SPE, "data_inicio": "2025-01-01"})
        duplo_txt = ('{"categoria": "%s", "data_inicio": "2025-01-01", "eventos": '
                     '[{"tipo": "reconhecimento", "data": "2025-05-01"}], "eventos": []}' % SPE)
        with tempfile.TemporaryDirectory() as tmp:
            bom, duplo = os.path.join(tmp, "bom.json"), os.path.join(tmp, "duplo.json")
            for caminho, texto, cod in ((bom, caso_txt, "utf-8-sig"),
                                        (duplo, duplo_txt, "utf-8")):
                with io.open(caminho, "w", encoding=cod) as fh:
                    fh.write(texto)
            maus.extend(_n12_linha(bom, duplo))
        try:
            prescricao._parse_data(_dt.datetime(2025, 1, 1, 12, 0), "data_inicio")
            maus.append("_parse_data aceitou um datetime")
        except ValueError:
            pass
        return not maus, "; ".join(maus)

    def _n12_linha(bom, duplo):
        maus = []
        # Um BOM (o que o PowerShell 5.1 escreve) nao e um erro do utilizador.
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = prescricao.main(["--caso", bom, "--hoje", "2025-02-01", "--json"])
        if rc != 0 or "2025-07-01" not in out.getvalue():
            maus.append("ficheiro com BOM: rc=%s" % rc)
        for rotulo, argv in (
                ("chave repetida no ficheiro", ["--caso", duplo]),
                ("--caso com --categoria", ["--caso", bom, "--categoria", "ordinario"]),
                ("--hoje vazio",
                 ["--categoria", SPE, "--data-inicio", "2025-01-01", "--hoje", ""]),
                ("categoria desconhecida",
                 ["--categoria", "inventada", "--data-inicio", "2025-01-01"]),
                ("data que nao e ISO", ["--categoria", SPE, "--data-inicio", "01/01/2025"]),
                ("--hoje que nao e data",
                 ["--categoria", SPE, "--data-inicio", "2025-01-01", "--hoje", "amanha"]),
                ("ficheiro que nao existe",
                 ["--caso", os.path.join(_ROOT, "nao-existe", "caso.json")])):
            err, out = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                    rc = prescricao.main(argv)
            except SystemExit as exc:
                rc = "SystemExit(%r)" % (exc.code,)
            except Exception as exc:  # noqa: BLE001 - e exactamente o defeito guardado
                rc = "excepcao %s" % type(exc).__name__
            linhas = [ln for ln in err.getvalue().splitlines() if ln.strip()]
            if rc != 2 or len(linhas) != 1 or out.getvalue().strip():
                maus.append("%s: rc=%s, %d linha(s) em stderr" % (rotulo, rc, len(linhas)))
        return maus
    _tenta("cli-erro-de-entrada-uma-linha-e-exit-2", _n12)

    # Quarta passagem. O percurso normal de uma accao e citacao -> sentenca. O aviso da
    #      citacao ("a data de termo abaixo assume que o processo ja terminou nessa
    #      data") ficava na saida depois de a sentenca mudar essa data, e tambem em
    #      recusas, que nao mostram data nenhuma.
    def _p4_titulo():
        def corre(categoria, hoje, *eventos):
            return prescricao.analisar(
                {"categoria": categoria, "data_inicio": "2025-01-01",
                 "eventos": [{"tipo": t, "data": d} for t, d in eventos]},
                regimes, hoje=hoje)

        def artigos(out):
            return sorted(w["artigo"] for w in out["avisos"])

        def nota_327(out):
            return [n for n in out["notas"] if "327.º n.º 1" in n]
        cit = ("citacao_ou_notificacao", "2025-02-01")
        tit = "titulo_executivo_superveniente"
        # sentenca antes do termo calculado: 20 anos, e o aviso fala do titulo
        cedo = corre(SPE, "2025-09-01", cit, (tit, "2025-03-01"))
        # sentenca depois do termo calculado: recusa, e a nota diz que o prazo pode
        # nem ter comecado a correr
        tarde = corre(SPE, "2026-04-01", cit, (tit, "2026-03-01"))
        # sem processo indicado nao ha nota nenhuma a dar
        sem = corre(SPE, "2026-04-01", (tit, "2026-03-01"))
        # caducidade: recusa com um aviso anterior que tambem falava da "data abaixo"
        cad = corre(DIF, "2025-04-01", ("reconhecimento", "2025-02-01"),
                    ("citacao_ou_notificacao", "2025-03-01"))
        chave = ["titulo_executivo_ou_sentenca_apos_o_prazo"]
        ok = (cedo["estado"] == "PRAZO_A_CORRER" and cedo["data_termo"] == "2045-03-01"
              and artigos(cedo) == ["311.º", "327.º n.º 1"]
              and [r["chave"] for r in tarde["recusas"]] == chave
              and not tarde["avisos"] and len(nota_327(tarde)) == 1
              and nota_327(tarde)[0] in prescricao._render(tarde)
              and [r["chave"] for r in sem["recusas"]] == chave and not nota_327(sem)
              and cad["estado"] == "RECUSA" and artigos(cad) == ["331.º n.º 2"]
              and not any("abaixo" in w["texto"]
                          for o in (cedo, tarde, cad) for w in o["avisos"]))
        return ok, "cedo %s; tarde %s notas=%d; sem processo notas=%d; caducidade %s" % (
            artigos(cedo), artigos(tarde), len(nota_327(tarde)), len(nota_327(sem)),
            artigos(cad))
    _tenta("avisos-nao-falam-de-uma-data-que-ja-nao-e-a-da-saida", _p4_titulo)

    # Um `data_inicio` posterior a data de referencia: o prazo nao "ainda corre", ainda
    #      nem comecou. O motor ja o dizia dos eventos futuros; do inicio, nao.
    def _p4_inicio():
        def notas(hoje):
            out = prescricao.analisar({"categoria": SPE, "data_inicio": "2025-06-02"},
                                      regimes, hoje=hoje)
            return out["estado"], len([n for n in out["notas"] if "`data_inicio`" in n])
        antes, no_dia = notas("2025-06-01"), notas("2025-06-02")
        ok = antes == ("PRAZO_A_CORRER", 1) and no_dia == ("PRAZO_A_CORRER", 0)
        return ok, "antes: %s; no dia: %s" % (antes, no_dia)
    _tenta("data-inicio-futura-e-assinalada", _p4_inicio)

    # Quinta passagem. Uma recusa nao pode negar nem calar um titulo que esta no caso:
    #      um titulo combinado com cada par de outros actos, antes do inicio, dentro do
    #      prazo e depois dele. Toda a recusa traz o aviso urgente.
    # Sexta passagem. O check saltava tudo o que nao fosse recusa, e era la que o titulo se
    #      calava. Agora conta cada caso com titulo, sozinho ou com um ou dois actos, nas
    #      duas ordens do ficheiro. So uma saida nao precisa do texto urgente: a que ainda
    #      corre PORQUE o titulo requalificou o prazo. Essa tem de nomear o titulo num aviso
    #      do art. 311.º.
    # Setima passagem. A recusa por `factos` responde antes de ler os eventos, e calava o
    #      titulo: ver `_p7_factos`, que corre dentro do mesmo check.
    TIT = "titulo_executivo_superveniente"
    DATAS = ("2024-12-01", "2025-02-01", "2025-09-01", "2025-12-01")

    def _corre_eventos(categoria, eventos, hoje):
        return prescricao.analisar(
            {"categoria": categoria, "data_inicio": "2025-01-01",
             "eventos": [{"tipo": t, "data": d} for t, d in eventos]}, regimes, hoje=hoje)

    def _p7_factos():
        """Recusas por `factos`: devolve a lista do que esta mal (vazia = verde)."""
        do_titulo = ("titulo_executivo_ou_sentenca_apos_o_prazo",
                     "titulo_executivo_sobre_prazo_de_caducidade")
        maus = []

        def corre(chaves, eventos, hoje="2025-10-01", categoria=SPE):
            out = prescricao.analisar(
                {"categoria": categoria, "data_inicio": "2025-01-01",
                 "factos": {k: True for k in chaves},
                 "eventos": [{"tipo": t, "data": d} for t, d in eventos]}, regimes, hoje=hoje)
            if (out["estado"] != "RECUSA" or "data_termo" in out
                    or [r["chave"] for r in out["recusas"]] != sorted(chaves)):
                maus.append("%s: estado ou recusas mudaram" % (chaves,))
            return out

        # O texto INTEIRO do aviso, escrito aqui e nao copiado do motor: trocar o artigo,
        # perder um "nao" ou apagar "Nao ignore uma execucao" reprova. A caducidade tem
        # o seu texto (art. 333.º, aplicavel por forca do art. 298.º n.º 2); o art. 303.º
        # e regra da prescricao. Nenhum dos dois diz se a materia e disponivel.
        abertura = ("O caso indica sentenca transitada em julgado ou outro titulo executivo "
                    "(%s). A recusa acima e por outro motivo e NAO lhe retira importancia")
        esperado = {
            SPE: ("303.º", abertura + ": se a prescricao nao foi invocada no processo (art. "
                  "303.º), o decurso do prazo pode ja nao ser oponivel. Nao ignore uma "
                  "execucao. Procure advogado com urgencia."),
            DIF: ("333.º", abertura + ". A caducidade so tem de ser invocada se a materia "
                  "estiver na disponibilidade das partes (art. 333.º n.º 2); se nao estiver, "
                  "o tribunal aprecia-a oficiosamente (n.º 1). O motor nao decide que efeito "
                  "tem o titulo. Nao ignore uma execucao. Procure advogado com urgencia."),
        }
        futuro_nota = ("O evento 'titulo_executivo_superveniente' tem data %s, posterior a "
                       "data de referencia (2025-10-01). Nessa data ainda nao tinha acontecido "
                       "e NAO foi considerado no calculo.")
        ilegivel_nota = ("O caso indica uma sentenca transitada em julgado ou outro titulo "
                         "executivo cuja data nao foi possivel ler. Esse titulo NAO foi "
                         "considerado. Confirme a data do titulo (AAAA-MM-DD).")

        def avisa(out, datas, categoria=SPE):
            # Um so aviso, do artigo do mecanismo, com o texto exacto e visivel no texto.
            artigo, molde = esperado[categoria]
            ws = out["avisos"]
            return (len(ws) == 1 and ws[0]["artigo"] == artigo
                    and ws[0]["texto"] == molde % ", ".join(datas)
                    and ws[0]["texto"] in prescricao._render(out))

        def notas_sao(out, notas):
            # Conjunto EXACTO de notas, cada uma visivel numa linha `  * ` do texto.
            linhas = [ln[4:] for ln in prescricao._render(out).splitlines()
                      if ln.startswith("  * ")]
            return out["notas"] == list(notas) and all(n in linhas for n in notas)

        tit = (TIT, "2025-02-01")
        for categoria, (chave, _, _, _) in itertools.product((SPE, DIF), prescricao.RECUSAS):
            com = corre((chave,), [tit], categoria=categoria)
            if chave in do_titulo:
                # A recusa ja e sobre o titulo: ela propria e urgente, e nenhum aviso pode
                # dizer que o motivo e outro.
                if com["avisos"] or "rocure advogado com urgencia" not in com["recusas"][0]["porque"]:
                    maus.append("%s %s: aviso a mais ou recusa sem urgencia" % (categoria, chave))
            elif not avisa(com, ["2025-02-01"], categoria):
                maus.append("%s %s: titulo calado ou aviso errado" % (categoria, chave))
            if not notas_sao(com, []):
                maus.append("%s %s: nota a mais com titulo legivel" % (categoria, chave))
            # Um titulo que fica de fora nao da aviso, mas nunca sai em silencio: futuro,
            # a nota do caminho dos `eventos`; data ilegivel, uma nota que nao repete o valor.
            for rotulo, eventos, notas in (
                    ("sem eventos", [], []),
                    ("sem titulo", [("citacao_ou_notificacao", "2025-02-01")], []),
                    ("titulo futuro", [(TIT, "2025-10-02")], [futuro_nota % "2025-10-02"]),
                    ("titulo ilegivel", [(TIT, "2025-02-30")], [ilegivel_nota])):
                out = corre((chave,), eventos, categoria=categoria)
                if out["avisos"] or not notas_sao(out, notas):
                    maus.append("%s %s: com %s, avisos %d, notas %s"
                                % (categoria, chave, rotulo, len(out["avisos"]), out["notas"]))
                if rotulo == "titulo ilegivel" and "2025-02-30" in json.dumps(out):
                    maus.append("%s %s: a nota repete a data ilegivel" % (categoria, chave))

        # Uma recusa sobre o titulo ao lado de outra: o aviso continuaria a ser falso.
        for chave in do_titulo:
            if corre(("alta_tensao", chave), [tit])["avisos"]:
                maus.append("alta_tensao + %s: aviso a mais" % chave)
        # Dois titulos e um futuro, fora de ordem: so os dois, por data, e uma nota do
        # futuro. O do proprio dia conta. Nas duas categorias.
        varios = [(TIT, "2025-10-02"), (TIT, "2025-10-01"), tit]
        for categoria in (SPE, DIF):
            out = corre(("alta_tensao",), varios, categoria=categoria)
            if (not avisa(out, ["2025-02-01", "2025-10-01"], categoria)
                    or not notas_sao(out, [futuro_nota % "2025-10-02"])):
                maus.append("%s varios titulos: datas ou notas erradas" % categoria)
        # A data de referencia tambem pode vir como `date` ou por omissao.
        for hoje in (_dt.date(2025, 10, 1), None):
            if not avisa(corre(("alta_tensao",), [tit], hoje=hoje), ["2025-02-01"]):
                maus.append("hoje=%r: titulo calado" % (hoje,))
        # Eventos estragados continuam a nao rebentar e nao escondem o titulo legivel que
        # vem com eles. Os de tipo desconhecido sao ignorados; os cinco TITULOS de data
        # ilegivel dao UMA nota, sem repetir nenhum dos valores recebidos.
        estragados = [("inventado", "2025-02-01"), (None, "2025-02-01"), ([], "2025-02-01"),
                      (TIT, "01/02/2025"), (TIT, "2025-02-30"), (TIT, None), (TIT, 20250201),
                      (TIT, _dt.datetime(2025, 2, 1, 12, 0))]
        so_estragados = corre(("alta_tensao",), estragados)
        if so_estragados["avisos"] or not notas_sao(so_estragados, [ilegivel_nota]):
            maus.append("eventos ilegiveis: avisos %d, notas %s"
                        % (len(so_estragados["avisos"]), so_estragados["notas"]))
        if any(v in " ".join(so_estragados["notas"])
               for v in ("01/02/2025", "2025-02-30", "20250201", "12:00")):
            maus.append("eventos ilegiveis: nota repete o valor recebido")
        com_bom = corre(("alta_tensao",), estragados + [tit])
        if not avisa(com_bom, ["2025-02-01"]) or not notas_sao(com_bom, [ilegivel_nota]):
            maus.append("eventos ilegiveis esconderam o titulo ou perderam a nota")
        return maus

    def _p5_titulo():
        outros = [(t, d) for t in sorted(regimes["eventos"]) if t != TIT for d in DATAS]
        actos = [c for k in (0, 1, 2) for c in itertools.combinations(outros, k)]
        maus = []
        vistos = {"RECUSA": 0, "PRAZO_DECORRIDO": 0, "PRAZO_A_CORRER": 0}
        for categoria, hoje, d_tit, par in itertools.product(
                (SPE, DIF), ("2025-03-01", "2026-03-01", "2046-06-01"), DATAS, actos):
            if d_tit > hoje:
                continue  # ainda nao existe: ver `futuro`, abaixo
            titulo = ((TIT, d_tit),)
            out = _corre_eventos(categoria, par + titulo, hoje)
            vistos[out["estado"]] += 1
            blob = json.dumps(out, ensure_ascii=False)
            if out["estado"] == "PRAZO_A_CORRER" and d_tit >= "2025-01-01":
                dito = any(w["artigo"] == "311.º" and d_tit in w["texto"]
                           for w in out["avisos"])
            else:
                dito = "rocure advogado com urgencia" in blob
            if (not dito or "nao indica sentenca" in blob
                    or _corre_eventos(categoria, titulo + par, hoje) != out):
                maus.append("%s %s titulo %s com %s em %s"
                            % (out["estado"], categoria, d_tit, par, hoje))
        # Um titulo posterior a data de referencia ainda nao existe: nao decide nada.
        futuro = _corre_eventos(SPE, (("citacao_ou_notificacao", "2025-09-01"),
                                      (TIT, "2026-02-01")), "2025-12-01")
        chaves = [r["chave"] for r in futuro["recusas"]]
        por_factos = _p7_factos()
        ok = (vistos["RECUSA"] > 100 and all(vistos.values()) and not maus
              and not por_factos and chaves == ["citacao_posterior_ao_termo_calculado"])
        return ok, "%s; titulo calado: %d %s; titulo futuro: %s; por factos: %d %s" % (
            vistos, len(maus), maus[:2], chaves, len(por_factos), por_factos[:2])
    _tenta("recusa-nunca-cala-um-titulo", _p5_titulo)

    # Actos do mesmo dia: a saida INTEIRA tem de ser igual em qualquer ordem do ficheiro.
    def _p5_ordem():
        maus, n = [], 0
        for categoria, dia, quantos in itertools.product((SPE, DIF), DATAS, (2, 3, 4)):
            for tipos in itertools.combinations(sorted(regimes["eventos"]), quantos):
                saidas = [_corre_eventos(categoria, [(t, dia) for t in ordem], "2026-03-01")
                          for ordem in itertools.permutations(tipos)]
                n += len(saidas)
                if any(s != saidas[0] for s in saidas):
                    maus.append("%s %s %s" % (categoria, dia, tipos))
        return n > 0 and not maus, "%d ordens; diferentes: %d %s" % (n, len(maus), maus[:2])
    _tenta("ordem-do-ficheiro-nao-muda-a-resposta", _p5_ordem)

    # As duas notas da sexta passagem: texto, datas e fronteira. O check `recusa-nunca-cala-um-titulo`
    #      so procura o texto urgente: datas trocadas, um "NAO" a menos ou o artigo errado
    #      passavam-lhe ao lado.
    INVOCAR = ("o tribunal nao conhece da prescricao de oficio, ela tem de ser invocada "
               "(art. 303.º). Nesse caso, procure advogado com urgencia.")

    def _p6_anterior():
        def esperada(titulo):
            return ("O titulo executivo de %s e anterior ao inicio da contagem (2025-01-01) "
                    "e NAO altera o termo calculado. Confirme as duas datas" % titulo)
        maus = []
        # Um titulo, e dois nas duas ordens do ficheiro: uma nota por titulo, com a data
        # dele. Com o prazo a correr e com ele decorrido (longe da janela do art. 279.º).
        for datas in (("2024-12-01",), ("2024-11-05", "2024-12-01"),
                      ("2024-12-01", "2024-11-05")):
            for hoje, estado in (("2025-02-01", "PRAZO_A_CORRER"),
                                 ("2025-08-01", "PRAZO_DECORRIDO")):
                out = _corre_eventos(SPE, [(TIT, d) for d in datas], hoje)
                notas, txt = out["notas"], prescricao._render(out)
                if not (out["estado"] == estado and out["data_termo"] == "2025-07-01"
                        and len(notas) == len(datas)
                        and all(n.startswith(esperada(d)) and n.endswith(INVOCAR)
                                and "nao a ignore" in n and n in txt
                                for n, d in zip(notas, sorted(datas)))):
                    maus.append("%s em %s: %s" % (datas, hoje, notas))
        # No proprio dia do inicio o titulo ja nao e anterior: requalifica, sem esta nota.
        # (O termo, 2045-01-01, e domingo: fica a nota do art. 279.º, que nao fala dele.)
        no_dia = _corre_eventos(SPE, [(TIT, "2025-01-01")], "2025-02-01")
        if (no_dia["data_termo"] != "2045-01-01"
                or any("titulo executivo" in n for n in no_dia["notas"])):
            maus.append("no dia do inicio: %s %s" % (no_dia["data_termo"], no_dia["notas"]))
        return not maus, "; ".join(maus)
    _tenta("nota-do-titulo-anterior-ao-inicio", _p6_anterior)

    def _p6_requalificado():
        dois = [(TIT, "2025-03-01"), (TIT, "2025-06-10")]
        # O reconhecimento separa o termo da data do titulo: sem ele, "titulo + 20 anos" e
        # o termo em vigor sao o mesmo dia.
        com_acto = dois + [("reconhecimento", "2030-01-01")]
        maus = []
        for eventos, hoje, termo, decorrido in (
                (dois, "2025-09-01", "2045-06-10", False),
                (dois, "2045-03-02", "2045-06-10", False),   # ja passou o do 1.º titulo
                (dois, "2045-06-10", "2045-06-10", False),   # o proprio dia do termo
                (dois, "2045-06-11", "2045-06-10", True),
                (com_acto, "2045-06-11", "2050-01-01", False),
                (com_acto, "2050-01-01", "2050-01-01", False),
                (com_acto, "2050-01-02", "2050-01-01", True)):
            esperada = ("O caso tem um titulo executivo (2025-06-10), e o prazo ordinario a "
                        "que ele sujeitou a divida tambem aparenta ter decorrido, em %s. "
                        "Confirme a data do titulo" % termo)
            for ordem in itertools.permutations(eventos):
                out = _corre_eventos(SPE, ordem, hoje)
                # `notas` tem de vir VAZIA enquanto corre: procurar so pelo texto deixava
                # passar uma nota com outra redaccao. Nenhum dos dois termos e domingo.
                notas = out["notas"]
                if decorrido:
                    dela = [n for n in notas if n.startswith(esperada)
                            and n.endswith(INVOCAR) and "nao a ignore" in n]
                    ok = (out["estado"] == "PRAZO_DECORRIDO" and len(dela) == 1
                          and len([n for n in notas if "titulo executivo" in n]) == 1
                          and dela[0] in prescricao._render(out))
                else:
                    ok = out["estado"] == "PRAZO_A_CORRER" and not notas
                if not ok or out["data_termo"] != termo:
                    maus.append("%s em %s: %s %s" % (ordem, hoje, out["data_termo"], notas))
        return not maus, "%d em falta; %s" % (len(maus), maus[:1])
    _tenta("nota-do-titulo-cujo-prazo-ordinario-passou", _p6_requalificado)

    skill = _ler("SKILL.md")

    # A tabela de recusas do SKILL.md tem de dizer o que o motor diz: a linha do titulo
    # fala da nota do art. 327.º n.º 1, a da citacao tardia fala da invocacao (art.
    # 303.º), e a do processo nao afirma que falta uma decisao no caso.
    linhas = {ln.split("`")[1]: ln for ln in skill.splitlines() if ln.startswith("| `")}
    desacordo = [chave for chave, bate in (
        ("titulo_executivo_ou_sentenca_apos_o_prazo", lambda ln: "327.º n.º 1" in ln),
        ("citacao_posterior_ao_termo_calculado", lambda ln: "303.º" in ln),
        ("processo_judicial_ou_arbitral_sem_decisao_final",
         lambda ln: ln and "sem decisão final no caso" not in ln),
    ) if not bate(linhas.get(chave, ""))]
    check("skill-tabela-de-recusas-concorda-com-o-motor", not desacordo,
          "em desacordo: %s" % desacordo)

    for termo, rotulo in (("303", "art-303"), ("304", "art-304"), ("312", "art-312"),
                          ("328", "art-328")):
        check("skill-explica-%s" % rotulo, termo in skill)
    # A versao anterior ancorava a fim de linha (`\s*$`) e portanto deixava passar
    # "Prestamos aconselhamento juridico gratuito." Uma promessa dessas no meio de
    # uma frase e exactamente a forma como ela apareceria.
    # A negacao e o uso NORMAL destas frases neste repositorio ("nao substitui
    # advogado", "isto nao e aconselhamento juridico"). Sem o lookbehind negativo a
    # verificacao acendia-se com o proprio aviso legal - um guarda que reprova o
    # comportamento correcto acaba desligado, e ai deixa de guardar o que interessa.
    NEG = r"(?<!n[aã]o )(?<!n[aã]o o )(?<!n[aã]o a )"
    promessa = re.compile(
        r"(presta\w*|oferec\w*|damos|fornec\w*|garant\w*)[^.\n]{0,40}"
        r"aconselhamento (jur[ií]dico|legal)|"
        + NEG + r"substitui[^.\n]{0,20}(advogad|solicitador)|"
        r"(este|esta)[^.\n]{0,30}\b[eé] aconselhamento jur[ií]dico",
        re.I)
    achados = []
    for f in ("SKILL.md", "README.md", "README.pt.md", "AVISO-FORMAL.md", "DISCLAIMER.md"):
        for m in promessa.finditer(_ler(f)):
            achados.append("%s: %r" % (f, m.group(0)[:70]))
    check("nenhum-documento-promete-aconselhamento", not achados, "; ".join(achados))

    # O AVISO-FORMAL.md conta as portas de recusa por extenso, em PT e EN ("nove" ficou
    # la quando ja eram catorze), e diz que a promessa de privacidade acaba nos scripts.
    # A contagem e confrontada com len(prescricao.RECUSAS); as duas frases tem de existir.
    por_extenso = {
        "pt": dict(zip(("um uma dois duas tres três quatro cinco seis sete oito nove dez "
                        "onze doze treze catorze quatorze quinze dezasseis dezassete "
                        "dezoito dezanove vinte").split(),
                       (1, 1, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 14, 15,
                        16, 17, 18, 19, 20))),
        "en": dict(zip(("one two three four five six seven eight nine ten eleven twelve "
                        "thirteen fourteen fifteen sixteen seventeen eighteen nineteen "
                        "twenty").split(), range(1, 21))),
    }
    aviso_formal = _ler("AVISO-FORMAL.md")
    mal_contado = []
    for lingua, padrao in (("pt", r"\*\*recusa\*\*\s+(\w+)\s+classes"),
                           ("en", r"\*\*refuses\*\*\s+(\w+)\s+classes")):
        mm = re.search(padrao, aviso_formal)
        palavra = mm.group(1).lower() if mm else None
        if por_extenso[lingua].get(palavra) != len(prescricao.RECUSAS):
            mal_contado.append("%s diz %s" % (lingua, palavra or "?"))
    sem_frase = [f for f in ("**A afirmação acaba nos scripts.**",
                             "**That claim stops at the scripts.**") if f not in aviso_formal]
    check("aviso-formal-conta-as-recusas-e-limita-a-privacidade",
          not mal_contado and not sem_frase,
          "o motor tem %d recusas; %s; frases em falta: %s"
          % (len(prescricao.RECUSAS), "; ".join(mal_contado), sem_frase))

    # (N8) O SKILL.md e o que o agente le para montar o ficheiro do `--caso`. O
    #      esquema que la esta tem de ser o do CODIGO: cada chave do caso, cada tipo
    #      de evento e cada chave de recusa, pelo nome exacto e entre acentos graves.
    #      Uma porta de recusa nova que nao chegue ao SKILL.md reprova aqui.
    nomes = (list(prescricao.CHAVES_DO_CASO) + list(prescricao.CHAVES_DO_EVENTO)
             + sorted(regimes["eventos"]) + [r[0] for r in prescricao.RECUSAS]) \
        if hasattr(prescricao, "CHAVES_DO_CASO") else None
    fora = [n for n in nomes if ("`%s`" % n) not in skill] if nomes else ["(sem CHAVES_DO_CASO)"]
    check("skill-documenta-o-esquema-do-caso", not fora, "fora do SKILL.md: %s" % fora)

    # (N15) Os banners diziam 26 verificacoes quando o gate tinha 28. A contagem
    #       esta repetida em nove sitios; cada um e confrontado com a contagem real.
    #       Este check e o do SKILL.md, que vem a seguir, contam-se a si proprios.
    total = len(RESULTS) + 2
    sitios = (
        ("README.md", r"badge/checks-(\d+)-"),
        ("README.md", r"alt=\"(\d+) checks\""),
        ("README.md", r"sweep\.py +# (\d+) checks"),
        ("README.pt.md", r"badge/verifica%C3%A7%C3%B5es-(\d+)-"),
        ("README.pt.md", r"alt=\"(\d+) verificações\""),
        ("README.pt.md", r"sweep\.py +# (\d+) verificações"),
        (os.path.join("docs", "images", "porreceber-wide-light-1k.svg"),
         r">(\d+) verificações<"),
        (os.path.join("docs", "images", "porreceber-wide-dark-1k.svg"),
         r">(\d+) verificações<"),
        (os.path.join(".github", "workflows", "gates.yml"), r"Full gate \((\d+) checks\)"),
    )
    velhos = []
    for ficheiro, padrao in sitios:
        mm = re.search(padrao, _ler(ficheiro))
        if not mm or int(mm.group(1)) != total:
            velhos.append("%s diz %s" % (ficheiro, mm.group(1) if mm else "?"))
    check("documentos-e-banners-contam-os-checks", not velhos,
          "o sweep tem %d; %s" % (total, "; ".join(velhos)))

    # O numero de checks anunciado no SKILL.md tem de bater certo com a realidade.
    # E o check que apanha a documentacao a envelhecer - o defeito que passou
    # despercebido no AoCentimo durante uma sessao inteira.
    m = re.search(r"(\d+)\s+verifica", skill)
    check("skill-conta-os-checks-corretamente", m and int(m.group(1)) == len(RESULTS) + 1,
          "SKILL.md diz %s, o sweep tem %d" % (m.group(1) if m else "?", len(RESULTS) + 1))

    return RESULTS


def _imprimir(res, verboso):
    falhou = 0
    for nome, ok, det in res:
        if ok and not verboso:
            continue
        marca = "PASS" if ok else "FAIL"
        print("%-4s %s" % (marca, nome))
        if not ok and det:
            print("       %s" % (det if isinstance(det, str) else " ".join(map(str, det)))[:400])
        if not ok:
            falhou += 1
    if not verboso:
        falhou = sum(1 for _, ok, _ in res if not ok)
    print()
    print("%d/%d verificacoes passaram" % (len(res) - falhou, len(res)))
    return falhou


def self_test():
    """Prova que o gate sabe ficar VERMELHO. Corrompe, exige falha, restaura."""
    print("--- estado normal ---")
    base = correr()
    n_falhas = sum(1 for _, ok, _ in base if not ok)
    if n_falhas:
        print("SELF-TEST ABORTADO: o gate ja esta vermelho (%d falhas)" % n_falhas)
        return 1
    print("%d/%d verde" % (len(base), len(base)))

    print("--- com a aritmetica corrompida ---")
    orig = prescricao._add_meses
    prescricao._add_meses = lambda d, n: orig(d, n)
    prescricao._add_anos = lambda d, n: orig(d, n * 12 + 1)
    try:
        mut = correr()
        falhas = [n for n, ok, _ in mut if not ok]
    finally:
        prescricao._add_meses = orig
        prescricao._add_anos = lambda d, n: orig(d, n * 12)
    if not falhas:
        print("SELF-TEST FALHOU: o gate ficou verde com a aritmetica corrompida")
        return 1
    print("o gate detectou: %s" % ", ".join(falhas[:6]))

    print("--- restaurado ---")
    fim = correr()
    if any(not ok for _, ok, _ in fim):
        print("SELF-TEST FALHOU: nao restaurou")
        return 1
    print("%d/%d verde de novo" % (len(fim), len(fim)))
    print()
    print("SELF-TEST OK - o gate sabe falhar e sabe voltar a passar")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Gate do porreceber")
    p.add_argument("-v", "--verboso", action="store_true")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args(argv)
    if args.self_test:
        return self_test()
    res = correr()
    return 1 if _imprimir(res, args.verboso) else 0


if __name__ == "__main__":
    sys.exit(main())
