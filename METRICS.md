# Catálogo de Métricas & Granularidade — Nautilus IG Analytics (`@pesca.icrj`)

Este documento detalha **quais métricas** o projeto coleta na **Meta Graph API v27.0** (e via seed CSV opcional de Stories), **em qual granularidade** elas são armazenadas no warehouse DuckDB (`pesca_icrj.duckdb`) e **quais indicadores derivados e modelos estatísticos** são calculados na API e no Dashboard.

---

## 1. Mapa Geral de Cobertura e Granularidade

| Domínio | Tabela(s) DuckDB | Granularidade | Janela / Cobertura |
| :--- | :--- | :--- | :--- |
| **Perfil da Conta** | `dim_account` | 1 linha por conta | Snapshot mais recente |
| **Série Diária da Conta** | `fact_account_daily_snapshot` | 1 linha por dia (`date_key`) | Últimos 90–91 dias (`time_series`) + rollback diário 3d |
| **Janelas & Superfícies** | `fact_account_window_summary` | 1 linha por janela (`window_days` = 30d ou 1d) | 3 fatias de 30d (90d) + 3 fatias de 1d |
| **Horários Ativos** | `fact_online_followers` | 1 linha por hora BRT (`00h`–`23h`) | Média móvel dos últimos 28 dias |
| **Demografia** | `fact_audience_demographics`, `fact_engaged_demographics` | 1 linha por `(week_key, dimension_type, dimension_value)` | Semanal (`this_month` via API) |
| **Mídias & Reels** | `dim_media`, `fact_media_performance_cohort` | 1 linha por `(media_sk, snapshot_date_key)` | Backfill 730d / Daily 35d + rótulo de coorte (`D+1`, `D+7`, `D+28`, `latest`) |
| **Stories** | `fact_story_insights` | 1 linha por `story_media_id` | API: últimas 24h; CSV Seed: histórico exportado |
| **Comentários (LGPD/NLP)** | `fact_media_comments` | 1 linha por `comment_id` | Até 10 páginas (500 comentários) por mídia própria |
| **Benchmarking Competitivo** | `fact_competitor_benchmark` | 1 linha por conta (`username`) | Últimos 12 posts públicos por conta (`WATCHLIST` + própria) |

---

## 2. Conta, Série Diária, Superfícies & Audiência

### 2.1 Perfil da Conta (`dim_account`)
- **Fonte:** `GET /{ig_user_id}`
- **Campos coletados:** `ig_user_id`, `username`, `name`, `biography`, `website`, `followers_count`, `follows_count`, `media_count`, `updated_at`.
- **Uso analítico (Auditoria SEO 2026):** `audit_profile_seo()` avalia 6 critérios sobre `name`, `biography` e `website` (palavras-chave no Nome, marco `1934`, menção às 5 modalidades, sedes Urca/Cabo Frio/Angra, CTA explícito e protocolo `https://`).

### 2.2 Série Diária (`fact_account_daily_snapshot`) & Detecção de Anomalias STL
- **Fonte:** `GET /{ig_user_id}/insights` com `period=day`, `metric_type=time_series` em 3 fatias determinísticas de 30 dias (`since`/`until`).
- **Métricas diárias:**
  - `reach` (alcance diário real em toda a janela de 90 dias).
  - `follows` (via `follower_count` na fatia mais recente `<= 30d`).
  - No modo `daily` (rollback 3 dias), também grava `delta_followers`, `views`, `accounts_engaged`, `unfollows`, `profile_links_taps`, `reach_follower` e `reach_non_follower`.
- **Enriquecimento calendário (`dim_date`):** cada `date_key` cruza com `day_of_week`, `is_weekend`, `icrj_tournament_flag` e `defeso_alert_flag`.
- **Modelo estatístico aplicado (`detect_reach_anomalies_stl`):**
  - Decomposição **STL** (período semanal = 7 dias) sobre $\log(1 + \text{reach})$ + **Modified Z-Score (MAD)** de Iglewicz & Hoaglin.
  - Classifica cada dia em `normal`, `spike` ($M > 3{,}5$) ou `drop` ($M < -3{,}5$) e calcula `stl_expected_reach`.

