"""Gera a apresentação README.md (e os slides em slides/) a partir de gastos.csv.

- gastos.csv é a fonte dos números (o Claude alimenta pelo chat).
- No README.md, o bloco "Anotações" é livre: pode ser editado à mão no GitHub
  e é preservado quando o documento é gerado de novo. O resto é recriado.

Uso:
    python3 gerar.py            # valida e gera
    python3 gerar.py --checar   # só valida
"""

import csv
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

PASTA = Path(__file__).resolve().parent
CSV = PASTA / "gastos.csv"
CONFIG = PASTA / "config.json"
SAIDA = PASTA / "README.md"
SLIDES = PASTA / "slides"
LP_MODELO = PASTA / "lp_modelo.html"
LP = PASTA / "index.html"

COLUNAS = ["id", "data", "pessoa", "categoria", "descricao", "valor",
           "forma_pagamento", "comprovante", "observacao"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun",
         "jul", "ago", "set", "out", "nov", "dez"]
MESES_LONGOS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
                "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Paleta preto / roxo / branco
FUNDO = "#0B0A10"
CARTAO = "#16131F"
LINHA = "#2A2438"
ROXO = "#8B5CF6"
ROXO_CLARO = "#C4B5FD"
BRANCO = "#FFFFFF"
CINZA = "#A39EB3"
FONTE = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"
LARG = 1200

INI_NOTAS = "<!-- ANOTACOES:INICIO — edite à vontade entre estas duas linhas -->"
FIM_NOTAS = "<!-- ANOTACOES:FIM -->"
NOTAS_PADRAO = "_Escreva aqui combinados, lembretes e decisões do grupo._"


# ---------- utilidades ----------

def brl(v: Decimal, centavos=True) -> str:
    fmt = f"{abs(v):,.2f}" if centavos else f"{abs(v):,.0f}"
    s = fmt.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'−' if v < 0 else ''}R$ {s}"


def t(x, y, texto, tam=16, cor=BRANCO, peso=400, ancora="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{FONTE}" font-size="{tam}" '
            f'font-weight="{peso}" fill="{cor}" text-anchor="{ancora}" {extra}>'
            f'{escape(str(texto))}</text>')


def corta(s, n):
    return s if len(s) <= n else s[: n - 1] + "…"


def svg(altura, corpo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARG}" height="{altura}" '
            f'viewBox="0 0 {LARG} {altura}">'
            f'<rect width="{LARG}" height="{altura}" rx="24" fill="{FUNDO}"/>'
            f'{corpo}</svg>\n')


def cabecalho_slide(num, titulo, subtitulo=""):
    s = t(60, 70, f"{num:02d}", 15, ROXO, 700, extra='letter-spacing="3"')
    s += f'<rect x="100" y="63" width="36" height="2" fill="{ROXO}"/>'
    s += t(60, 118, titulo, 38, BRANCO, 700)
    if subtitulo:
        s += t(60, 152, subtitulo, 17, CINZA)
    return s


def vazio(y, altura):
    return (f'<rect x="60" y="{y}" width="{LARG-120}" height="{altura}" rx="16" '
            f'fill="{CARTAO}" stroke="{LINHA}"/>'
            + t(LARG / 2, y + altura / 2 + 6, "Nenhum lançamento ainda", 20, CINZA,
                ancora="middle"))


def passo_bonito(maximo):
    if maximo <= 0:
        return Decimal(100)
    bruto = maximo / 4
    pot = Decimal(10) ** (len(str(int(bruto))) - 1)
    for m in (1, 2, 2.5, 5, 10):
        p = pot * Decimal(str(m))
        if p >= bruto:
            return p
    return pot * 10


# ---------- dados ----------

