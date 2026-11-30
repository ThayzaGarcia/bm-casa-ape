#!/usr/bin/env python3
"""Métricas do Instituto Ceane Baggio a partir de dados-ceane/whatsapp.db. Horário de Brasília."""
import json, re, sqlite3, collections, statistics as st
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
D = Path(__file__).parent / "dados-ceane"
db = sqlite3.connect(D / "whatsapp.db")
dt = lambda ms: datetime.fromtimestamp(ms / 1000, BRT)
INICIO = int(datetime(2026, 11, 23, tzinfo=BRT).timestamp() * 1000)

ch = collections.defaultdict(list)
for c, ts, eu, t, raw in db.execute("SELECT chatid, ts_ms, de_mim, texto, raw FROM mensagens WHERE ts_ms>=? ORDER BY ts_ms", (INICIO,)):
    ch[c].append((ts, bool(eu), t or "", json.loads(raw)))
ind = {c: m for c, m in ch.items() if not c.endswith("@g.us")}

anuncio = lambda x: (not x[1]) and "externalAdReply" in str(x[3].get("content", ""))
humano = lambda x: x[1] and x[3].get("source") in ("web", "android", "ios")
has = lambda m, rx, eu=True: any(x[1] == eu and re.search(rx, x[2], re.I) for x in m)

RX = {
    "boas_vindas": r"Seja muito bem-vind[oa] ao Instituto Ceane",
    "qualifica": r"o que mais te incomoda",
    "cidade": r"(de Chapecó mesmo|mora em outra cidade)",
    "iniciar": r"Podemos iniciar dessa forma",
    "horario": r"(horário vago|tenho .*às \d|Pode ser (na|no) .*\d{2}/\d{2}|Fica bom para você)",
    "valor_consulta": r"investimento de R\$ ?300",
    "taxa": r"taxa de agendamento",
    "pos_pagamento": r"Muito obrigada pela confiança em escolher a Dra",
    "questionario": r"questionário referente à sua consulta",
    "confirma_vespera": r"(Podemos confirmar sua presença|confirmar seu horário|gostaria de confirmar)",
    "confirmado": r"Perfeito, confirmado seu horário",
    "endereco": r"Instituto Ceane Baggio\s+Endereço",
    "reativ1": r"depois não tive mais retorno seu",
    "reativ2": r"realizar os procedimentos ainda é um objetivo",
    "pos_proced": r"Como você está se sentindo com o resultado",
}
# --- leads: anúncio ou boas-vindas
VENDEDOR = re.compile(r"agente de ia|parceria|nossa (empresa|ag[êe]ncia)|tr[áa]fego pago|nossos servi[çc]os", re.I)
leads = {c: m for c, m in ind.items() if (any(anuncio(x) for x in m) or has(m, RX["boas_vindas"]))
         and not VENDEDOR.search(" ".join(x[2] for x in m if not x[1]))}
res = {"chats_com_msgs": len(ch), "individuais": len(ind), "grupos": len(ch) - len(ind), "leads": len(leads),
       "leads_anuncio": sum(1 for m in leads.values() if any(anuncio(x) for x in m)),
       "leads_organicos": sum(1 for m in leads.values() if not any(anuncio(x) for x in m))}
def chegada(m):
    a = [x[0] for x in m if not x[1]]
    return min(a) if a else None
por_dia = collections.Counter(dt(chegada(m)).strftime("%d/%m") for m in leads.values() if chegada(m))
res["leads_por_dia"] = sorted(por_dia.items())
res["origem_anuncios"] = collections.Counter(
    (re.search(r"'(?:sourceURL|sourceUrl)': '([^']+)'", str(x[3].get("content", ""))) or [0, "?"])[1].split("/p/")[-1]
    for m in leads.values() for x in m if anuncio(x)).most_common()

# --- expediente observado (envios humanos por dia da semana/hora)
env = collections.Counter((dt(x[0]).weekday(), dt(x[0]).hour) for m in ind.values() for x in m if humano(x))
res["envios_humanos_por_dia_semana"] = {k: sum(v for (w, h), v in env.items() if w == k) for k in range(7)}
res["envios_humanos_por_hora"] = {h: sum(v for (w, hh), v in env.items() if hh == h and w < 6) for h in range(24)}
def util(d): return (d.weekday() < 5 and 9 <= d.hour < 20) or (d.weekday() == 5 and 9 <= d.hour < 15)

