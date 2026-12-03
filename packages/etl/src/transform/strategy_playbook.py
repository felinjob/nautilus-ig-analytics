"""Regras estratégicas, calendário sazonal ICRJ e Matriz dos 8 KPIs Executivos (2026)."""

from __future__ import annotations

from typing import Any

# Calendário Anual Integrado (Dossiê Estratégico págs. 16-21)
MONTHLY_CALENDAR_ICRJ: dict[int, dict[str, Any]] = {
    1: {
        "month_name": "Janeiro",
        "quarter": "Q1",
        "tournaments": ["Cabo Frio Marlin Invitational (janelas 09–17/01 e 23–31/01)"],
        "oceanography": (
            "Pico da Ressurgência de Cabo Frio (águas até 14 °C) + "
            "pico de Marlim-Azul e Dourado."
        ),
        "defesos": ["Proibição permanente: Mero (Brasil) e Lagosta (RJ)"],
        "priority_pautas": [
            "Cobertura diária na subsede de Cabo Frio (píer revitalizado)",
            "Reel educativo: 'Por que a água gela no verão em Cabo Frio e atrai cardumes?'",
            "Bandeiras de soltura hasteadas de ponta-cabeça no outrigger",
        ],
    },
    2: {
        "month_name": "Fevereiro",
        "quarter": "Q1",
        "tournaments": ["Estadual de Caça Submarina (calendário CBPDS/FEPDSRJ)"],
        "oceanography": "Ressurgência ativa + Dourado-do-mar próximo aos costões fluminenses.",
        "defesos": ["Proibição permanente: Mero e Lagosta (RJ)"],
        "priority_pautas": [
            "Balanço científico do Projeto Marlim (tags pop-up satelitais ARGOS / ICCAT)",
            "Bastidores de segurança em duplas e apneia na Pesca Submarina",
        ],
    },
    3: {
        "month_name": "Março",
        "quarter": "Q1",
        "tournaments": [
            "Aniversário do Depto. de Pesca (08/03) & 1ª Competição do Brasil (25/03/1934)"
        ],
        "oceanography": "Final da janela de verão de peixes de bico próximos à costa.",
        "defesos": ["Proibição permanente: Mero e Lagosta (RJ)"],
        "priority_pautas": [
            "Série especial Memória 1934 (acervo Flickr vs. geração atual Old Salts & Young Guns)",
            "Preparação das equipes classificadas do ICRJ para o Mundial OWC na Costa Rica",
        ],
    },
    4: {
        "month_name": "Abril",
        "quarter": "Q2",
        "tournaments": [
            "Offshore World Championship — OWC Costa Rica",
            "Festa Temática de Encerramento da Oceânica (11/04)",
            "Início da Pesca Costeira Anual",
        ],
        "oceanography": "Transição outonal e entrada de cardumes costeiros nas ilhas do RJ.",
        "defesos": ["Alerta prévio: verificar regras estuarinas locais do Robalo (maio–junho)"],
        "priority_pautas": [
            "Collab internacional acompanhando delegação ICRJ no OWC (Costa Rica)",
            "Aftermovie da Festa de Encerramento na pérgula + cortes do Encontro de Comandantes",
        ],
    },
    5: {
        "month_name": "Maio",
        "quarter": "Q2",
        "tournaments": [
            "Torneio de Pesca de Cais — 1ª Etapa (09/05)",
            "Open 25 Iscas Artificiais (30/05)",
            "Pesca Costeira Anual",
        ],
        "oceanography": "Águas costeiras estabilizadas; alta atividade em ilhas e costões.",
        "defesos": [
            "Defeso do Robalo (01/05–30/06 — confirmar portarias FIPERJ/IBAMA vigentes)",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Carrossel técnico de slow/speed jigging e assist hooks para o Open 25",
            "Cobertura familiar no cais (pais, filhos e iniciação infantil)",
        ],
    },
    6: {
        "month_name": "Junho",
        "quarter": "Q2",
        "tournaments": [
            "Open 25 Iscas Artificiais (20/06 e 27/06)",
            "Pesca Costeira Anual",
            "Campanha Global #igfaday (01 a 07/06)",
        ],
        "oceanography": "Entrada de cardumes de inverno (Anchova e Corvina) na costa do RJ.",
        "defesos": ["Defeso do Robalo até 30/06 + Proibição permanente: Mero e Lagosta (RJ)"],
        "priority_pautas": [
            "Adesão institucional ao #igfaday (@theigfa) celebrando protocolo Keep Fish Wet",
            "Guia prático: regra dos 10 segundos fora d'água e circle hooks",
        ],
    },
    7: {
        "month_name": "Julho",
        "quarter": "Q3",
        "tournaments": [
            "Pesca de Cais — 2ª Etapa Julina (11/07)",
            "Torneio Aniversário ICRJ de Pesca Submarina (11/07)",
        ],
        "oceanography": "Cardumes de inverno (Anchova e Corvina) em plena atividade costeira.",
        "defesos": [
            "Alerta preventivo: início do Defeso dos Grandes Peixes Recifais em 01/08",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Tradição familiar da Etapa Julina no cais da Urca",
            "Carrossel salvável (6–10 slides) sobre Defeso dos Recifais (Badejos/Garoupa/Caranha)",
        ],
    },
    8: {
        "month_name": "Agosto",
        "quarter": "Q3",
        "tournaments": ["Open 25 Invitational (08/08 e 29/08)"],
        "oceanography": (
            "Inverno marinho fluminense; foco em espécies pelágicas costeiras permitidas."
        ),
        "defesos": [
            "Defeso Grandes Peixes Recifais (01/08–30/09: Sirigado, Badejos, Garoupa, Caranha)",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Revisão de tralhas, carretilhas e linhas preparando a temporada oceânica",
            "Cobertura tática das etapas do Open 25 Invitational",
        ],
    },
    9: {
        "month_name": "Setembro",
        "quarter": "Q3",
        "tournaments": [
            "Open 25 Invitational (12/09)",
            "Pesca de Cais — 3ª Etapa (19/09)",
        ],
        "oceanography": "Início da primavera e reativação gradual dos ventos de nordeste.",
        "defesos": [
            "Defeso Grandes Recifais (até 30/09)",
            "Defeso Cherne-verdadeiro e Peixe-batata (01/09–31/10)",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Aquecimento oficial da Temporada Oceânica + convocação de equipes",
            "Carrossel de serviço sobre encerramento/vigência dos defesos de primavera",
        ],
    },
    10: {
        "month_name": "Outubro",
        "quarter": "Q4",
        "tournaments": [
            "Pesca de Cais — 4ª Etapa (03/10)",
            "Abertura da Temporada Oceânica & Marlin Rio (17/10 e 22–25/10)",
        ],
        "oceanography": "Início da Ressurgência de primavera e chegada dos peixes de bico.",
        "defesos": [
            "Defeso Cherne-verdadeiro e Peixe-batata (até 31/10)",
            "Defeso Caranguejo-uçá (machos 01/10–30/11; fêmeas 01/10–31/12)",
        ],
        "priority_pautas": [
            "Largadas às 5h da manhã na Urca em Reels cinematográficos com som original",
            "Apresentação da Outboard Division como porta de entrada para novas lanchas",
        ],
    },
    11: {
        "month_name": "Novembro",
        "quarter": "Q4",
        "tournaments": [
            "Torneios Peixes de Bico, Peixes de Oceano & Outboard Division",
            "Offshore 27,5' (28 ou 29/11)",
            "Pesca de Cais — 5ª Etapa",
        ],
        "oceanography": "Águas quentes azuis offshore + alta incidência de marlins e sailfish.",
        "defesos": [
            "Defeso Caranguejo-uçá (machos e fêmeas)",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Pódios em Collab com @iateclubedoriodejaneiro e equipes campeãs em até 24h",
            "Reels de liberação limpa na água (Keep Fish Wet) com locução curta",
        ],
    },
    12: {
        "month_name": "Dezembro",
        "quarter": "Q4",
        "tournaments": [
            "Etapas finais Peixes de Bico / Oceano / Outboard & Offshore 27,5' (05–06/12)",
            "Convocação Cabo Frio Marlin Invitational (Janeiro)",
        ],
        "oceanography": "Fortalecimento da Ressurgência de Cabo Frio e alta temporada oceânica.",
        "defesos": [
            "Defeso Caranguejo-uçá (fêmeas até 31/12)",
            "Proibição permanente: Mero e Lagosta (RJ)",
        ],
        "priority_pautas": [
            "Retrospectiva anual de solturas e troféus do Departamento de Pesca",
            "Ciclo D-7 de convocação e inscrições para o Cabo Frio Marlin Invitational",
        ],
    },
}