def carregar():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    linhas, erros = [], []
    with CSV.open(encoding="utf-8", newline="") as f:
        leitor = csv.DictReader(f)
        if leitor.fieldnames != COLUNAS:
            return cfg, [], [f"Cabeçalho do CSV deveria ser: {','.join(COLUNAS)}"]
        ids = set()
        for n, r in enumerate(leitor, start=2):
            p = f"linha {n}"
            try:
                r["id"] = int(r["id"])
                if r["id"] in ids:
                    erros.append(f"{p}: id {r['id']} repetido")
                ids.add(r["id"])
            except ValueError:
                erros.append(f"{p}: id inválido ({r['id']!r})")
            try:
                r["data"] = datetime.strptime(r["data"], "%Y-%m-%d").date()
            except ValueError:
                erros.append(f"{p}: data inválida ({r['data']!r}), use AAAA-MM-DD")
            if r["pessoa"] not in cfg["pessoas"]:
                erros.append(f"{p}: pessoa {r['pessoa']!r} não está em {cfg['pessoas']}")
            if r["categoria"] not in cfg["categorias"]:
                erros.append(f"{p}: categoria {r['categoria']!r} não cadastrada")
            if r["forma_pagamento"] and r["forma_pagamento"] not in cfg["formas_pagamento"]:
                erros.append(f"{p}: forma de pagamento {r['forma_pagamento']!r} não cadastrada")
            if not r["descricao"].strip():
                erros.append(f"{p}: descrição vazia")
            try:
                r["valor"] = Decimal(r["valor"])
                if r["valor"] <= 0:
                    erros.append(f"{p}: valor deve ser positivo")
            except InvalidOperation:
                erros.append(f"{p}: valor inválido ({r['valor']!r}), use ponto: 123.45")
            linhas.append(r)
    return cfg, linhas, erros


# ---------- slides ----------

def slide_capa(linhas, total, agora):
    s = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
         f'<stop offset="0" stop-color="#2A1550"/><stop offset="1" stop-color="{FUNDO}"/>'
         f'</linearGradient></defs>'
         f'<rect width="{LARG}" height="460" rx="24" fill="url(#g)"/>'
         f'<circle cx="1060" cy="90" r="190" fill="{ROXO}" opacity="0.10"/>'
         f'<circle cx="1110" cy="380" r="120" fill="{ROXO}" opacity="0.08"/>')
    s += t(70, 92, "TIKTOK SHOP", 15, ROXO_CLARO, 700, extra='letter-spacing="5"')
    s += t(70, 150, "Controle de Gastos", 54, BRANCO, 800)
    s += t(70, 186, "Pardinho · Luan · Felipe", 20, CINZA)
    s += t(70, 268, "TOTAL INVESTIDO", 14, ROXO_CLARO, 700, extra='letter-spacing="3"')
    s += t(70, 340, brl(total), 72, BRANCO, 800)
    if linhas:
        datas = [r["data"] for r in linhas]
        periodo = (f"desde {min(datas):%d/%m/%Y}" if min(datas) == max(datas)
                   else f"{min(datas):%d/%m/%Y} a {max(datas):%d/%m/%Y}")
        info = f"{len(linhas)} lançamento{'s' if len(linhas) != 1 else ''}  ·  {periodo}"
    else:
        info = "Nenhum lançamento ainda"
    s += t(70, 384, info, 18, CINZA)
    s += t(70, 426, f"Atualizado em {agora}", 14, "#6F6883")
    return svg(460, s)


def slide_pessoas(cfg, linhas):
    pessoas, cores = cfg["pessoas"], cfg["cores"]
    tot = {p: Decimal(0) for p in pessoas}
    qtd = {p: 0 for p in pessoas}
    ult = {}
    for r in linhas:
        tot[r["pessoa"]] += r["valor"]
        qtd[r["pessoa"]] += 1
        ult[r["pessoa"]] = max(ult.get(r["pessoa"], r["data"]), r["data"])
    s = cabecalho_slide(2, "Quanto cada um colocou")
    n = len(pessoas)
    gap = 24
    w = (LARG - 120 - gap * (n - 1)) / n
    maior = max(tot.values()) if linhas else Decimal(0)
    for i, p in enumerate(pessoas):
        x = 60 + i * (w + gap)
        y = 190
        s += f'<rect x="{x}" y="{y}" width="{w}" height="230" rx="18" fill="{CARTAO}" stroke="{LINHA}"/>'
        s += f'<rect x="{x}" y="{y}" width="{w}" height="6" rx="3" fill="{cores[p]}"/>'
        s += f'<circle cx="{x+44}" cy="{y+58}" r="20" fill="{cores[p]}" opacity="0.18"/>'
        s += t(x + 44, y + 65, p[0], 20, cores[p], 800, "middle")
        s += t(x + 76, y + 65, p, 22, BRANCO, 700)
        s += t(x + 28, y + 140, brl(tot[p]), 38, BRANCO, 800)
        # barrinha comparativa (sem número)
        bw = w - 56
        s += f'<rect x="{x+28}" y="{y+162}" width="{bw}" height="6" rx="3" fill="{LINHA}"/>'
        if maior > 0 and tot[p] > 0:
            s += (f'<rect x="{x+28}" y="{y+162}" width="{bw * float(tot[p] / maior):.1f}" '
                  f'height="6" rx="3" fill="{cores[p]}"/>')
        rod = (f"{qtd[p]} lançamento{'s' if qtd[p] != 1 else ''}"
               + (f" · último em {ult[p]:%d/%m}" if p in ult else ""))
        s += t(x + 28, y + 200, rod, 15, CINZA)
    return svg(460, s)