# --- velocidade 1ª resposta humana
esp = []; sem = 0; fora = 0
for c, m in leads.items():
    t0 = chegada(m)
    if t0 is None: continue
    d0 = dt(t0); u = util(d0); fora += (not u)
    h = [x for x in m if humano(x) and x[0] >= t0]
    if not h: sem += 1; continue
    esp.append(((h[0][0] - t0) / 60000, u))
v = sorted(e for e, _ in esp)
res["resp"] = {"n": len(v), "sem_resposta": sem, "mediana_min": round(st.median(v), 1),
    "mediana_expediente_min": round(st.median([e for e, u in esp if u]), 1) if any(u for _, u in esp) else None,
    "mediana_fora_min": round(st.median([e for e, u in esp if not u]), 1) if any(not u for _, u in esp) else None,
    "faixas": {"ate_5min": sum(e <= 5 for e in v), "ate_1h": sum(5 < e <= 60 for e in v), "1_a_12h": sum(60 < e <= 720 for e in v),
               "12_a_24h": sum(720 < e <= 1440 for e in v), "mais_24h": sum(e > 1440 for e in v)},
    "leads_fora_do_expediente": fora}

# --- funil dos leads
fun = collections.OrderedDict((k, 0) for k in ["leads", "responderam_qualificacao", "receberam_horario", "receberam_valor_e_taxa", "pagaram_taxa", "questionario_enviado"])
perdidos = collections.Counter()
for c, m in leads.items():
    fun["leads"] += 1
    t_q = [x[0] for x in m if x[1] and re.search(RX["qualifica"], x[2], re.I)]
    resp_q = bool(t_q) and any((not x[1]) and x[0] > t_q[0] and x[3].get("messageType") not in ("call",) for x in m)
    fun["responderam_qualificacao"] += resp_q
    hor = has(m, RX["horario"]); tx = has(m, RX["taxa"]); qs = has(m, RX["questionario"])
    ixt = [i for i, x in enumerate(m) if x[1] and re.search(RX["taxa"], x[2], re.I)]
    comp = bool(ixt) and any((not x[1]) and x[3].get("messageType") in ("ImageMessage", "DocumentMessage") for x in m[ixt[-1] + 1:ixt[-1] + 30])
    pg = qs or comp
    fun["receberam_horario"] += hor; fun["receberam_valor_e_taxa"] += tx; fun["pagaram_taxa"] += pg; fun["questionario_enviado"] += qs
    if tx and not pg: perdidos["recebeu a taxa e não pagou"] += 1
    elif hor and not tx: perdidos["recebeu horário, não chegou à taxa"] += 1
    elif resp_q and not hor: perdidos["respondeu, não recebeu horário"] += 1
    elif not resp_q and not pg: perdidos["não respondeu à qualificação"] += 1
    if pg: perdidos["_pagou"] += 1
res["funil"] = dict(fun); res["onde_param"] = dict(perdidos)

# objeções após a taxa (respostas de texto do cliente nas próximas mensagens)
obj = collections.Counter()
for c, m in leads.items():
    ix = [i for i, x in enumerate(m) if x[1] and re.search(RX["taxa"], x[2], re.I)]
    if not ix: continue
    _q = has(m, RX["questionario"]); _c = any((not x[1]) and x[3].get("messageType") in ("ImageMessage", "DocumentMessage") for x in m[ix[-1] + 1:ix[-1] + 30])
    if _q or _c: continue
    txt = " ".join(x[2].lower() for x in m[ix[-1] + 1:] if not x[1])
    aud = any((not x[1]) and x[3].get("messageType") == "AudioMessage" for x in m[ix[-1] + 1:])
    if not txt.strip(): obj["audio ou sem resposta" if aud else "sem resposta"] += 1
    elif re.search(r"sinal|perco a taxa|reembols|devol", txt): obj["dúvida/objeção sobre a taxa (sinal)"] += 1
    elif re.search(r"pix|cartão|cartao|link|pagar", txt): obj["questão de forma de pagamento"] += 1
    elif re.search(r"pensar|ver aqui|depois|pra frente|mais pra frente|retorno|aguardar|vou ver|te aviso|te retorno", txt): obj["vai pensar / retorna depois"] += 1
    elif re.search(r"caro|desconto|valor", txt): obj["preço"] += 1
    else: obj["outras respostas"] += 1
res["apos_taxa_sem_pagamento"] = dict(obj)

