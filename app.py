# -*- coding: utf-8 -*-
"""
Agente de Consulta CNPJ - Interface Streamlit
Usa APIs públicas gratuitas para buscar dados de empresas brasileiras.
"""

import streamlit as st
import requests
import pandas as pd
import json
import re
import time
from io import BytesIO
from datetime import datetime
from urllib.parse import quote_plus, unquote
from concurrent.futures import ThreadPoolExecutor
import unicodedata


# ============================================================
# CONFIGURAÇÃO DA PÁGINA
# ============================================================
st.set_page_config(
    page_title="🔍 Consulta CNPJ - Agente IA",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# CSS CUSTOMIZADO
# ============================================================
st.markdown("""
<style>
    /* Estilo geral */
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E88E5;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    /* Cards de informação */
    .info-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1rem;
    }
    .info-card h3 {
        margin: 0 0 0.5rem 0;
        font-size: 1rem;
        opacity: 0.9;
    }
    .info-card p {
        margin: 0;
        font-size: 1.5rem;
        font-weight: 700;
    }
    
    /* Card de sócio */
    .socio-card {
        background: #f8f9fa;
        border-left: 4px solid #1E88E5;
        padding: 1rem 1.5rem;
        border-radius: 0 8px 8px 0;
        margin-bottom: 0.8rem;
    }
    .socio-card .nome {
        font-weight: 700;
        font-size: 1.1rem;
        color: #1a1a1a;
    }
    .socio-card .cargo {
        color: #1E88E5;
        font-size: 0.9rem;
        font-weight: 600;
    }
    .socio-card .cpf {
        color: #666;
        font-size: 0.85rem;
    }
    
    /* Status badge */
    .status-ativa {
        background: #4CAF50;
        color: white;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
        display: inline-block;
    }
    .status-inativa {
        background: #f44336;
        color: white;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
        display: inline-block;
    }
    .status-outra {
        background: #FF9800;
        color: white;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
        display: inline-block;
    }
    
    /* Histórico */
    .historico-item {
        padding: 0.5rem 1rem;
        border-radius: 8px;
        margin-bottom: 0.3rem;
        cursor: pointer;
        transition: background 0.2s;
    }
    .historico-item:hover {
        background: #e3f2fd;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def limpar_cnpj(cnpj: str) -> str:
    """Remove formatação do CNPJ, mantendo apenas números."""
    return re.sub(r'\D', '', cnpj)


def formatar_cnpj(cnpj: str) -> str:
    """Formata CNPJ: XX.XXX.XXX/XXXX-XX"""
    cnpj = limpar_cnpj(cnpj)
    if len(cnpj) == 14:
        return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
    return cnpj


def validar_cnpj(cnpj: str) -> bool:
    """Valida se o CNPJ tem 14 dígitos."""
    cnpj_limpo = limpar_cnpj(cnpj)
    return len(cnpj_limpo) == 14 and cnpj_limpo.isdigit()


def formatar_telefone(ddd_telefone: str) -> str:
    """Formata telefone com DDD."""
    if not ddd_telefone or ddd_telefone.strip() == "":
        return "Não informado"
    # Remove espaços extras
    tel = ddd_telefone.strip()
    if len(tel) >= 10:
        ddd = tel[:2]
        numero = tel[2:]
        if len(numero) == 9:
            return f"({ddd}) {numero[:5]}-{numero[5:]}"
        elif len(numero) == 8:
            return f"({ddd}) {numero[:4]}-{numero[4:]}"
    return tel


def formatar_cep(cep: str) -> str:
    """Formata CEP: XXXXX-XXX"""
    if not cep:
        return "Não informado"
    cep = str(cep).strip()
    if len(cep) == 8:
        return f"{cep[:5]}-{cep[5:]}"
    return cep


def formatar_capital_social(valor) -> str:
    """Formata capital social em reais."""
    if valor is None:
        return "Não informado"
    try:
        valor = float(valor)
        return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (ValueError, TypeError):
        return str(valor)


# ============================================================
# FUNÇÕES DE API
# ============================================================

def consultar_cnpj_brasilapi(cnpj: str) -> dict:
    """Consulta CNPJ na BrasilAPI (gratuita, sem autenticação)."""
    cnpj_limpo = limpar_cnpj(cnpj)
    url = f"https://brasilapi.com.br/api/cnpj/v1/{cnpj_limpo}"
    
    try:
        response = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        
        if response.status_code == 200:
            return {"sucesso": True, "dados": response.json(), "fonte": "BrasilAPI"}
        elif response.status_code == 404:
            return {"sucesso": False, "erro": "CNPJ não encontrado na base de dados."}
        elif response.status_code == 400:
            return {"sucesso": False, "erro": "CNPJ inválido. Verifique o número digitado."}
        elif response.status_code == 429:
            return {"sucesso": False, "erro": "Limite de consultas atingido. Aguarde alguns segundos e tente novamente."}
        else:
            return {"sucesso": False, "erro": f"Erro na API (código {response.status_code}). Tente novamente."}
    
    except requests.exceptions.Timeout:
        return {"sucesso": False, "erro": "A consulta demorou muito. Tente novamente."}
    except requests.exceptions.ConnectionError:
        return {"sucesso": False, "erro": "Sem conexão com a internet. Verifique sua rede."}
    except Exception as e:
        return {"sucesso": False, "erro": f"Erro inesperado: {str(e)}"}


def consultar_cnpj_minhareceita(cnpj: str) -> dict:
    """Consulta CNPJ na Minha Receita (fallback 1 - gratuita e rápida)."""
    cnpj_limpo = limpar_cnpj(cnpj)
    url = f"https://minhareceita.org/{cnpj_limpo}"
    try:
        response = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        if response.status_code == 200:
            dados = response.json()
            if dados and dados.get("cnpj"):
                return {"sucesso": True, "dados": dados, "fonte": "Minha Receita"}
        elif response.status_code == 404:
            return {"sucesso": False, "erro": "CNPJ não encontrado na base de dados."}
        return {"sucesso": False, "erro": f"Erro {response.status_code} na Minha Receita"}
    except Exception as e:
        return {"sucesso": False, "erro": str(e)}


def consultar_cnpj_receitaws(cnpj: str) -> dict:
    """Consulta CNPJ na ReceitaWS (fallback - gratuita com limite de 3/min)."""
    cnpj_limpo = limpar_cnpj(cnpj)
    url = f"https://receitaws.com.br/v1/cnpj/{cnpj_limpo}"
    
    try:
        response = requests.get(url, timeout=30, headers={"Accept": "application/json"})
        
        if response.status_code == 200:
            dados = response.json()
            if dados.get("status") == "ERROR":
                return {"sucesso": False, "erro": dados.get("message", "Erro na consulta.")}
            
            # Normalizar campos para o mesmo formato da BrasilAPI
            dados_normalizados = normalizar_receitaws(dados)
            return {"sucesso": True, "dados": dados_normalizados, "fonte": "ReceitaWS"}
        elif response.status_code == 429:
            return {"sucesso": False, "erro": "Limite de 3 consultas/minuto atingido. Aguarde e tente novamente."}
        else:
            return {"sucesso": False, "erro": f"Erro na API (código {response.status_code})."}
    
    except Exception as e:
        return {"sucesso": False, "erro": f"Erro: {str(e)}"}


def normalizar_receitaws(dados: dict) -> dict:
    """Normaliza dados da ReceitaWS para o mesmo formato da BrasilAPI."""
    qsa = []
    for socio in dados.get("qsa", []):
        qsa.append({
            "nome_socio": socio.get("nome", ""),
            "cnpj_cpf_do_socio": socio.get("qual", ""),
            "qualificacao_socio": socio.get("qual", ""),
        })
    
    return {
        "cnpj": dados.get("cnpj", ""),
        "razao_social": dados.get("nome", ""),
        "nome_fantasia": dados.get("fantasia", ""),
        "descricao_situacao_cadastral": dados.get("situacao", ""),
        "data_situacao_cadastral": dados.get("data_situacao", ""),
        "data_inicio_atividade": dados.get("abertura", ""),
        "cnae_fiscal_descricao": dados.get("atividade_principal", [{}])[0].get("text", "") if dados.get("atividade_principal") else "",
        "logradouro": dados.get("logradouro", ""),
        "numero": dados.get("numero", ""),
        "complemento": dados.get("complemento", ""),
        "bairro": dados.get("bairro", ""),
        "municipio": dados.get("municipio", ""),
        "uf": dados.get("uf", ""),
        "cep": dados.get("cep", ""),
        "ddd_telefone_1": dados.get("telefone", ""),
        "ddd_telefone_2": "",
        "email": dados.get("email", ""),
        "capital_social": dados.get("capital_social", ""),
        "natureza_juridica": dados.get("natureza_juridica", ""),
        "porte": dados.get("porte", ""),
        "qsa": qsa,
    }


def validar_cnpj_dv(cnpj: str) -> bool:
    """Valida os dígitos verificadores oficiais do CNPJ (regra da Receita Federal)."""
    c = limpar_cnpj(cnpj)
    if len(c) != 14 or len(set(c)) == 1 or c[8:12] == "0000":
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    s1 = sum(int(a) * b for a, b in zip(c[:12], pesos1))
    d1 = 0 if s1 % 11 < 2 else 11 - (s1 % 11)
    s2 = sum(int(a) * b for a, b in zip(c[:13], pesos2))
    d2 = 0 if s2 % 11 < 2 else 11 - (s2 % 11)
    return c[-2:] == f"{d1}{d2}"


def _sem_acentos(txt: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", str(txt or ""))
        if unicodedata.category(ch) != "Mn"
    ).upper()


def _extrair_cnpjs_de_html(html: str) -> list:
    texto = unquote(html or "")
    padroes = [
        r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}",
        r"\d{8}/\d{4}-\d{2}",
        r"(?:cnpj|office|empresa|empresas|consulta)[/=-](\d{14})",
        r"(?<!\d)(\d{8}00\d{4})(?!\d)",
        r"(?<!\d)(\d{14})(?=[/\"'&?#\s<>])",
    ]
    encontrados = []
    for padrao in padroes:
        for m in re.findall(padrao, texto, flags=re.IGNORECASE):
            limpo = limpar_cnpj(m)
            # Evita confundir timestamps (ex: 20261115...) com CNPJ sem formatação
            if limpo.startswith(("2024", "2025", "2026", "2027")):
                continue
            if validar_cnpj_dv(limpo) and limpo not in encontrados:
                encontrados.append(limpo)
    return encontrados


def buscar_empresas_por_nome(nome: str, cidade_uf: str = "", limite: int = 8) -> list:
    """
    Descobre CNPJs a partir do Nome Fantasia ou Razão Social (e cidade/UF opcional)
    e valida cada empresa encontrada na base oficial da Receita Federal via BrasilAPI.
    """
    nome = (nome or "").strip()
    cidade_uf = (cidade_uf or "").strip()
    if not nome:
        return []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
    }

    consultas = []
    if cidade_uf:
        consultas.append(f"{nome} {cidade_uf} CNPJ")
    consultas.append(f"{nome} CNPJ")
    consultas.append(f'"{nome}" CNPJ')

    cnpjs_candidatos = []
    for termo in consultas:
        q = quote_plus(termo)
        urls = [
            f"https://www.bing.com/search?q={q}",
        ]
        for url in urls:
            try:
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code == 200:
                    for c in _extrair_cnpjs_de_html(resp.text):
                        if c not in cnpjs_candidatos:
                            cnpjs_candidatos.append(c)
            except Exception:
                pass
            if len(cnpjs_candidatos) >= 4:
                break
        if len(cnpjs_candidatos) >= 4:
            break

    cnpjs_candidatos = cnpjs_candidatos[:limite]
    if not cnpjs_candidatos:
        return []

    def _consultar_um(c):
        res = consultar_cnpj(c)
        if res.get("sucesso"):
            return res["dados"]
        return None

    with ThreadPoolExecutor(max_workers=min(6, len(cnpjs_candidatos))) as pool:
        resultados = [r for r in pool.map(_consultar_um, cnpjs_candidatos) if r]

    # Ordena priorizando correspondência no nome/fantasia, cidade/UF e situação ATIVA
    palavras_nome = [p for p in _sem_acentos(nome).split() if len(p) >= 2]
    palavras_local = [p for p in _sem_acentos(cidade_uf).split() if len(p) >= 2]

    def _pontuar(emp: dict) -> tuple:
        alvo_nome = _sem_acentos(f"{emp.get('razao_social', '')} {emp.get('nome_fantasia', '')}")
        alvo_local = _sem_acentos(f"{emp.get('municipio', '')} {emp.get('uf', '')}")
        pts_nome = sum(2 for p in palavras_nome if p in alvo_nome)
        pts_local = sum(3 for p in palavras_local if p in alvo_local)
        ativa = 1 if "ATIVA" in str(emp.get("descricao_situacao_cadastral", "")).upper() else 0
        return (pts_nome + pts_local, ativa)

    resultados.sort(key=_pontuar, reverse=True)
    return resultados


def consultar_cnpj(cnpj: str) -> dict:
    """Consulta CNPJ usando BrasilAPI com fallbacks para Minha Receita e ReceitaWS."""
    resultado = consultar_cnpj_brasilapi(cnpj)
    if resultado["sucesso"]:
        return resultado

    resultado_mr = consultar_cnpj_minhareceita(cnpj)
    if resultado_mr["sucesso"]:
        return resultado_mr

    resultado_fallback = consultar_cnpj_receitaws(cnpj)
    if resultado_fallback["sucesso"]:
        return resultado_fallback

    return resultado


# ============================================================
# FUNÇÕES DE EXIBIÇÃO
# ============================================================

def exibir_resultado(dados: dict, fonte: str):
    """Exibe os resultados da consulta de forma organizada."""
    
    # --- HEADER: Nome da Empresa ---
    razao = dados.get("razao_social", "N/A")
    fantasia = dados.get("nome_fantasia", "")
    situacao = dados.get("descricao_situacao_cadastral", "").upper()
    
    # Badge de situação
    if "ATIVA" in situacao:
        badge_class = "status-ativa"
    elif "BAIXADA" in situacao or "INATIVA" in situacao or "SUSPENSA" in situacao:
        badge_class = "status-inativa"
    else:
        badge_class = "status-outra"
    
    st.markdown(f"""
    <div style="margin-bottom: 1.5rem;">
        <h2 style="margin-bottom: 0.3rem;">🏢 {razao}</h2>
        {f'<p style="color: #666; font-size: 1.1rem; margin-bottom: 0.5rem;">📛 {fantasia}</p>' if fantasia else ''}
        <span class="{badge_class}">{situacao or 'N/A'}</span>
        <span style="color: #999; font-size: 0.8rem; margin-left: 1rem;">Fonte: {fonte}</span>
    </div>
    """, unsafe_allow_html=True)
    
    # --- CARDS: Informações Rápidas ---
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("📄 CNPJ", formatar_cnpj(dados.get("cnpj", "")))
    
    with col2:
        tel1 = formatar_telefone(dados.get("ddd_telefone_1", ""))
        st.metric("📞 Telefone", tel1)
    
    with col3:
        st.metric("📧 E-mail", dados.get("email", "Não informado") or "Não informado")
    
    with col4:
        st.metric("💰 Capital Social", formatar_capital_social(dados.get("capital_social")))
    
    st.divider()
    
    # --- TABS: Detalhes ---
    tab_socios, tab_endereco, tab_atividade, tab_json = st.tabs([
        "👥 Sócios", "📍 Endereço", "🏭 Atividade", "📋 Dados Completos (JSON)"
    ])
    
    # === TAB: Sócios ===
    with tab_socios:
        qsa = dados.get("qsa", [])
        
        if qsa:
            st.markdown(f"### 👥 Quadro Societário ({len(qsa)} sócio{'s' if len(qsa) > 1 else ''})")
            
            for i, socio in enumerate(qsa):
                nome = socio.get("nome_socio", "N/A")
                cpf_cnpj = socio.get("cnpj_cpf_do_socio", "Não disponível")
                qualificacao = socio.get("qualificacao_socio", "Não informada")
                faixa_etaria = socio.get("faixa_etaria", "")
                data_entrada = socio.get("data_entrada_sociedade", "")
                
                st.markdown(f"""
                <div class="socio-card">
                    <div class="nome">👤 {nome}</div>
                    <div class="cargo">📌 {qualificacao}</div>
                    <div class="cpf">🔑 CPF/CNPJ: {cpf_cnpj}</div>
                    {f'<div class="cpf">📅 Entrada: {data_entrada}</div>' if data_entrada else ''}
                    {f'<div class="cpf">🎂 {faixa_etaria}</div>' if faixa_etaria else ''}
                </div>
                """, unsafe_allow_html=True)
            
            # Tabela resumo dos sócios
            st.markdown("---")
            st.markdown("#### 📊 Tabela Resumo")
            df_socios = pd.DataFrame(qsa)
            colunas_exibir = ["nome_socio", "cnpj_cpf_do_socio", "qualificacao_socio"]
            colunas_existentes = [c for c in colunas_exibir if c in df_socios.columns]
            if colunas_existentes:
                df_exibir = df_socios[colunas_existentes].copy()
                df_exibir.columns = [c.replace("_", " ").title() for c in colunas_existentes]
                st.dataframe(df_exibir, use_container_width=True, hide_index=True)
        else:
            st.info("ℹ️ Nenhum sócio encontrado para este CNPJ.")
    
    # === TAB: Endereço ===
    with tab_endereco:
        st.markdown("### 📍 Endereço")
        
        logradouro = dados.get("logradouro", "")
        numero = dados.get("numero", "")
        complemento = dados.get("complemento", "")
        bairro = dados.get("bairro", "")
        municipio = dados.get("municipio", "")
        uf = dados.get("uf", "")
        cep = formatar_cep(dados.get("cep", ""))
        
        endereco_completo = f"{logradouro}, {numero}"
        if complemento:
            endereco_completo += f" - {complemento}"
        endereco_completo += f"\n{bairro} - {municipio}/{uf}\nCEP: {cep}"
        
        col1, col2 = st.columns(2)
        with col1:
            st.text_area("Endereço Completo", endereco_completo, height=120, disabled=True)
        
        with col2:
            st.markdown(f"""
            | Campo | Valor |
            |---|---|
            | **Logradouro** | {logradouro}, {numero} |
            | **Complemento** | {complemento or 'N/A'} |
            | **Bairro** | {bairro} |
            | **Cidade/UF** | {municipio}/{uf} |
            | **CEP** | {cep} |
            """)
        
        # Telefones
        st.markdown("### 📞 Contatos")
        tel1 = formatar_telefone(dados.get("ddd_telefone_1", ""))
        tel2 = formatar_telefone(dados.get("ddd_telefone_2", ""))
        email = dados.get("email", "Não informado") or "Não informado"
        
        c1, c2, c3 = st.columns(3)
        c1.info(f"📞 Telefone 1: **{tel1}**")
        c2.info(f"📞 Telefone 2: **{tel2}**")
        c3.info(f"📧 E-mail: **{email}**")
    
    # === TAB: Atividade ===
    with tab_atividade:
        st.markdown("### 🏭 Informações da Atividade")
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"""
            | Campo | Valor |
            |---|---|
            | **CNAE** | {dados.get('cnae_fiscal_descricao', 'N/A')} |
            | **Natureza Jurídica** | {dados.get('natureza_juridica', 'N/A')} |
            | **Porte** | {dados.get('porte', dados.get('descricao_porte', 'N/A'))} |
            """)
        
        with col2:
            st.markdown(f"""
            | Campo | Valor |
            |---|---|
            | **Data de Abertura** | {dados.get('data_inicio_atividade', 'N/A')} |
            | **Situação** | {situacao} |
            | **Data Situação** | {dados.get('data_situacao_cadastral', 'N/A')} |
            """)
    
    # === TAB: JSON Completo ===
    with tab_json:
        st.markdown("### 📋 Dados Completos (JSON)")
        st.json(dados)
    
    return dados


def gerar_excel(dados: dict) -> BytesIO:
    """Gera arquivo Excel com os dados da consulta."""
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # Aba: Dados da Empresa
        info_empresa = {
            "Campo": [
                "CNPJ", "Razão Social", "Nome Fantasia", "Situação",
                "Telefone 1", "Telefone 2", "E-mail",
                "Endereço", "Bairro", "Cidade/UF", "CEP",
                "CNAE", "Capital Social", "Data Abertura"
            ],
            "Valor": [
                formatar_cnpj(dados.get("cnpj", "")),
                dados.get("razao_social", ""),
                dados.get("nome_fantasia", ""),
                dados.get("descricao_situacao_cadastral", ""),
                formatar_telefone(dados.get("ddd_telefone_1", "")),
                formatar_telefone(dados.get("ddd_telefone_2", "")),
                dados.get("email", ""),
                f"{dados.get('logradouro', '')}, {dados.get('numero', '')}",
                dados.get("bairro", ""),
                f"{dados.get('municipio', '')}/{dados.get('uf', '')}",
                formatar_cep(dados.get("cep", "")),
                dados.get("cnae_fiscal_descricao", ""),
                formatar_capital_social(dados.get("capital_social")),
                dados.get("data_inicio_atividade", ""),
            ]
        }
        pd.DataFrame(info_empresa).to_excel(writer, sheet_name="Empresa", index=False)
        
        # Aba: Sócios
        qsa = dados.get("qsa", [])
        if qsa:
            df_socios = pd.DataFrame(qsa)
            df_socios.to_excel(writer, sheet_name="Sócios", index=False)
    
    output.seek(0)
    return output


# ============================================================
# INTERFACE PRINCIPAL
# ============================================================

# Inicializar histórico na sessão
if "historico" not in st.session_state:
    st.session_state.historico = []

if "ultimo_resultado" not in st.session_state:
    st.session_state.ultimo_resultado = None

if "resultados_nome" not in st.session_state:
    st.session_state.resultados_nome = []

# --- SIDEBAR ---
with st.sidebar:
    st.markdown("## ⚙️ Configurações")
    
    st.markdown("### 🔌 APIs Utilizadas")
    st.markdown("""
    1. **Busca por Nome** — Descoberta automática de CNPJ + validação Receita Federal
    2. **BrasilAPI** (principal) — Gratuita, sem limite rígido
    3. **ReceitaWS** (fallback) — Gratuita, 3 consultas/min
    """)
    
    st.divider()
    
    # Histórico de consultas
    st.markdown("### 📜 Histórico de Consultas")
    if st.session_state.historico:
        for i, item in enumerate(reversed(st.session_state.historico[-10:])):
            cnpj_fmt = formatar_cnpj(item["cnpj"])
            nome = item.get("nome", "")[:30]
            if st.button(f"🔹 {cnpj_fmt} — {nome}", key=f"hist_{i}"):
                st.session_state.cnpj_input = item["cnpj"]
                st.session_state.executar_cnpj = item["cnpj"]
                st.rerun()
    else:
        st.caption("Nenhuma consulta realizada ainda.")
    
    st.divider()
    st.caption("Dados públicos da Receita Federal do Brasil")
    st.caption("CPFs parcialmente mascarados (LGPD)")

# --- CONTEÚDO PRINCIPAL ---
st.markdown('<p class="main-header">🔍 Consulta CNPJ — Agente IA</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Busque pelo <b>Número do CNPJ</b> ou apenas pelo <b>Nome da Empresa</b></p>', unsafe_allow_html=True)

# Campo de busca (aceita CNPJ ou Nome da Empresa + Cidade/UF opcional)
col_input, col_cidade, col_btn = st.columns([3, 1.5, 1])

with col_input:
    cnpj_input = st.text_input(
        "Digite o CNPJ ou Nome da Empresa",
        placeholder="Ex: Magazine Luiza, Padaria Real ou 47.960.950/0001-21",
        key="cnpj_field",
        label_visibility="collapsed",
        value=st.session_state.get("cnpj_input", ""),
    )

with col_cidade:
    cidade_input = st.text_input(
        "Cidade / UF (opcional para busca por nome)",
        placeholder="Cidade/UF (opcional, ex: Campinas SP)",
        key="cidade_field",
        label_visibility="collapsed",
    )

with col_btn:
    buscar = st.button("🔍 Consultar", type="primary", use_container_width=True)


def _carregar_e_salvar_cnpj(cnpj_alvo: str):
    """Consulta os dados completos de um CNPJ e atualiza o estado da tela."""
    with st.spinner("🔄 Consultando dados completos da empresa na Receita Federal..."):
        resultado = consultar_cnpj(cnpj_alvo)
    if resultado["sucesso"]:
        dados = resultado["dados"]
        fonte = resultado["fonte"]
        st.session_state.ultimo_resultado = (dados, fonte)
        if not any(h["cnpj"] == cnpj_alvo for h in st.session_state.historico[-5:]):
            st.session_state.historico.append({
                "cnpj": cnpj_alvo,
                "nome": dados.get("razao_social", ""),
                "hora": datetime.now().strftime("%H:%M"),
            })
    else:
        st.error(f"❌ {resultado['erro']}")


# Se clicou em um botão de empresa encontrada ou histórico
if st.session_state.get("executar_cnpj"):
    alvo = st.session_state.pop("executar_cnpj")
    _carregar_e_salvar_cnpj(alvo)

# Processar clique em Consultar
if buscar and cnpj_input:
    termo = cnpj_input.strip()
    apenas_digitos = limpar_cnpj(termo)
    tem_letras = bool(re.search(r"[A-Za-zÀ-ÿ]", termo))

    # Caso 1: Digitou o nome da empresa (contém letras)
    if tem_letras:
        st.session_state.ultimo_resultado = None
        with st.spinner(f"🔎 Procurando empresas com o nome '{termo}'..."):
            encontradas = buscar_empresas_por_nome(termo, cidade_input)
        st.session_state.resultados_nome = encontradas
        if not encontradas:
            st.warning("⚠️ Nenhuma empresa encontrada com esse nome. Tente informar também a Cidade/UF ou usar o nome mais específico.")
        elif len(encontradas) == 1:
            # Se achou exatamente 1, já abre os detalhes completos direto
            unica = encontradas[0]
            st.session_state.ultimo_resultado = (unica, "BrasilAPI (Busca por Nome)")
            st.session_state.historico.append({
                "cnpj": limpar_cnpj(unica.get("cnpj", "")),
                "nome": unica.get("razao_social", ""),
                "hora": datetime.now().strftime("%H:%M"),
            })

    # Caso 2: Digitou apenas números/pontuação (CNPJ)
    else:
        st.session_state.resultados_nome = []
        if not validar_cnpj(apenas_digitos):
            st.error("❌ CNPJ inválido! Digite os 14 números do CNPJ ou escreva o **nome da empresa**.")
        else:
            _carregar_e_salvar_cnpj(apenas_digitos)

elif buscar and not cnpj_input:
    st.warning("⚠️ Digite o **nome da empresa** ou o **número do CNPJ** para consultar.")

# Exibir lista de empresas encontradas por nome (quando houver mais de 1 opção)
if len(st.session_state.get("resultados_nome", [])) > 1:
    lista = st.session_state.resultados_nome
    st.markdown(f"### 🏢 {len(lista)} empresas encontradas — escolha uma para ver o quadro societário e dados completos:")
    for idx, emp in enumerate(lista):
        c_num = limpar_cnpj(emp.get("cnpj", ""))
        razao = emp.get("razao_social", "Sem razão social")
        fantasia = emp.get("nome_fantasia", "")
        situacao = emp.get("descricao_situacao_cadastral", "N/A")
        mun_uf = f"{emp.get('municipio', '')}/{emp.get('uf', '')}".strip("/")
        tel = formatar_telefone(emp.get("ddd_telefone_1", ""))

        with st.container(border=True):
            c_info, c_acao = st.columns([4, 1.3])
            with c_info:
                titulo = f"**{razao}**" + (f" ({fantasia})" if fantasia else "")
                st.markdown(titulo)
                st.caption(f"📄 CNPJ: **{formatar_cnpj(c_num)}** · 📍 {mun_uf} · 📞 {tel} · Situação: **{situacao}**")
            with c_acao:
                if st.button("🔍 Ver Detalhes", key=f"sel_emp_{c_num}_{idx}", use_container_width=True, type="primary"):
                    st.session_state.ultimo_resultado = (emp, "BrasilAPI (Busca por Nome)")
                    if not any(h["cnpj"] == c_num for h in st.session_state.historico[-5:]):
                        st.session_state.historico.append({
                            "cnpj": c_num,
                            "nome": razao,
                            "hora": datetime.now().strftime("%H:%M"),
                        })
                    st.rerun()

# Exibir ficha detalhada da empresa selecionada / consultada
if st.session_state.get("ultimo_resultado"):
    item_res = st.session_state.ultimo_resultado
    if isinstance(item_res, tuple):
        dados, fonte = item_res
    else:
        dados, fonte = item_res, "BrasilAPI"

    st.divider()
    st.success(f"✅ Dados oficiais carregados ({fonte})")
    exibir_resultado(dados, fonte)

    cnpj_limpo = limpar_cnpj(dados.get("cnpj", ""))
    st.divider()
    col_exp1, col_exp2, _ = st.columns([1, 1, 2])

    with col_exp1:
        excel_data = gerar_excel(dados)
        nome_arquivo = f"CNPJ_{cnpj_limpo}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
        st.download_button(
            "📥 Baixar Excel",
            data=excel_data,
            file_name=nome_arquivo,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="secondary",
        )

    with col_exp2:
        json_str = json.dumps(dados, ensure_ascii=False, indent=2)
        st.download_button(
            "📥 Baixar JSON",
            data=json_str,
            file_name=f"CNPJ_{cnpj_limpo}.json",
            mime="application/json",
            type="secondary",
        )

# --- ÁREA DE INSTRUÇÕES (quando não há busca) ---
if not st.session_state.get("ultimo_resultado") and not st.session_state.get("resultados_nome"):
    st.markdown("---")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        ### 🔎 Busca por Nome ou CNPJ
        Não tem o número do CNPJ? Basta digitar o **nome da empresa** (e a cidade, se quiser) que o sistema descobre os CNPJs para você.
        """)
    
    with col2:
        st.markdown("""
        ### 👥 Quadro Societário
        Veja todos os sócios, cargos e CPFs (parcialmente mascarados por LGPD).
        """)
    
    with col3:
        st.markdown("""
        ### 📥 Exporte os Dados
        Baixe os resultados em Excel ou JSON para usar em seus sistemas.
        """)
    
    st.markdown("---")
    st.markdown("#### 🧪 Clique para testar (por Nome ou CNPJ):")
    
    exemplos = {
        "Magazine Luiza": "47960950000121",
        "Google Brasil": "06990590000123",
        "Nubank": "18236120000158",
    }
    
    cols = st.columns(len(exemplos))
    for i, (nome, cnpj) in enumerate(exemplos.items()):
        with cols[i]:
            if st.button(f"🔹 {nome}\n{formatar_cnpj(cnpj)}", key=f"ex_{i}"):
                st.session_state.cnpj_input = cnpj
                st.session_state.executar_cnpj = cnpj
                st.rerun()