TOURNAMENT_10_DAY_PLAYBOOK: tuple[dict[str, str], ...] = (
    {
        "phase": "D-7 a D-5",
        "title": "Convocação & Serviço",
        "format": "Carrossel 4:5 (1080×1350) + Story Link Sticker + Canal de Transmissão",
        "goal": "Abrir inscrições em pescaicrj.com, divulgar janelas extras e regulamento.",
    },
    {
        "phase": "D-2",
        "title": "Aquecimento em Collab",
        "format": "Reel curto (15–25s) em Collab",
        "goal": (
            "Melhores momentos da edição anterior com "
            "@iateclubedoriodejaneiro e patrocinadores."
        ),
    },
    {
        "phase": "D-1",
        "title": "Briefing de Comandantes",
        "format": "Sequência de Stories (16–30s) + Protocolo Keep Fish Wet",
        "goal": (
            "Entrega de kits, regras de filmagem de soltura e "
            "QR Code de coleta sem compressão."
        ),
    },
    {
        "phase": "Dia D",
        "title": "Largada 5h & Tempo Real",
        "format": "Stories + Flashes Starlink Mini no Canal + Reel rápido (15–30s)",
        "goal": (
            "Saída das lanchas, ação na água e bandeiras de soltura "
            "de ponta-cabeça na chegada."
        ),
    },
    {
        "phase": "D+1 (até 24h)",
        "title": "Pódio Oficial pesquisável (SEO)",
        "format": "Carrossel limpo (6–10 slides) em Collab com campeões",
        "goal": "Legenda microartigo indexável no Google + marcação das tripulações.",
    },
    {
        "phase": "D+2 a D+3 (até 72h)",
        "title": "Aftermovie & Acervo Flickr",
        "format": "Reel cinematográfico (30–60s) com som original/licenciado + Story Link Flickr",
        "goal": "Consolidar watch time, sends per reach e tráfego para o álbum 4K/6K no Flickr.",
    },
)