# --- aderência ao roteiro (entre leads com boas-vindas)
bv = {c: m for c, m in leads.items() if has(m, RX["boas_vindas"])}
res["leads_com_boas_vindas"] = len(bv)
res["roteiro_aderencia"] = {k: sum(has(m, RX[k]) for m in bv.values()) for k in ["qualifica", "cidade", "iniciar", "horario", "valor_consulta", "taxa", "pos_pagamento", "questionario"]}
# boas-vindas antes de o cliente escrever algo além do anúncio?
res["leads_boas_vindas_ja_com_nome_na_msg"] = sum(1 for m in bv.values() if any(re.search(r"\*[A-ZÀ-Ú][a-zà-ú]+\*", x[2]) for x in m if x[1] and re.search(RX["boas_vindas"], x[2])) )

# --- pergunta de valor e cadência de reativação
PV = re.compile(r"\b(valor|quanto|custa|pre[çc]o|investimento|pagar|pagarei|tem custo|é pago|gratuit)", re.I)
pv = rv = 0
for m in bv.values():
    q = [i for i, x in enumerate(m) if (not x[1]) and PV.search(x[2])]
    if not q: continue
    pv += 1
    rv += any(x[1] and re.search(r"R\$ ?300|taxa de agendamento", x[2]) for x in m[q[0] + 1:])
res["perguntaram_valor"] = {"leads": pv, "receberam_valor_depois": rv, "nunca_receberam": pv - rv}
RE = r"depois não tive mais retorno seu|realizar os procedimentos ainda é um objetivo|Passando para retomar nosso contato|Conversamos um pouco mas não tive mais resposta"
fu = collections.Counter(min(sum(1 for x in m if x[1] and re.search(RE, x[2])), 3) for m in bv.values())
res["mensagens_de_reativacao_por_lead"] = dict(sorted(fu.items()))


# --- momento do agendamento e leads "maduros"
FIM = max(x[0] for m in ind.values() for x in m)
def primeiro(m, rx, depois=0):
    r = [x for x in m if x[1] and x[0] >= depois and re.search(rx, x[2], re.I)]
    return r[0] if r else None
def data_ofertada(txt, ref):
    mm = re.search(r"(\d{1,2})/(\d{1,2})", txt)
    if not mm: return None
    try:
        dd = datetime(ref.year, int(mm.group(2)), int(mm.group(1)), tzinfo=BRT)
    except ValueError: return None
    if dd < ref - timedelta(days=1): dd = dd.replace(year=ref.year + 1)
    return (dd.date() - ref.date()).days
t_h, t_tx, t_pg, antec, total_pago = [], [], [], [], []
t_h_exp = []
mesmo_dia = 0; n_h = 0
for c, m in leads.items():
    t0 = chegada(m)
    if t0 is None: continue
    h = primeiro(m, RX["horario"], t0)
    if not h: continue
    n_h += 1; t_h.append((h[0] - t0) / 60000); mesmo_dia += dt(h[0]).date() == dt(t0).date()
    if util(dt(t0)): t_h_exp.append((h[0] - t0) / 60000)
    a = data_ofertada(h[2], dt(h[0]))
    if a is not None and 0 <= a < 120: antec.append(a)
    tx = primeiro(m, RX["taxa"], h[0])
    if tx:
        t_tx.append((tx[0] - h[0]) / 60000)
        pg = [x for x in m if (not x[1]) and x[0] > tx[0] and x[3].get("messageType") in ("ImageMessage", "DocumentMessage")]
        if pg: t_pg.append((pg[0][0] - tx[0]) / 60000); total_pago.append((pg[0][0] - t0) / 3600000)
med = lambda v: round(st.median(v), 1) if v else None
res["momento_agendamento"] = {
    "leads_com_horario_ofertado": n_h,
    "min_ate_horario_mediana": med(t_h), "min_ate_horario_mediana_contato_no_expediente": med(t_h_exp), "n_horario_contato_no_expediente": len(t_h_exp), "horario_no_mesmo_dia": mesmo_dia,
    "min_horario_ate_taxa_mediana": med(t_tx), "n_taxa": len(t_tx),
    "min_taxa_ate_comprovante_mediana": med(t_pg), "n_comprovante": len(t_pg),
    "horas_contato_ate_comprovante_mediana": med(total_pago),
    "antecedencia_dias_do_primeiro_horario": {"n": len(antec), "mediana": med(antec), "ate_2_dias": sum(a <= 2 for a in antec),
                                               "3_a_7": sum(3 <= a <= 7 for a in antec), "mais_7": sum(a > 7 for a in antec)}}
