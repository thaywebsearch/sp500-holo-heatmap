"""
APP STREAMLIT — Mapa Holográfico do S&P 500
=============================================
Corre localmente com:   streamlit run app.py
Deploy: Streamlit Community Cloud (aponta para este ficheiro).

Conceitos novos para quem está a aprender:
  - st.sidebar          -> barra lateral com os filtros
  - st.selectbox        -> dropdown; cada mudança volta a correr o script
  - @st.cache_data      -> guarda o resultado de uma função durante algum
                           tempo (ttl), para não pedir dados à API a cada clique
"""

from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from fase1_dados import DADOS_SP500

st.set_page_config(
    page_title="S&P 500 · Mapa Holográfico",
    page_icon="🌐",
    layout="wide",
)

ESCALA_HOLOGRAFICA = [
    [0.0, "#ff00c8"],
    [0.35, "#8a1a6b"],
    [0.5, "#150826"],
    [0.65, "#0a5f6b"],
    [1.0, "#00f0ff"],
]

# CSS leve para dar o toque neon aos títulos e métricas
st.markdown(
    """
    <style>
      h1, h2, h3 { color: #00f0ff !important; letter-spacing: 1px; }
      [data-testid="stMetricValue"] { color: #00f0ff; }
      [data-testid="stSidebar"] { border-right: 1px solid #00f0ff44; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=900, show_spinner="A obter dados de mercado (yfinance)...")
def carregar_dados():
    """
    Tenta dados reais (Fase 5); se falhar, usa os de amostra (Fase 1).
    Cache de 15 minutos (ttl=900): evita rate limit da Yahoo Finance.
    Devolve (lista_de_dicts, texto_da_fonte, hora_da_recolha).
    """
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")
    try:
        from fase5_dados_reais_yfinance import obter_dados_reais

        dados = obter_dados_reais()
        return dados, f"dados reais · yfinance · {len(dados)} tickers", agora
    except Exception:
        return DADOS_SP500, "dados de amostra (fallback)", agora


def construir_figura(df: pd.DataFrame, titulo: str):
    """Treemap holográfico para o subconjunto de dados recebido."""
    path = ["setor", "industria", "ticker"]
    if df["setor"].nunique() == 1:
        path = ["industria", "ticker"]
    if df["industria"].nunique() == 1:
        path = ["ticker"]

    fig = px.treemap(
        df,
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
        textfont=dict(size=14, color="#f5f5f5"),
        hovertemplate=(
            "<b>%{label}</b><br>Variação: %{customdata[0]:+.2f}%<br>"
            "Market cap: $%{customdata[1]:,.0f} mM<extra></extra>"
        ),
        marker=dict(line=dict(color="#00f0ff", width=1.2), pad=dict(t=3, l=3, r=3, b=3)),
        root_color="#000000",
    )
    fig.update_layout(
        title=dict(text=titulo, font=dict(color="#00f0ff", size=20), x=0.01),
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font=dict(color="#e0e0e0"),
        coloraxis_colorbar=dict(
            title=dict(text="Variação %", font=dict(color="#e0e0e0")),
            tickfont=dict(color="#e0e0e0"),
        ),
        margin=dict(t=60, l=5, r=5, b=5),
        height=650,
    )
    return fig


# ---------------------------------------------------------------- dados
dados, fonte, hora = carregar_dados()
df = pd.DataFrame(dados)

# ---------------------------------------------------------------- sidebar
st.sidebar.header("Filtros")

setores = sorted(df["setor"].unique())
setor_sel = st.sidebar.selectbox("Setor", ["Todos"] + setores)

industria_sel = "Todas"
if setor_sel != "Todos":
    industrias = sorted(df.loc[df["setor"] == setor_sel, "industria"].unique())
    industria_sel = st.sidebar.selectbox("Indústria", ["Todas"] + industrias)

st.sidebar.divider()
if st.sidebar.button("🔄 Atualizar dados agora"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption(f"Fonte: {fonte}\n\nRecolha: {hora}")

# ---------------------------------------------------------------- filtro
df_filtrado = df.copy()
titulo = "S&P 500 — Todos os setores"
if setor_sel != "Todos":
    df_filtrado = df_filtrado[df_filtrado["setor"] == setor_sel]
    titulo = f"S&P 500 — {setor_sel}"
if industria_sel != "Todas":
    df_filtrado = df_filtrado[df_filtrado["industria"] == industria_sel]
    titulo += f" › {industria_sel}"

# ---------------------------------------------------------------- página
st.title("S&P 500 · Mapa Holográfico")

# Variação média ponderada pelo market cap (como um mini-índice do filtro)
cap_total = df_filtrado["market_cap"].sum()
var_media = (
    (df_filtrado["var_pct"] * df_filtrado["market_cap"]).sum() / cap_total
    if cap_total
    else 0.0
)

c1, c2, c3 = st.columns(3)
c1.metric("Ações no filtro", len(df_filtrado))
c2.metric("Market cap total", f"${cap_total:,.0f} mM")
c3.metric("Variação média ponderada", f"{var_media:+.2f}%")

st.plotly_chart(construir_figura(df_filtrado, titulo), width="stretch")

# ---------------------------------------------------------------- tabelas
st.subheader("Destaques do dia")
col_a, col_b = st.columns(2)
colunas = {"ticker": "Ticker", "industria": "Indústria", "var_pct": "Var %"}

with col_a:
    st.markdown("**Maiores subidas**")
    st.dataframe(
        df_filtrado.nlargest(5, "var_pct")[list(colunas)].rename(columns=colunas),
        hide_index=True,
        width="stretch",
    )
with col_b:
    st.markdown("**Maiores quedas**")
    st.dataframe(
        df_filtrado.nsmallest(5, "var_pct")[list(colunas)].rename(columns=colunas),
        hide_index=True,
        width="stretch",
    )

st.download_button(
    "⬇️ Descarregar dados (CSV)",
    df_filtrado.to_csv(index=False).encode("utf-8"),
    file_name="sp500_filtrado.csv",
    mime="text/csv",
)

st.caption("Dados apenas informativos — não constituem aconselhamento financeiro.")