# Contas de referência para Business Discovery (Dossiê Estratégico Seção 1)
COMPETITOR_WATCHLIST: tuple[tuple[str, str], ...] = (
    ("iateclubedoriodejaneiro", "Clube Mãe ICRJ"),
    ("yachtclubedabahia", "Clubes Náuticos"),
    ("cbpds_oficial", "Entidades & Submarina"),
    ("_anepe", "Entidades & Defesa"),
    ("theigfa", "Conservação & Recordes"),
    ("thebillfishfoundation", "Ciência & Tagging"),
    ("merosdobrasil", "Ciência & Conservação RJ"),
    ("projetoalbatroz", "Ciência & Conservação RJ"),
    ("whitemarlinopen", "Torneios Globais"),
    ("fishbisbees", "Torneios Globais"),
    ("leogafanha", "Criadores Água Salgada RJ"),
    ("fabio_baca", "Criadores Pesca Brasil"),
)

# Benchmarks empíricos 2026 por porte de conta (Socialinsider 2026 — 9,8M posts)
ACCOUNT_TIER_BENCHMARKS_2026: tuple[dict[str, Any], ...] = (
    {
        "tier": "1K – 5K",
        "min_followers": 0,
        "max_followers": 5000,
        "reels_reach_rate_pct": 9.78,
        "carousel_reach_rate_pct": 8.80,
        "image_reach_rate_pct": 7.00,
        "avg_skip_rate_pct": 65.50,
        "recommended_mix": (
            "50–60% Reels (30s–179s + Trial Reels) · "
            "25–35% Carrosséis (8–20 slides) · 10–15% Fundo/Avisos"
        ),
        "implication": (
            "Priorizar Reels + Trial Reels para romper a bolha inicial e "
            "Carrosséis 8–20 slides para salvamentos."
        ),
    },
    {
        "tier": "5K – 10K",
        "min_followers": 5001,
        "max_followers": 10000,
        "reels_reach_rate_pct": 7.55,
        "carousel_reach_rate_pct": 7.40,
        "image_reach_rate_pct": 6.35,
        "avg_skip_rate_pct": 65.30,
        "recommended_mix": (
            "50–60% Reels de descoberta · 25–35% Carrosséis salváveis · 10–15% Fundo/Avisos"
        ),
        "implication": "Equilibrar Reels de descoberta com carrosséis salváveis de 8–20 slides.",
    },
    {
        "tier": "10K – 50K",
        "min_followers": 10001,
        "max_followers": 50000,
        "reels_reach_rate_pct": 7.10,
        "carousel_reach_rate_pct": 6.40,
        "image_reach_rate_pct": 5.50,
        "avg_skip_rate_pct": 63.40,
        "recommended_mix": "50% Reels & Séries (Linked Reels) · 35% Carrosséis · 15% Conversão DM",
        "implication": (
            "Consolidar séries recorrentes (Linked Reels) e automação de DM (Comment-to-DM)."
        ),
    },
    {
        "tier": "50K – 100K",
        "min_followers": 50001,
        "max_followers": 100000,
        "reels_reach_rate_pct": 5.60,
        "carousel_reach_rate_pct": 5.85,
        "image_reach_rate_pct": 4.70,
        "avg_skip_rate_pct": 62.60,
        "recommended_mix": "40–50% Reels · 35–45% Carrosséis longos (10–20 slides) · 10–15% Fundo",
        "implication": (
            "Carrosséis já superam Reels em alcance relativo; ampliar proporção de 10–20 slides."
        ),
    },
    {
        "tier": "100K – 1M",
        "min_followers": 100001,
        "max_followers": 100000000,
        "reels_reach_rate_pct": 5.00,
        "carousel_reach_rate_pct": 6.00,
        "image_reach_rate_pct": 5.00,
        "avg_skip_rate_pct": 60.50,
        "recommended_mix": "40% Reels · 45% Carrosséis profundos · 15% Fundo & Partnership Ads",
        "implication": "Carrosséis viram motor principal de alcance e retenção da base.",
    },
)


