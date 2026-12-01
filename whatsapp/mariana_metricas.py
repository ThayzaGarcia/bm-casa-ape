#!/usr/bin/env python3
"""Métricas da Dra Mariana Lourenço a partir de dados-mariana/whatsapp.db. Horário de Brasília.
No servidor desta instância o campo 'source' das mensagens enviadas vem sempre 'unknown';
'resposta humana' = qualquer envio da clínica que não seja ligação nem mensagem automática do anúncio."""
import json, re, sqlite3, collections, statistics as st
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
D = Path(__file__).parent / "dados-mariana"
db = sqlite3.connect(D / "whatsapp.db")
dt = lambda ms: datetime.fromtimestamp(ms / 1000, BRT)
INICIO = int(datetime(2026, 11, 23, tzinfo=BRT).timestamp() * 1000)
ch = collections.defaultdict(list)
for c, ts, eu, t, raw in db.execute("SELECT chatid, ts_ms, de_mim, texto, raw FROM mensagens WHERE ts_ms>=? ORDER BY ts_ms", (INICIO,)):
    ch[c].append((ts, bool(eu), t or "", json.loads(raw)))
ind = {c: m for c, m in ch.items() if not c.endswith("@g.us")}
FIM = max(x[0] for m in ind.values() for x in m)

AUTO = re.compile(r"Olá! Que bom ter você aqui|Oi! Como podemos ajudar|Bem-vind[oa] à", re.I)
anuncio = lambda x: (not x[1]) and "externalAdReply" in str(x[3].get("content", ""))
humano = lambda x: x[1] and x[3].get("source") != "call_log" and x[3].get("messageType") != "call" and not AUTO.search(x[2])
has = lambda m, rx, eu=True: any(x[1] == eu and re.search(rx, x[2], re.I) for x in m)
tipo = lambda x: x[3].get("messageType")

RX = {
    "boas_vindas": r"Me chamo Aline, faço parte da equipe da Dra Mariana",
    "pede_nome": r"Qual seu nome por gentileza",
    "qualifica": r"o que mais te incomoda",
    "fotos": r"São semelhantes a esses resultados",
    "periodo": r"(Qual melhor período|manhã ou à tarde)",
    "pagamento": r"(chave pix ou link de cartão|chave PIX para pagamento)",
    "pix": r"chave PIX para pagamento",
    "maps": r"maps\.app\.goo\.gl",
    "confirma_vespera": r"Passando para confirmar (seu retorno|a sua consulta|sua consulta)",
    "confirmacao": r"Obrigada pela sua confirmação",
    "vagas": r"Estou fechando a agenda do mês",
    "sem_retorno": r"Como não tive mais retorno seu",
    "impedindo": r"o que está te impedindo de seguir",
    "analisar": r"conseguiu analisar os procedimentos",
    "manutencao": r"festas de final de ano|manutenção",
    "pos_proc": r"primeira noite após o procedimento|como foi sua primeira noite",
    "cidade": r"(Você é de qual cidade|de qual cidade)",
}
PV = re.compile(r"\b(valor|valores|quanto|custa|custo|pre[çc]o|preços|investimento|pagar|tem custo|orçamento)", re.I)
VENDEDOR = re.compile(r"agente de ia|parceria|nossa (empresa|ag[êe]ncia)|tr[áa]fego pago|nossos servi[çc]os", re.I)

def chegada(m):
    a = [x[0] for x in m if not x[1]]
    return min(a) if a else None
# expediente observado: seg-sex 8h-20h, sáb 8h-14h
def util(d): return (d.weekday() < 5 and 8 <= d.hour < 20) or (d.weekday() == 5 and 8 <= d.hour < 14)

leads = {c: m for c, m in ind.items() if (any(anuncio(x) for x in m) or has(m, RX["boas_vindas"]))
         and not VENDEDOR.search(" ".join(x[2] for x in m if not x[1]))}
res = {"chats_com_msgs": len(ch), "individuais": len(ind), "grupos": len(ch) - len(ind),
       "msgs_individuais": {"cliente": sum(1 for m in ind.values() for x in m if not x[1] and tipo(x) != "call"),
                             "clinica": sum(1 for m in ind.values() for x in m if x[1] and tipo(x) != "call")},
       "leads": len(leads), "leads_anuncio": sum(1 for m in leads.values() if any(anuncio(x) for x in m)),
       "leads_sem_marca": sum(1 for m in leads.values() if not any(anuncio(x) for x in m)),
       "conversas_so_da_clinica": sum(1 for m in ind.values() if all(x[1] for x in m)),
       "janela": [dt(min(x[0] for m in ch.values() for x in m if x[0] >= INICIO)).isoformat(), dt(FIM).isoformat()]}
