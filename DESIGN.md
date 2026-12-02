# DESIGN.md — Pesca ICRJ Analytics Dashboard

## 1. Direção Estética & Tokens OKLCH (Tailwind CSS v4)
- **Identidade:** Painel de telemetria náutica de alto contraste (Dark Mode por padrão, sem ruído visual, inspirado em instrumentos de navegação offshore).
- **Tokens OKLCH (`@theme` em `globals.css`):**
  - `--color-abyss-950: oklch(0.13 0.02 250)` (fundo principal)
  - `--color-abyss-900: oklch(0.17 0.025 250)` (cards e superfícies elevadas)
  - `--color-abyss-800: oklch(0.24 0.03 250)` (bordas sutis `1px`)
  - `--color-sonar-cyan: oklch(0.76 0.14 215)` (métricas primárias, alcance e retenção)
  - `--color-brass-gold: oklch(0.80 0.14 85)` (destaques ICRJ, Collabs e recordes)
  - `--color-kelp-green: oklch(0.72 0.16 155)` (metas atingidas: Skip Rate < 60%, Watch Time > 8.5s)
  - `--color-flare-red: oklch(0.65 0.21 25)` (alertas de compliance: MUSIC, >5 hashtags, Skip Rate > 60%)
  - `--color-salt-100: oklch(0.95 0.01 250)` (tipografia principal)
  - `--color-salt-400: oklch(0.68 0.02 250)` (labels e metadados)
- **Tipografia & Números:** `tabular-nums` obrigatório em todos os KPIs, tabelas e badges de variação.

## 2. Arquitetura de Telas (5 Visões + Briefing + Print Mode)
1. **Visão 1 — Pulso Executivo & Audiência:** Cards KPI (`2.536` seguidores, crescimento anualizado, alcance 90d, `% NON_FOLLOWER`, `profile_links_taps`), série diária real de 91 dias (`reach` + `follows`), horário nobre da base (`online_followers` em BRT), breakdown por superfície (`Reels`, `Stories`, `Carrossel`, `Feed`) e pirâmide demográfica.
2. **Visão 2 — Matriz de Pilares & Algoritmo 2026:** Comparativo Real vs. Meta dos 5 Pilares Editoriais, duplo denominador de engajamento (`ER / Alcance` + `ER / Seguidor`), dispersão de Reels (`reels_skip_rate` com referências `< 50%` elite, `< 60%` meta e `65,5%` média 1K–5K + tendência dos últimos 10 Reels), `total_views` vs. `views` e multiplicador real de Collabs (`1,84x`).
3. **Visão 3 — Sala de Guerra (Mídias, Stories & Voz do Pescador):** Catálogo filtrável por modalidade, origem (`Próprios` / `Collabs`) e busca textual, exibindo score de SEO, slides, elegibilidade de Boost e duplo ER; funil de Stories por duração e hora BRT; intenções NLP e top termos/bigramas sobre comentários anonimizados (SHA-256 + scrubber de PII).
4. **Visão 4 — Estratégia, Concorrentes & Sazonalidade:** Matriz de Decisão Executiva com os 8 KPIs compostos do Guia API v27.0, Benchmarking Competitivo ao vivo via `business_discovery`, Radar Sazonal de 12 meses (torneios ICRJ, oceanografia RJ e defesos FIPERJ/IBAMA) e Playbook de 10 dias de torneio (`D-7` a `D+3`).
5. **Visão 5 — Auditoria de Compliance 2026, SEO da Bio & Briefing:** Diagnóstico ao vivo dos 6 critérios de SEO do Perfil/Bio com cópia rápida da Bio em 3 blocos e links de atribuição DM (`ig.me/m/pesca.icrj?ref=`), auditoria dos 16 posts com alerta (`MUSIC` ou `> 5 hashtags`) e renderização completa do relatório `insights_semana.md`.
6. **Modo Relatório Diretoria (`@media print`):** Botão "Exportar Relatório PDF" que oculta navegação/botões e converte a tela para fundo branco limpo com cabeçalho institucional do Departamento de Pesca do ICRJ.