### 2.3 Janelas Consolidadas & Breakdown por Superfície (`fact_account_window_summary`)
- **Fonte:** `GET /{ig_user_id}/insights` com `metric_type=total_value` (regra v27.0: leitura em `total_value.value`).
- **Métricas de funil:** `reach`, `views`, `accounts_engaged`, `total_interactions`, `follows`, `unfollows`, `delta_followers`, `profile_links_taps` (cliques no link da bio).
- **Breakdowns coletados:**
  - `breakdown=follow_type` → separa `follows` (`FOLLOWER`), `unfollows` (`NON_FOLLOWER`) e `reach_follower` vs. `reach_non_follower`.
  - `breakdown=media_product_type,follow_type` → detalha **Views e Reach por superfície**:
    - `reach_reels`, `reach_carousel`, `reach_post`, `reach_story`
    - `views_reels`, `views_carousel`, `views_post`, `views_story`
- **KPIs derivados:**
  - `non_follower_share_pct` ($\text{reach\_non\_follower} \div (\text{reach\_follower} + \text{reach\_non\_follower})$)
  - `bio_tap_rate_pct` ($\text{profile\_links\_taps} \div \text{reach}$)
  - `annualized_growth_pct` (crescimento líquido dos últimos 90d anualizado para 365d).

### 2.4 Horários Ativos & Demografia
- **Horários online (`fact_online_followers`):** `metric=online_followers` (`period=lifetime`, últimos 28 dias). Converte as chaves horárias de **PST (`America/Los_Angeles`) para UTC e BRT (`America/Sao_Paulo`)**, calculando `avg_online_followers` e `days_sampled` para cada uma das 24 horas.
- **Demografia comparativa:**
  - `fact_audience_demographics` (`follower_demographics`) — base total de seguidores.
  - `fact_engaged_demographics` (`engaged_audience_demographics`) — quem interagiu no mês.
  - **Dimensões:** `age` (faixas etárias), `gender` (`M`, `F`, `U`), `city` (Top 10 cidades) e `country` (Top 10 países), com `count` e `share_pct`.

---

## 3. Catálogo de Mídias, Reels & Rigor Estatístico

### 3.1 Metadados & Enriquecimento Determinístico (`dim_media`)
- **Fonte:** `GET /{ig_user_id}/media` e `GET /{ig_user_id}/collaborative_media`.
- **Campos coletados da API:** `ig_media_id`, `owner_username`, `media_type` (`VIDEO`, `CAROUSEL_ALBUM`, `IMAGE`), `media_product_type` (`REELS`, `FEED`, `AD`), `published_at_utc` / `published_at_brt`, `media_audio_type` (`ORIGINAL_SOUND`, `MUSIC`, etc.), `is_shared_to_feed`, `carousel_children_count` (qtd. de slides via `children{id}`), `boost_eligible` (`boost_eligibility_info.eligible_to_boost`), `caption`, `permalink`.
- **Enriquecimento local (`classifier.py`):**
  - `is_external_collab` (quando `owner_username != "pesca.icrj"`).
  - `hashtag_count` (contagem via regex de `#termo` válido; teto de compliance = 5).
  - `editorial_pillar` (5 pilares estratégicos) e `fishing_modality` (5 modalidades ICRJ + Institucional).
  - `seo_score` (0–100): avalia 1ª linha informativa ("Title Tag", até 35 pts), entidades geográficas e de pesca (até 30 pts), densidade de microartigo (até 20 pts) e conformidade de 1–5 hashtags (15 pts).

