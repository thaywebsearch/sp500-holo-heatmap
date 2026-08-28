"""
FASE 6 — FILTRO E VISUALIZAÇÃO INTERATIVA (por setor / indústria)
=====================================================================
Funcionalidade nova: dois menus dropdown (Setor -> Indústria, em cascata)
que permitem ao utilizador filtrar o treemap sem recarregar a página.

Como funciona (importante perceber antes de mexer):
  1. Em Python, pré-calculamos UM treemap completo (plotly) para cada
     combinação possível de filtro: "Todos", cada setor sozinho, e cada
     par (setor, indústria). Cada um usa px.treemap, exatamente como na
     Fase 4 — por isso a agregação de cores e tamanhos continua fiável.
  2. Guardamos todos esses treemaps num dicionário e exportamo-lo como
     JSON dentro do HTML.
  3. O JavaScript, ao mudar um dropdown, só escolhe qual desses treemaps
     já calculados mostrar (Plotly.newPlot) — não faz nenhum cálculo
     próprio, só troca a "vista".

Isto evita reescrever em JavaScript a lógica de agregação de hierarquia
(harder to get right e mais fácil de ter bugs) e mantém a fonte da
verdade em Python, tal como o resto do projeto.
"""

import json

import pandas as pd
import plotly.express as px
import plotly.utils
from datetime import datetime

from fase1_dados import DADOS_SP500

# --- Obter dados: tenta reais (Fase 5), cai para amostra se falhar ---
try:
    from fase5_dados_reais_yfinance import obter_dados_reais
    print("A obter dados reais via yfinance...")
    dados = obter_dados_reais()
    fonte_dados = f"dados reais · yfinance · {len(dados)} tickers"
    print(f"OK: {len(dados)} tickers obtidos com sucesso.")
except Exception as erro:
    print(f"Aviso: não foi possível obter dados reais ({erro}). A usar dados de amostra.")
    dados = DADOS_SP500
    fonte_dados = "dados de amostra (fallback)"

df_completo = pd.DataFrame(dados)

ESCALA_HOLOGRAFICA = [
    [0.0, "#ff00c8"],
    [0.35, "#8a1a6b"],
    [0.5, "#150826"],
    [0.65, "#0a5f6b"],
    [1.0, "#00f0ff"],
]


def construir_figura(df_subconjunto, titulo_extra):
    """
    Constrói um treemap holográfico para um subconjunto do DataFrame.
    Reaproveita exatamente o estilo da Fase 4 (fundo preto, escala neon,
    hover customizado), só muda os dados de entrada e o texto do título.
    """
    path = ["setor", "industria", "ticker"]
    # Se já estamos filtrados a um único setor ou indústria, simplificamos
    # a hierarquia para não repetir um nível que já é constante.
    if df_subconjunto["setor"].nunique() == 1:
        path = ["industria", "ticker"]
    if df_subconjunto["industria"].nunique() == 1:
        path = ["ticker"]

    fig = px.treemap(
        df_subconjunto,
        path=path,
        values="market_cap",
        color="var_pct",
        color_continuous_scale=ESCALA_HOLOGRAFICA,
        color_continuous_midpoint=0,
        range_color=[-4, 4],
        custom_data=["var_pct", "market_cap"],
    )

    fig.update_traces(
        texttemplate="<b>%{label}</b><br>%{customdata[0]:+.2f}%",
        textfont=dict(size=14, family="Orbitron, monospace", color="#f5f5f5"),
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Variação: %{customdata[0]:+.2f}%<br>"
            "Market cap: $%{customdata[1]:,.0f} mM<extra></extra>"
        ),
        marker=dict(line=dict(color="#00f0ff", width=1.2), pad=dict(t=3, l=3, r=3, b=3)),
        root_color="#000000",
    )

    fig.update_layout(
        title=dict(
            text=f"S&P 500 — {titulo_extra}",
            font=dict(color="#00f0ff", family="Orbitron, sans-serif", size=20),
            x=0.01,
        ),
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font=dict(color="#e0e0e0", family="Orbitron, sans-serif"),
        coloraxis_colorbar=dict(
            title=dict(text="Variação %", font=dict(color="#e0e0e0")),
            tickfont=dict(color="#e0e0e0"),
        ),
        margin=dict(t=70, l=10, r=10, b=10),
    )
    return fig


# --- Pré-calcular um treemap por cada combinação de filtro ---
figuras = {}
figuras["Todos"] = construir_figura(df_completo, "Todos os setores")

mapa_setor_industria = {}
for setor in sorted(df_completo["setor"].unique()):
    df_setor = df_completo[df_completo["setor"] == setor]
    figuras[setor] = construir_figura(df_setor, setor)

    industrias = sorted(df_setor["industria"].unique().tolist())
    mapa_setor_industria[setor] = industrias

    for industria in industrias:
        df_ind = df_setor[df_setor["industria"] == industria]
        chave = f"{setor}||{industria}"
        figuras[chave] = construir_figura(df_ind, f"{setor} > {industria}")

print(f"Pré-calculados {len(figuras)} treemaps (1 geral + setores + indústrias).")