res["leads_por_dia"] = sorted(collections.Counter(dt(chegada(m)).strftime("%d/%m") for m in leads.values() if chegada(m)).items())
res["anuncios"] = collections.Counter((re.search(r"'(?:sourceURL|sourceUrl)': '([^']+)'", str(x[3].get("content", ""))) or [0, "?"])[1].split("/p/")[-1].strip("/")
                                      for m in leads.values() for x in m if anuncio(x)).most_common()

# 1ª mensagem do lead de anúncio é pergunta de valor?
pv_ini = 0
for m in leads.values():
    a = [x for x in m if anuncio(x)]
    if a and PV.search(a[0][2]): pv_ini += 1
res["leads_anuncio_1a_msg_pergunta_valor"] = pv_ini

# velocidade
esp = []; fora = 0; sem = 0
for c, m in leads.items():
    t0 = chegada(m)
    if t0 is None: continue
    d0 = dt(t0); u = util(d0); fora += (not u)
    h = [x for x in m if humano(x) and x[0] >= t0]
    if not h: sem += 1; continue
    esp.append(((h[0][0] - t0) / 60000, u))
v = [e for e, _ in esp]
med = lambda z: round(st.median(z), 1) if z else None
res["resp"] = {"n": len(v), "sem_resposta": sem, "leads_fora_do_expediente": fora, "mediana_min": med(v),
    "mediana_expediente_min": med([e for e, u in esp if u]), "mediana_fora_min": med([e for e, u in esp if not u]),
    "faixas": {"ate_5min": sum(e <= 5 for e in v), "5_a_60": sum(5 < e <= 60 for e in v), "1_a_12h": sum(60 < e <= 720 for e in v),
               "12_a_24h": sum(720 < e <= 1440 for e in v), "mais_24h": sum(e > 1440 for e in v)}}
res["envios_por_dia_semana"] = dict(collections.Counter(dt(x[0]).weekday() for m in ind.values() for x in m if humano(x)))

# funil
def estagios(m):
    t_q = [x[0] for x in m if x[1] and re.search(RX["qualifica"], x[2], re.I)]
    resp = bool(t_q) and any((not x[1]) and x[0] > t_q[0] and tipo(x) != "call" for x in m)
    ixp = [i for i, x in enumerate(m) if x[1] and re.search(RX["pagamento"], x[2], re.I)]
    comp = bool(ixp) and any((not x[1]) and tipo(x) in ("ImageMessage", "DocumentMessage") for x in m[ixp[-1] + 1:ixp[-1] + 30])
    return {"resp": resp, "fotos": has(m, RX["fotos"]), "periodo": has(m, RX["periodo"]), "pagamento": bool(ixp), "pago": comp}
fun = collections.Counter(); fm = collections.Counter(); stt = collections.Counter()
for c, m in leads.items():
    e = estagios(m); fun["leads"] += 1
    for k, val in e.items(): fun[k] += val
    t0 = chegada(m)
    if t0 and t0 <= FIM - 48 * 3600000:
        fm["leads"] += 1
        for k, val in e.items(): fm[k] += val
    ult = max((x[0] for x in m if not x[1]), default=0)
    if e["pago"]: stt["comprovante enviado"] += 1
    elif FIM - ult <= 48 * 3600000: stt["em conversa (atividade do contato nas últimas 48 h)"] += 1
    else: stt["parado (sem atividade do contato há mais de 48 h)"] += 1
res["funil"] = dict(fun); res["funil_maduros_48h"] = dict(fm); res["situacao_no_fim"] = dict(stt)

# valor: quem perguntou e como foi respondido
pv = rv_txt = rv_aud = rv_none = 0
for m in leads.values():
    q = [i for i, x in enumerate(m) if (not x[1]) and PV.search(x[2])]
    if not q: continue
    pv += 1
    depois = m[q[0] + 1:]
    if any(x[1] and re.search(r"R\$ ?\d", x[2]) for x in depois): rv_txt += 1
    elif any(x[1] and tipo(x) == "AudioMessage" for x in depois): rv_aud += 1
    else: rv_none += 1