### 3.2 Performance por Mídia & Coorte (`fact_media_performance_cohort`)
- **Fonte:** `GET /{ig_media_id}/insights` (para mídias próprias; collabs externas têm `/insights` bloqueado pela Meta v27.0).
- **Métricas de Feed & Carrossel:** `views`, `reach`, `likes`, `comments`, `shares`, `saved`, `reposts`, `follows`, `profile_visits`, `total_views`, `total_likes`, `total_comments`.
- **Métricas exclusivas de Reels:**
  - `reels_skip_rate` (% de abandono nos primeiros 3 segundos)
  - `reels_avg_watch_time_ms` (convertido para `avg_watch_sec`)
  - `reels_total_view_time_ms`
- **Lift Pago / Crosspost:** `paid_views = max(0, total_views - views)`.
- **Controle de maturação e coorte:** cada registro recebe `post_age_days` e `cohort_label` (`D+1`, `D+7`, `D+28`, `latest`). Análises inferenciais filtram `is_mature = (post_age_days >= 2)` para absorver a latência de 48h da Meta.

### 3.3 KPIs Derivados & Modelos Estatísticos por Mídia
- **Taxas por mídia:**
  - `er_reach_pct` = $(\text{likes} + \text{comments} + \text{shares} + \text{saved}) \div \text{reach} \times 100$
  - `er_follower_pct` e `er_follower_calibrated_pct` (usando reconstrução histórica da base de seguidores na data do post via `estimate_historical_followers_map`)
  - `sends_per_reach_pct` = $\text{shares} \div \text{reach} \times 100$
  - `save_rate_pct` = $\text{saved} \div \text{reach} \times 100$
  - `likes_per_reach_pct` = $\text{likes} \div \text{reach} \times 100$
  - `follow_efficiency_pct` = $\text{follows} \div \text{reach} \times 100$
  - `replay_ratio` = $\text{views} \div \text{reach}$
- **Quadrantes de Reels (`classify_reel_quadrant`):** cruza `skip_rate` (corte 60%) × `avg_watch_sec` (corte 8,5s) em `Q1_VENCEDOR`, `Q2_MIOLO_FORTE_GANCHO_FRACO` (fila cirúrgica de reedição dos 3s iniciais), `Q3_ISCO_SEM_ENTREGA` e `Q4_DESALINHAMENTO`.
- **Agregação robusta & Inferência (`stats_engine.py` & `services.py`):**
  - **Mediana + Q1/Q3/IQR** + **Nível de Evidência** (`Consolidado n>=8`, `Moderado 5-7`, `Exploratório n<5`).
  - **Empirical Bayes Shrinkage (`empirical_bayes_shrinkage`)** em escala $\log(1+x)$ para pilares e modalidades com poucos posts.
  - **Mann-Whitney U + Bootstrap IC 95% (2.000 reamostragens)** para comparar Collab vs. Solo.
  - **Kruskal-Wallis** para diferenças entre formatos e entre pilares.
  - **Regressão Log-Linear (OLS HC3 + Quantílica na Mediana q50)** controlando confounders (`is_external_collab`, `is_reel`, `is_carousel`, `is_competition_pillar`).
  - **Linha de Base Congelada (`compute_frozen_baseline_90d`)** para ciclos de experimentação de 4 semanas.
  - **Breakout por Formato ($\ge 2\times$ Mediana de Reach)**, **Profundidade de Carrosséis (`2–5`, `6–10`, `11–20` slides — Eden 2026)**, **Sinais de Legenda** (perguntas/convite à conversa vs. comentários, legendas $\ge 400$ chars e detecção de hashtags genéricas) e **Calibragem por Porte da Conta (Socialinsider 2026)**.

---

## 4. Stories (`fact_story_insights`)

