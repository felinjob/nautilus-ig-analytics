# AGENTS.md — Governança Técnica Pesca ICRJ Analytics

## 1. Arquitetura & Stack (Windows Nativo)
- **Monorepo:**
  - `packages/etl`: Python 3.12+, gerenciado via `uv` (`httpx`, `duckdb`, `pandas`, `pydantic`, `python-dotenv`, `ruff`).
  - `notebooks/`: Jupyter Notebooks para estatística de coortes, correlação sazonal e NLP.
  - `apps/dashboard`: Next.js 16 (App Router), TypeScript strict, Tailwind CSS v4, Feature-Sliced Design.
- **Persistência Única:** DuckDB local em `data/warehouse/pesca_icrj.duckdb`. Processos de leitura (Jupyter e Next.js) DEVEM abrir conexão com `read_only=True`.
- **Segurança:** Nunca ler, imprimir em logs ou expor o conteúdo de `.env`. Enviar o token exclusivamente via header `Authorization: Bearer <token>`, nunca em query string.

## 2. Regras Inegociáveis da Meta Graph API v27.0
- **Host:** `https://graph.facebook.com/v27.0` (System User Token / Facebook Login).
- **Sintaxe Bloqueada na v27.0:** Proibido usar `?ids=`, `.as()`, `asyncbatch`, `date_format`, `metadata=1` ou `?method=delete`.
- **Parsing & Paginação:** Ler métricas em `total_value.value` (não `values[0].value`). Gerar fatias `since`/`until` (máx. 30 dias em Unix timestamp) deterministicamente no código; não confiar em links `paging.next` do endpoint `/insights`.
- **Rate Limit & Resiliência:** Inspecionar o header `X-Business-Use-Case-Usage` a cada resposta e aplicar backoff preventivo se `call_count`, `total_cputime` ou `total_time >= 75`. Se receber HTTP Error `190`, abortar imediatamente sem loop de retentativa e emitir alerta crítico.
- **Rollback Sync:** Reprocessar diariamente os últimos 3 dias para absorver a latência de até 48h da Meta.
- **Business Discovery:** Coletar apenas `followers_count`, `media_count`, `like_count`, `comments_count`, `caption`, `timestamp`, `media_type` (ignorar `view_count` devido a subcontagem conhecida na API).
- **Conformidade LGPD:** Aplicar hash SHA-256 irreversível sobre `username` e `from.id` nos comentários antes de gravar no DuckDB.

## 3. Modelagem Dimensional (Esquema Estrela)
- `dim_account` (`account_sk`, `ig_user_id`, `username`, `followers_count`, `media_count`, `updated_at`)
- `dim_media` (`media_sk`, `ig_media_id`, `owner_username`, `is_external_collab`, `media_type`, `media_product_type`, `published_at_utc`, `published_at_brt`, `media_audio_type`, `hashtag_count`, `has_location`, `editorial_pillar`, `fishing_modality`, `caption`, `permalink`)
- `dim_date` (`date_key`, `full_date`, `day_of_week`, `month`, `quarter`, `is_weekend`, `icrj_tournament_flag`, `defeso_alert_flag`)
- `fact_account_daily_snapshot` (`account_sk`, `date_key`, `followers_count`, `delta_followers`, `reach`, `views`, `accounts_engaged`, `follows`, `unfollows`, `profile_links_taps`, `reach_follower`, `reach_non_follower`)
- `fact_media_performance_cohort` (`media_sk`, `snapshot_date_key`, `cohort_label`, `post_age_days`, `views`, `reach`, `likes`, `comments`, `shares`, `saved`, `reposts`, `follows`, `profile_visits`, `reels_avg_watch_time_ms`, `reels_total_view_time_ms`, `reels_skip_rate`, `total_views`)
- `fact_story_insights` (`story_media_id`, `published_at_brt`, `duration_sec`, `views`, `reach`, `likes`, `shares`, `replies`, `profile_visits`, `sticker_taps`, `navigation`, `link_clicks`, `follows`, `low_volume_flag`)
- `fact_audience_demographics` (`account_sk`, `week_key`, `dimension_type`, `dimension_value`, `count`)

## 4. Domínio & Benchmarks (@pesca.icrj)
- **5 Pilares Editoriais:** 1. Competições & Alto-Mar (30%), 2. Gente, Tradição & Gerações (25%), 3. Ciência, Conservação & Defesos (20%), 4. Técnica, Tralha & Bastidores (15%), 5. Comunidade, Serviço & Social (10%).
- **5 Modalidades ICRJ:** Oceânica, Costeira, Open 25, Pesca de Cais, Pesca Submarina.
- **Compliance & Limiares 2026:** Máx. 5 hashtags por post; alerta para `media_audio_type == 'MUSIC'`; `reels_skip_rate < 60%` (elite `< 50%`); `ig_reels_avg_watch_time > 8.5s`; ER por alcance `>= 5.5%` (`> 7%` em Carrosséis); ER por seguidor `>= 1.3%`.