res["perguntaram_valor"] = {"leads": pv, "valor_em_texto_depois": rv_txt, "so_audio_depois": rv_aud, "sem_valor_nem_audio": rv_none}
# sinais de agendamento fechado (texto da clínica)
AG = re.compile(r"(agendei|agendad[oa]|marcad[oa] (para|pra)|reservad[oa]|horário (está|ficou)|ficou marcad|te espero|aguardamos você)", re.I)
res["leads_com_texto_de_agendamento"] = sum(1 for m in leads.values() if any(x[1] and AG.search(x[2]) for x in m))

# roteiro
bv = {c: m for c, m in leads.items() if has(m, RX["boas_vindas"])}
res["leads_com_boas_vindas"] = len(bv)
res["roteiro_aderencia"] = {k: sum(has(m, RX[k]) for m in bv.values()) for k in ["pede_nome", "qualifica", "fotos", "cidade", "periodo", "pagamento", "pix", "maps"]}
res["audios"] = {"clinica": sum(1 for m in ind.values() for x in m if x[1] and tipo(x) == "AudioMessage"),
                 "cliente": sum(1 for m in ind.values() for x in m if (not x[1]) and tipo(x) == "AudioMessage"),
                 "clinica_total_msgs": res["msgs_individuais"]["clinica"]}
# 1ª resposta somente com áudio?
so_audio = tot_resp = 0
for m in leads.values():
    t0 = chegada(m)
    h = [x for x in m if humano(x) and x[0] >= (t0 or 0)][:3]
    if h: tot_resp += 1; so_audio += all(tipo(x) == "AudioMessage" for x in h)
res["leads_cujas_3_primeiras_respostas_sao_so_audio"] = {"n": so_audio, "de": tot_resp}

# em massa: vagas / sem retorno
mass = {}
for k in ["vagas", "sem_retorno", "impedindo", "analisar", "manutencao"]:
    env = resp = 0; dias = collections.Counter()
    for m in ind.values():
        ix = [i for i, x in enumerate(m) if x[1] and re.search(RX[k], x[2], re.I)]
        if not ix: continue
        env += 1; dias[dt(m[ix[0]][0]).strftime("%d/%m")] += 1
        resp += any((not y[1]) and y[0] > m[ix[0]][0] and tipo(y) != "call" for y in m[ix[0] + 1:])
    mass[k] = {"enviadas": env, "responderam": resp, "por_dia": sorted(dias.items())}
res["reativacao_em_massa"] = mass
# das conversas "só da clínica", quantas receberam a mensagem das 3 vagas
res["so_clinica_com_vagas"] = sum(1 for m in ind.values() if all(x[1] for x in m) and has(m, RX["vagas"]))

# confirmações de véspera / consultas
conf = collections.Counter()
for m in ind.values():
    for i, x in enumerate(m):
        if x[1] and re.search(RX["confirma_vespera"], x[2], re.I):
            conf["enviadas"] += 1
            r = [y for y in m[i + 1:i + 6] if not y[1] and tipo(y) != "call"]
            if not r: conf["sem resposta (nas 5 msgs seguintes)"] += 1
            elif any(re.search(r"cancel|remarc|não (vou|consigo|poderei)|desmarc|imprevisto", y[2].lower()) for y in r): conf["cancelou ou pediu remarcação"] += 1
            else: conf["respondeu (texto ou áudio)"] += 1
res["confirmacoes_vespera"] = dict(conf)
res["confirmacao_recebida_agradecida"] = sum(has(m, RX["confirmacao"]) for m in ind.values())
res["pos_procedimento"] = {"enviadas": sum(has(m, RX["pos_proc"]) for m in ind.values())}

# cidade
cid = collections.Counter()
for m in bv.values():
    ix = [i for i, x in enumerate(m) if x[1] and re.search(RX["cidade"], x[2], re.I)]
    if not ix: continue
    r = " ".join(x[2].lower() for x in m[ix[0] + 1:] if not x[1])[:60]
    if r.strip(): cid["Belém e região" if re.search(r"bel[ée]m|ananindeua|marituba|benevides", r) else "outra cidade"] += 1
res["cidade_informada"] = dict(cid)

# momento do agendamento
def prim(m, rx, depois=0):
    r = [x for x in m if x[1] and x[0] >= depois and re.search(rx, x[2], re.I)]
    return r[0] if r else None