- **Duas fontes complementares (merge não-destrutivo por `story_media_id`):**
  1. **Meta Graph API v27.0** (`GET /{ig_user_id}/stories` + `/{story_id}/insights`, apenas últimas 24h): `views`, `reach`, `likes`, `shares`, `replies`, `profile_visits`, `navigation`, `follows`, além do breakdown `story_navigation_action_type` (`tap_forward`, `tap_back`, `tap_exit`, `swipe_forward`).
  2. **Seed CSV do Meta Business Suite** (`stories_seed.py`, histórico completo): `duration_sec`, `views`, `reach`, `likes`, `shares`, `replies`, `profile_visits`, `sticker_taps`, `navigation`, `link_clicks`, `follows`, `low_volume_flag`.
- **Agregações no Dashboard:**
  - Taxa de resposta ponderada (`total_replies / total_reach`) e % de Stories com $\ge 1$ resposta (tratamento zero-inflated).
  - Quebra por **faixa de duração** (`Estático 0s`, `Curto 1-15s`, `Médio 16-30s`, `Longo 31-60s`) e **janela horária BRT** (`00h`–`23h`), incluindo `med_sticker_pct` e `med_link_pct`.
  - Taxas de navegação (`tap_back_rate_pct`, `tap_exit_rate_pct`, `swipe_forward_rate_pct`) quando há frames coletados via API.

---

## 5. Voz do Pescador — Comentários (`fact_media_comments`)

- **Fonte:** `GET /{ig_media_id}/comments` (paginado até 10 páginas por mídia própria).
- **Conformidade LGPD (`lgpd.py`):**
  - `author_hash_sha256`: hash SHA-256 irreversível sobre `from.id` + `username` (identificadores descartados antes da gravação).
  - `text` sanitizado: substituição de e-mails (`[EMAIL_LGPD]`), CPFs (`[CPF_LGPD]`), telefones BR (`[FONE_LGPD]`) e `@menções` de terceiros (`[MENTION_LGPD]`), preservando apenas `@pesca.icrj` e `@iateclubedoriodejaneiro`.
  - Flags auditáveis: `pii_scrubbed` e `has_friend_mention`.
- **NLP Determinístico (`nlp.py`):**
  - Classificação em 5 intenções: `Elogio_Torcida`, `Especie_Tecnica`, `Duvida_Regulamento_Inscricao`, `Marcacao_Amigos` e `Outros` (geral e cruzada por pilar editorial).
  - Extração de **Top 15 unigramas** e **Top 12 bigramas** em português sem stopwords.

---

## 6. Benchmarking Competitivo (`fact_competitor_benchmark`)

- **Fonte:** `business_discovery.username(...)` na Meta Graph API v27.0 para 11 contas de referência + baseline da própria conta (últimos 12 posts).
- **Regra v27.0:** `view_count` é propositalmente ignorado devido à subcontagem conhecida na API; a comparação usa apenas métricas públicas consistentes.
- **Métricas por conta:** `followers_count`, `media_count`, `sampled_posts`, `posts_per_week` (cadência semanal), `median_likes`, `median_comments`, `median_public_eng`, `er_follower_pct` ($\text{median\_public\_eng} \div \text{followers\_count} \times 100$) e mix de formatos (`reels_share_pct`, `carousel_share_pct`, `image_share_pct`).

---

## 7. Campos Reservados / Limitações Atuais

- **Colunas reservadas no schema (`NULL` no momento):** `dim_media.is_ai_generated`, `dim_media.has_location` (gravado como `FALSE`), e `fact_media_performance_cohort.bio_link_clicked` (a API v27.0 não retorna essa métrica por post individual nos endpoints usados).
- **Collabs externas:** `dim_media` registra metadados, curtidas e comentários públicos via `/collaborative_media`, mas `reach`, `views`, `saves`, `shares` e métricas de Reels ficam `NULL` por bloqueio de permissão da Meta para quem não é o autor principal.
- **Navegação de Stories (`tap_back` / `tap_exit` / `swipe_forward`):** só existe na API para Stories ativos nas últimas 24h; o CSV histórico do Business Suite não exporta esse breakdown, portanto essa seção só popula quando o extrator roda com Stories no ar.