def slide_mensal(cfg, linhas):
    pessoas, cores = cfg["pessoas"], cfg["cores"]
    s = cabecalho_slide(3, "Mês a mês", "Quanto entrou de cada um em cada mês")
    H = 520
    if not linhas:
        return svg(H, s + vazio(190, 280))
    por = defaultdict(lambda: {p: Decimal(0) for p in pessoas})
    for r in linhas:
        por[(r["data"].year, r["data"].month)][r["pessoa"]] += r["valor"]
    # todos os meses do período, mesmo os sem gasto; mostra os 12 últimos
    a, m = min(por)
    fim = max(por)
    meses = []
    while (a, m) <= fim:
        meses.append((a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    meses = meses[-12:]
    tots = [sum(por[k].values()) if k in por else Decimal(0) for k in meses]
    passo = passo_bonito(max(tots))
    topo = passo * 4
    while topo < max(tots):
        topo += passo
    x0, x1, y0, y1 = 150, LARG - 60, 210, 440   # área do gráfico
    for i in range(5):
        v = topo * i / 4
        y = y1 - (y1 - y0) * i / 4
        s += f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{LINHA}" stroke-width="1"/>'
        s += t(x0 - 14, y + 5, brl(v, False), 13, CINZA, ancora="end")
    slot = (x1 - x0) / len(meses)
    bw = min(70, slot * 0.55)
    for i, k in enumerate(meses):
        cx = x0 + slot * (i + 0.5)
        y = y1
        for p in pessoas:
            v = por[k][p] if k in por else Decimal(0)
            if v <= 0:
                continue
            h = float(v / topo) * (y1 - y0)
            s += f'<rect x="{cx-bw/2:.1f}" y="{y-h:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{cores[p]}"/>'
            y -= h
        if tots[i] > 0:
            s += t(cx, y - 10, brl(tots[i], False), 14, BRANCO, 700, "middle")
        s += t(cx, y1 + 26, f"{MESES[k[1]-1]}/{str(k[0])[2:]}", 14, CINZA, ancora="middle")
    # legenda
    lx = 60
    for p in pessoas:
        s += f'<rect x="{lx}" y="{H-36}" width="14" height="14" rx="3" fill="{cores[p]}"/>'
        s += t(lx + 22, H - 24, p, 15, BRANCO)
        lx += 40 + len(p) * 9
    return svg(H, s)


def slide_categorias(cfg, linhas, total):
    s = cabecalho_slide(4, "Para onde foi o dinheiro", "Gastos por categoria")
    if not linhas:
        return svg(500, s + vazio(190, 260))
    por = defaultdict(Decimal)
    for r in linhas:
        por[r["categoria"]] += r["valor"]
    itens = sorted(por.items(), key=lambda kv: -kv[1])
    H = 200 + len(itens) * 58 + 30
    maior = itens[0][1]
    for i, (cat, v) in enumerate(itens):
        y = 200 + i * 58
        s += t(60, y + 22, corta(cat, 30), 18, BRANCO, 600)
        bx, bwmax = 360, LARG - 360 - 200
        s += f'<rect x="{bx}" y="{y+6}" width="{bwmax}" height="22" rx="11" fill="{CARTAO}"/>'
        w = max(22, bwmax * float(v / maior))
        cor = ROXO if i == 0 else ("#6D4BC4" if i < 3 else "#4A3787")
        s += f'<rect x="{bx}" y="{y+6}" width="{w:.1f}" height="22" rx="11" fill="{cor}"/>'
        s += t(LARG - 60, y + 24, brl(v), 18, BRANCO, 700, "end")
    return svg(H, s)


# ---------- documento ----------

def ler_notas():
    if SAIDA.exists():
        m = re.search(re.escape(INI_NOTAS) + r"\n(.*?)\n?" + re.escape(FIM_NOTAS),
                      SAIDA.read_text(encoding="utf-8"), re.S)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return NOTAS_PADRAO


def documento(cfg, linhas, versao):
    notas = ler_notas()
    o = []
    img = lambda nome, alt: f'<img src="slides/{nome}.svg?v={versao}" alt="{alt}" width="100%">'
    o.append(img("01-capa", "Capa: total investido") + "\n")
    o.append(img("02-pessoas", "Quanto cada um colocou") + "\n")
    o.append(img("03-mes-a-mes", "Gastos mês a mês") + "\n")
    o.append(img("04-categorias", "Gastos por categoria") + "\n")

    o.append("## 🧾 Lançamentos\n")
    if not linhas:
        o.append("_Nenhum lançamento ainda. Mande o primeiro gasto pelo chat._\n")
    else:
        atual = None
        for r in sorted(linhas, key=lambda r: (r["data"], r["id"]), reverse=True):
            mes = (r["data"].year, r["data"].month)
            if mes != atual:
                atual = mes
                o.append(f"\n### {MESES_LONGOS[mes[1]-1].capitalize()} de {mes[0]}\n")
            det = [r["categoria"]]
            if r["forma_pagamento"]:
                det.append(r["forma_pagamento"])
            if r["comprovante"]:
                det.append(f"[comprovante]({r['comprovante']})")
            linha = (f"- **{r['data']:%d/%m}** · **{r['pessoa']}** — {r['descricao']} · "
                     f"**{brl(r['valor'])}**  \n  <sub>{' · '.join(det)}</sub>")
            if r["observacao"]:
                linha += f"  \n  <sub>📝 {r['observacao']}</sub>"
            o.append(linha)
        o.append("")

    o.append("## ✍️ Anotações\n")
    o.append(INI_NOTAS)
    o.append(notas)
    o.append(FIM_NOTAS + "\n")
    o.append("---\n<sub>Os números são gerados a partir de `gastos.csv`, alimentado pelo Claude "
             "a partir do chat. A seção **Anotações** pode ser editada direto aqui no GitHub "
             "(ícone de lápis) e é mantida nas próximas atualizações. Como funciona: [COMO-USAR.md](COMO-USAR.md).</sub>\n")
    return "\n".join(o)


def pagina(cfg, linhas, agora, notas):
    dados = {
        "pessoas": cfg["pessoas"],
        "atualizado": agora,
        "notas": "" if notas == NOTAS_PADRAO else notas,
        "lancamentos": [
            {"id": r["id"], "data": r["data"].isoformat(), "pessoa": r["pessoa"],
             "categoria": r["categoria"], "descricao": r["descricao"], "valor": float(r["valor"]),
             "forma_pagamento": r["forma_pagamento"], "comprovante": r["comprovante"],
             "observacao": r["observacao"]}
            for r in linhas
        ],
    }
    js = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return LP_MODELO.read_text(encoding="utf-8").replace("__DADOS__", js)


def main():
    cfg, linhas, erros = carregar()
    if erros:
        print("Problemas no CSV:")
        for e in erros:
            print("  -", e)
        sys.exit(1)
    total = sum((r["valor"] for r in linhas), Decimal(0))
    print(f"OK: {len(linhas)} lançamentos, total {brl(total)}")
    if "--checar" in sys.argv:
        return
    agora_dt = datetime.now(ZoneInfo("America/Sao_Paulo"))
    agora = agora_dt.strftime("%d/%m/%Y às %H:%M")
    SLIDES.mkdir(exist_ok=True)
    (SLIDES / "01-capa.svg").write_text(slide_capa(linhas, total, agora), encoding="utf-8")
    (SLIDES / "02-pessoas.svg").write_text(slide_pessoas(cfg, linhas), encoding="utf-8")
    (SLIDES / "03-mes-a-mes.svg").write_text(slide_mensal(cfg, linhas), encoding="utf-8")
    (SLIDES / "04-categorias.svg").write_text(slide_categorias(cfg, linhas, total), encoding="utf-8")
    notas = ler_notas()
    SAIDA.write_text(documento(cfg, linhas, agora_dt.strftime("%Y%m%d%H%M")), encoding="utf-8")
    LP.write_text(pagina(cfg, linhas, agora, notas), encoding="utf-8")
    print("Gerado: README.md, slides/ e index.html")


if __name__ == "__main__":
    main()