# --- Serializar tudo para JSON, para embutir no HTML ---
figuras_dict = {chave: fig.to_dict() for chave, fig in figuras.items()}
figuras_json = json.dumps(figuras_dict, cls=plotly.utils.PlotlyJSONEncoder)
mapa_json = json.dumps(mapa_setor_industria, ensure_ascii=False)
setores_json = json.dumps(sorted(df_completo["setor"].unique().tolist()), ensure_ascii=False)

# --- Montar a página final ---
pagina_final = f"""
<!DOCTYPE html>
<html lang="pt">
<head>
<meta charset="UTF-8">
<title>S&P 500 — Mapa Holográfico (Filtro Interativo)</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&display=swap" rel="stylesheet">
<style>
  body {{
    background: #000000;
    margin: 0;
    padding: 20px;
    font-family: 'Orbitron', sans-serif;
    color: #e0e0e0;
  }}
  .glow-border {{
    border: 1px solid #00f0ff44;
    box-shadow: 0 0 25px #00f0ff33, inset 0 0 25px #ff00c822;
    border-radius: 12px;
    padding: 16px;
  }}
  .barra-filtros {{
    display: flex;
    gap: 16px;
    flex-wrap: wrap;
    align-items: center;
    margin-bottom: 16px;
  }}
  .barra-filtros label {{
    font-size: 13px;
    color: #00f0ff;
    margin-right: 6px;
  }}
  select {{
    background: #0a0a12;
    color: #e0e0e0;
    border: 1px solid #00f0ff88;
    border-radius: 6px;
    padding: 8px 12px;
    font-family: 'Orbitron', sans-serif;
    font-size: 13px;
    min-width: 200px;
  }}
  select:focus {{ outline: none; border-color: #00f0ff; }}
  button#btnLimpar {{
    background: transparent;
    border: 1px solid #ff00c888;
    color: #ff00c8;
    border-radius: 6px;
    padding: 8px 16px;
    font-family: 'Orbitron', sans-serif;
    font-size: 13px;
    cursor: pointer;
  }}
  button#btnLimpar:hover {{ background: #ff00c822; }}
  #grafico {{ width: 100%; height: 640px; }}
</style>
</head>
<body>
  <div class="glow-border">
    <div class="barra-filtros">
      <div>
        <label for="filtroSetor">SETOR</label>
        <select id="filtroSetor"></select>
      </div>
      <div>
        <label for="filtroIndustria">INDÚSTRIA</label>
        <select id="filtroIndustria">
          <option value="">Todas</option>
        </select>
      </div>
      <button id="btnLimpar">Limpar filtros</button>
    </div>
    <div id="grafico"></div>
  </div>

<script>
  const FIGURAS = {figuras_json};
  const MAPA_SETOR_INDUSTRIA = {mapa_json};
  const SETORES = {setores_json};

  const selSetor = document.getElementById('filtroSetor');
  const selIndustria = document.getElementById('filtroIndustria');
  const btnLimpar = document.getElementById('btnLimpar');

  // Popula o dropdown de Setor: "Todos" + cada setor
  function popularSetores() {{
    selSetor.innerHTML = '<option value="">Todos</option>';
    SETORES.forEach(setor => {{
      const opt = document.createElement('option');
      opt.value = setor;
      opt.textContent = setor;
      selSetor.appendChild(opt);
    }});
  }}

  // Popula o dropdown de Indústria consoante o setor escolhido
  function popularIndustrias(setor) {{
    selIndustria.innerHTML = '<option value="">Todas</option>';
    if (!setor) {{
      selIndustria.disabled = true;
      return;
    }}
    selIndustria.disabled = false;
    (MAPA_SETOR_INDUSTRIA[setor] || []).forEach(industria => {{
      const opt = document.createElement('option');
      opt.value = industria;
      opt.textContent = industria;
      selIndustria.appendChild(opt);
    }});
  }}

  // Decide qual treemap pré-calculado mostrar, com base nos 2 dropdowns
  function renderizar() {{
    const setor = selSetor.value;
    const industria = selIndustria.value;

    let chave = 'Todos';
    if (setor && industria) {{
      chave = `${{setor}}||${{industria}}`;
    }} else if (setor) {{
      chave = setor;
    }}

    const fig = FIGURAS[chave] || FIGURAS['Todos'];
    Plotly.react('grafico', fig.data, fig.layout, {{responsive: true}});
  }}

  selSetor.addEventListener('change', () => {{
    popularIndustrias(selSetor.value);
    renderizar();
  }});

  selIndustria.addEventListener('change', renderizar);

  btnLimpar.addEventListener('click', () => {{
    selSetor.value = '';
    popularIndustrias('');
    renderizar();
  }});

  // Estado inicial
  popularSetores();
  popularIndustrias('');
  renderizar();
</script>
</body>
</html>
"""

import os

pasta_saida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
os.makedirs(pasta_saida, exist_ok=True)
caminho_saida = os.path.join(pasta_saida, "index.html")

with open(caminho_saida, "w", encoding="utf-8") as f:
    f.write(pagina_final)

print(f"Mapa com filtro interativo guardado em {caminho_saida}")
print(f"Fonte dos dados: {fonte_dados}")