def estagios(m):
    t_q = [x[0] for x in m if x[1] and re.search(RX["qualifica"], x[2], re.I)]
    resp = bool(t_q) and any((not x[1]) and x[0] > t_q[0] for x in m)
    ixt = [i for i, x in enumerate(m) if x[1] and re.search(RX["taxa"], x[2], re.I)]
    comp = bool(ixt) and any((not x[1]) and x[3].get("messageType") in ("ImageMessage", "DocumentMessage") for x in m[ixt[-1] + 1:ixt[-1] + 30])
    return {"resp": resp, "hor": has(m, RX["horario"]), "taxa": bool(ixt), "pago": has(m, RX["questionario"]) or comp}
maduros = {c: m for c, m in leads.items() if chegada(m) and chegada(m) <= FIM - 48 * 3600000}
fm = collections.Counter()
for m in maduros.values():
    e = estagios(m); fm["leads"] += 1
    for k in ("resp", "hor", "taxa", "pago"): fm[k] += e[k]
res["funil_leads_maduros_48h"] = dict(fm)
stt = collections.Counter()
for m in leads.values():
    e = estagios(m)
    ult_cli = max((x[0] for x in m if not x[1]), default=0)
    if e["pago"]: stt["taxa paga"] += 1
    elif FIM - ult_cli <= 48 * 3600000 and (FIM - chegada(m) <= 48 * 3600000 or e["resp"]) : stt["em andamento (atividade nas últimas 48 h)"] += 1
    else: stt["parado (sem atividade do lead há mais de 48 h)"] += 1
res["situacao_dos_leads_no_fim_da_janela"] = dict(stt)
res["leads_com_ligacao"] = sum(any(x[3].get("messageType") == "call" for x in m) for m in leads.values())

# --- confirmações de véspera
conf = collections.Counter()
for c, m in ind.items():
    for i, x in enumerate(m):
        if x[1] and re.search(RX["confirma_vespera"], x[2], re.I) and "lembrar seu horário" in x[2].lower() or (x[1] and "Podemos confirmar sua presença" in x[2]):
            r = [y for y in m[i + 1:i + 8] if not y[1] and y[2]]
            conf["enviadas"] += 1
            if not r: conf["sem resposta (nas 8 msgs seguintes)"] += 1
            elif re.search(r"cancel|remarc|não (vou|consigo|poderei)|nao (vou|consigo)|desmarc|imprevisto", r[0][2].lower() + " " + (r[1][2].lower() if len(r) > 1 else "")): conf["cancelou ou pediu remarcação"] += 1
            else: conf["confirmou"] += 1
res["confirmacoes_vespera"] = dict(conf)
res["confirmados_pela_clinica"] = sum(has(m, RX["confirmado"]) for m in ind.values())

# --- reativação / follow-up
rea = {}
for k in ["reativ1", "reativ2", "pos_proced"]:
    env_, resp_ = 0, 0
    for m in ind.values():
        ix = [i for i, x in enumerate(m) if x[1] and re.search(RX[k], x[2], re.I)]
        if ix:
            env_ += 1; resp_ += any((not y[1]) and y[0] > m[ix[0]][0] and y[2] for y in m[ix[0] + 1:])
    rea[k] = {"enviadas": env_, "responderam": resp_}
res["reativacao"] = rea

# --- volume
dia = collections.defaultdict(lambda: [0, 0])
for c, m in ind.items():
    for x in m:
        if x[3].get("messageType") == "call": continue
        dia[dt(x[0]).strftime("%d/%m")][int(x[1])] += 1
res["msgs_por_dia_(cliente,clinica)"] = sorted(dia.items())
res["msgs_totais_individuais"] = {"cliente": sum(v[0] for v in dia.values()), "clinica": sum(v[1] for v in dia.values())}
res["ligacoes"] = collections.Counter(re.search(r"· (\w+) ·", x[2]).group(1) for m in ind.values() for x in m if x[3].get("messageType") == "call" and re.search(r"· (\w+) ·", x[2])).most_common()
res["audios_enviados_pela_clinica"] = sum(1 for m in ind.values() for x in m if x[1] and x[3].get("messageType") == "AudioMessage")
res["conversas_so_da_clinica"] = sum(1 for m in ind.values() if all(x[1] for x in m))
(D / "ceane_metricas.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str))
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