t_pf, t_fp, t_cp, t_cp_exp, mesmo = [], [], [], [], 0
for m in leads.values():
    t0 = chegada(m)
    if t0 is None: continue
    q = prim(m, RX["qualifica"], t0); f = prim(m, RX["fotos"], t0); p = prim(m, RX["periodo"], t0)
    if q: t_pf.append((q[0] - t0) / 60000)
    if f and p and p[0] >= f[0]: t_fp.append((p[0] - f[0]) / 60000)
    if p:
        t_cp.append((p[0] - t0) / 60000); mesmo += dt(p[0]).date() == dt(t0).date()
        if util(dt(t0)): t_cp_exp.append((p[0] - t0) / 60000)
res["momento_agendamento"] = {"min_ate_pergunta_da_queixa_mediana": med(t_pf), "n_queixa": len(t_pf),
    "min_fotos_ate_periodo_mediana": med(t_fp), "n_fotos_periodo": len(t_fp),
    "min_contato_ate_periodo_mediana": med(t_cp), "n_periodo": len(t_cp), "periodo_no_mesmo_dia": mesmo,
    "min_contato_ate_periodo_no_expediente_mediana": med(t_cp_exp), "n_periodo_expediente": len(t_cp_exp)}

# saudação por horário e resposta após fotos
ok = bad = 0
for m in ind.values():
    for x in m:
        mm = re.match(r"Olá,? (bom dia|boa tarde|boa noite)", x[2], re.I) if x[1] else None
        if not mm: continue
        h = dt(x[0]).hour; g = mm.group(1).lower()
        certo = (g == "bom dia" and h < 12) or (g == "boa tarde" and 12 <= h < 18) or (g == "boa noite" and h >= 18)
        ok += certo; bad += (not certo)
res["saudacao_por_horario"] = {"coerente": ok, "incoerente": bad}
f_env = f_resp = 0
for m in ind.values():
    ix = [i for i, x in enumerate(m) if x[1] and re.search(RX["fotos"], x[2])]
    if ix:
        f_env += 1; f_resp += any((not y[1]) and tipo(y) != "call" for y in m[ix[0] + 1:])
res["apos_fotos_de_resultado"] = {"enviadas": f_env, "responderam": f_resp}
res["conversas_truncadas_400"] = sum(1 for m in ch.values() if len(m) >= 400)


# ===== análise completa =====
def ad_id(x):
    r = re.search(r"'(?:sourceURL|sourceUrl)': '([^']+)'", str(x[3].get("content", "")))
    return (r.group(1) if r else "?").split("/p/")[-1].strip("/")
cri = collections.defaultdict(lambda: collections.Counter())
for c, m in leads.items():
    a = [ad_id(x) for x in m if anuncio(x)]
    if not a: continue
    k = a[0]; e = estagios(m); cri[k]["leads"] += 1
    for kk in ("resp", "fotos", "periodo"): cri[k][kk] += e[kk]
    cri[k]["valor"] += any((not x[1]) and PV.search(x[2]) for x in m)
res["por_anuncio"] = sorted([{"anuncio": k, **dict(v)} for k, v in cri.items()], key=lambda z: -z["leads"])[:8]

# carga de áudio por lead
def seg(x):
    c = x[3].get("content")
    if isinstance(c, str):
        try:
            import ast; c = ast.literal_eval(c)
        except Exception: c = {}
    return int((c or {}).get("seconds") or 0)
aud_n, aud_s = [], []
for m in leads.values():
    a = [x for x in m if x[1] and tipo(x) == "AudioMessage"]
    aud_n.append(len(a)); aud_s.append(sum(seg(x) for x in a))
res["audio_por_contato"] = {"mediana_audios": med(aud_n), "media_audios": round(sum(aud_n) / len(aud_n), 1),
    "mediana_segundos": med(aud_s), "media_minutos": round(sum(aud_s) / len(aud_s) / 60, 1),
    "contatos_com_3_ou_mais_audios": sum(n >= 3 for n in aud_n), "contatos_sem_audio": sum(n == 0 for n in aud_n), "total_contatos": len(aud_n)}
allaud = [seg(x) for m in ind.values() for x in m if x[1] and tipo(x) == "AudioMessage" and seg(x)]
res["audio_clinica_duracao_s"] = {"n": len(allaud), "mediana": med(allaud), "media": round(sum(allaud) / len(allaud), 1), "total_min": round(sum(allaud) / 60)}