def resolve_account_tier(followers_count: int) -> dict[str, Any]:
    """Retorna o benchmark Socialinsider 2026 correspondente ao porte da conta."""
    for spec in ACCOUNT_TIER_BENCHMARKS_2026:
        if spec["min_followers"] <= followers_count <= spec["max_followers"]:
            return dict(spec)
    return dict(ACCOUNT_TIER_BENCHMARKS_2026[0])


# Cadência de Governança & Auditoria Técnica 2026 (Framework 4 Camadas)
GOVERNANCE_CADENCE_2026: tuple[dict[str, str], ...] = (
    {
        "frequency": "Semanal (15 min)",
        "indicator": "Skip Rate (0–3s) & Curva no Edits",
        "target": "< 40% saudável · < 50% elite · > 50–60% alerta (média marcas: 60–65%)",
        "action": (
            "Regravar apenas os 3s iniciais com gancho visual + promessa direta e "
            "retestar em Trial Reel."
        ),
    },
    {
        "frequency": "Semanal (15 min)",
        "indicator": "Sends/Reach & Save Rate (Dark Social)",
        "target": "Superar a mediana dos últimos 30d da própria conta",
        "action": (
            "Dobrar pilares acima da mediana; transformar temas de alto save em "
            "Carrosséis de 11–20 slides."
        ),
    },
    {
        "frequency": "Semanal (15 min)",
        "indicator": "Story Reply Rate & Retenção de Frames",
        "target": "Respostas 1%–3%+ do alcance · Conclusão 65–70%+ · Saída 1º frame < 24%",
        "action": (
            "Encurtar sequências para 2–7 frames/dia, vídeos < 10s legendados e "
            "abrir com enquete/gancho."
        ),
    },
    {
        "frequency": "Mensal",
        "indicator": "Conversão DM (Comment-to-DM) & WhatsApp",
        "target": (
            "1ª resposta < 10–30s · Limite oficial 750 resp./h · "
            "Sem botões quick-reply (out/2026)"
        ),
        "action": (
            "Usar gatilho de palavra-chave nos comentários pedindo digitação de contato "
            "ou ponte para WhatsApp."
        ),
    },
    {
        "frequency": "Mensal",
        "indicator": "Google Search Console (Instagram) & GEO",
        "target": (
            "Crescimento de impressões/cliques no Google e Bio atualizada p/ ChatGPT "
            "(42% citações)"
        ),
        "action": (
            "Conectar perfil como platform property no Search Console; manter legendas "
            "400+ chars e Alt Text."
        ),
    },
    {
        "frequency": "Mensal",
        "indicator": "Account Status, Direitos Musicais & SPA/MF",
        "target": (
            "Selos verdes em Status da Conta · 0 faixas MUSIC comerciais · "
            "0 sorteios sem SPA/MF"
        ),
        "action": (
            "Revisar elegibilidade de recomendação; usar só Meta Sound Collection/Original "
            "e evitar sorteios irregulares."
        ),
    },
)