# chegada por hora (contatos novos) x envios da clínica por hora (seg-sáb)
ch_h = collections.Counter(dt(chegada(m)).hour for m in leads.values() if chegada(m))
env_h = collections.Counter(dt(x[0]).hour for m in ind.values() for x in m if humano(x) and dt(x[0]).weekday() < 6)
res["contatos_por_hora"] = {h: ch_h.get(h, 0) for h in range(24)}
res["envios_clinica_por_hora_seg_sab"] = {h: env_h.get(h, 0) for h in range(24)}
res["contatos_por_dia_semana"] = dict(collections.Counter(dt(chegada(m)).weekday() for m in leads.values() if chegada(m)))

# contatos sem resposta da clínica (última msg do contato há mais de 24 h)
sr = []
for c, m in leads.items():
    ult = [x for x in m if not x[1] and tipo(x) != "call"]
    if not ult: continue
    u = ult[-1]
    if FIM - u[0] > 24 * 3600000 and not any(x[1] and x[0] > u[0] for x in m):
        sr.append((c, u))
res["sem_resposta_da_clinica_24h"] = {"contatos": len(sr), "ultima_msg_era_pergunta_de_valor": sum(1 for c, u in sr if PV.search(u[2])),
                                      "ultima_msg_era_audio": sum(1 for c, u in sr if tipo(u) == "AudioMessage")}

# interesses e cidades citados pelo contato
TOP = {"harmonização facial": r"harmoniza", "botox / toxina": r"botox|toxina", "preenchimento": r"preenchi", "lábios": r"l[áa]bio",
       "olheiras": r"olheira", "mandíbula / queixo / contorno": r"mand[ií]bula|queixo|contorno", "rugas / linhas": r"ruga|linha[s]? de express",
       "flacidez": r"flacid", "bigode chinês": r"bigode", "papada": r"papada", "nariz": r"nariz|rinomodel", "pele / manchas / acne": r"pele|mancha|acne|cicatriz",
       "bioestimulador / colágeno": r"bioestim|col[áa]geno|sculptra|radiesse", "fios": r"\bfios\b|fio de pdo", "primeira vez": r"primeir[ao] (vez|procedimento)|nunca fiz"}
tp = collections.Counter(); n_t = 0
for m in leads.values():
    t = " ".join(x[2].lower() for x in m if not x[1] and not anuncio(x))
    if not t.strip(): continue
    n_t += 1
    for k, rx in TOP.items():
        if re.search(rx, t): tp[k] += 1
res["interesses_citados"] = {"contatos_com_texto": n_t, **dict(tp.most_common())}
cid = collections.Counter()
CIT = re.compile(r"(?:sou d[eao]|moro (?:em|no|na)|estou (?:em|no|na)|aqui (?:em|no|na)|de) ([A-ZÀ-Ú][a-zà-ú]+(?: [A-ZÀ-Ú][a-zà-ú]+)?)")
BEL = re.compile(r"bel[ée]m|ananindeua|marituba|benevides|icoaraci|outeiro|mosqueiro", re.I)
fora = collections.Counter(); bel = 0
for m in leads.values():
    t = " ".join(x[2] for x in m if not x[1] and not anuncio(x))
    if BEL.search(t): bel += 1
    for mm in re.finditer(r"(?:sou d[eao]|moro (?:em|no|na)|estou (?:em|no|na)) ([A-Za-zÀ-ú ]{3,24}?)(?:[,.!?\n]|$| e | mas | porém)", t, re.I):
        nm = mm.group(1).strip().title()
        if nm and not BEL.search(nm): fora[nm] += 1
res["cidades"] = {"mencionam_belem_e_regiao": bel, "outras_cidades_citadas": fora.most_common(12)}

# valores citados pela clínica em texto
vl = collections.Counter(re.findall(r"R\$ ?[\d\.]+(?:,\d{2})?", " ".join(x[2] for m in ind.values() for x in m if x[1])))
res["valores_citados_pela_clinica"] = vl.most_common(8)

# volume
dia = collections.defaultdict(lambda: [0, 0])
for m in ind.values():
    for x in m:
        if tipo(x) == "call": continue
        dia[dt(x[0]).strftime("%d/%m")][int(x[1])] += 1
res["msgs_por_dia_(cliente,clinica)"] = sorted(dia.items())
(D / "mariana_metricas.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str))
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
