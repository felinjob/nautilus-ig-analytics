# Nautilus IG Analytics (`@pesca.icrj`)

Plataforma local de **telemetria editorial, estatística avançada e inteligência competitiva para Instagram**, construída sobre a **Meta Graph API v27.0**, **DuckDB** (Esquema Estrela), **FastAPI**, **Jupyter Notebook** e **Next.js 16**.

> **Nota de Escopo (Versão Atual):**
> Este repositório nasceu para o caso real do Departamento de Pesca do Iate Clube do Rio de Janeiro (`@pesca.icrj`). A arquitetura de ingestão, o warehouse DuckDB, a anonimização LGPD e o motor estatístico já são reutilizáveis, mas as **regras de classificação editorial, modalidades, calendário sazonal e watchlist de concorrentes** ainda estão acopladas ao domínio de pesca esportiva do ICRJ (veja a seção [Adaptando para outra conta](#adaptando-para-outra-conta)).

---

## Arquitetura do Monorepo

```text
├── packages/etl/                 # Python 3.12+ (uv)
│   ├── src/
│   │   ├── config.py             # Carregamento seguro de .env (SecretStr)
│   │   ├── db/schema.py          # Esquema Estrela DuckDB + dim_date
│   │   ├── ingest/
│   │   │   ├── client.py         # Cliente HTTP thread-safe (BUC, X-App-Usage, abort em Error 190)
│   │   │   ├── repository.py     # Persistência em lote transacional no DuckDB
│   │   │   ├── meta_api.py       # Extrator backfill / daily (rollback 3d) + Business Discovery
│   │   │   ├── smoke_test.py     # Diagnóstico rápido de token e permissões v27.0
│   │   │   └── stories_seed.py   # Seed opcional de Stories históricos via CSV do Meta Business Suite
│   │   ├── transform/
│   │   │   ├── classifier.py     # Pilares editoriais, modalidades e SEO Score (0–100)
│   │   │   ├── lgpd.py           # Hash SHA-256 de autores + scrubbing de PII e @menções
│   │   │   ├── nlp.py            # Tokenização PT-BR e classificação de intenção de comentários
│   │   │   └── strategy_playbook.py
│   │   ├── analytics/
│   │   │   ├── stats_engine.py   # STL + MAD, Empirical Bayes, Mann-Whitney + Bootstrap, OLS HC3 / QuantReg
│   │   │   └── build_notebook.py # Gerador do notebook notebooks/01_editorial_insights.ipynb
│   │   └── api/
│   │       ├── server.py         # FastAPI read-only sobre DuckDB + trigger de sync
│   │       ├── services.py       # Consultas e agregações analíticas
│   │       └── cache.py          # Cache em memória invalidado por mtime/size do warehouse
│   └── tests/
├── apps/dashboard/               # Next.js 16 (App Router), TypeScript strict, Tailwind v4, Recharts
├── notebooks/                    # Notebook executável para análise e geração de insights_semana.md
└── start_dashboard.ps1           # Sobe API (8000) + Dashboard (3000) juntos no Windows
```

---

## Como Rodar Localmente

### Pré-requisitos
- **Python 3.12+** com [`uv`](https://docs.astral.sh/uv/)
- **Node.js 20+** com [`pnpm`](https://pnpm.io/)
- Uma conta **Instagram Business ou Creator** vinculada a uma **Página do Facebook**

### 1. Como gerar sua chave da Meta Graph API (`IG_USER_ID` e `IG_ACCESS_TOKEN`)

1. Acesse o [Meta for Developers](https://developers.facebook.com/) e crie um App do tipo **Business** com o produto **Instagram Graph API** (ou **Facebook Login for Business**).
2. No **Business Manager** (ou via **Graph API Explorer**), gere um **System User Token** (recomendado para não expirar rapidamente) com as permissões:
   - `instagram_basic`
   - `instagram_manage_insights`
   - `instagram_manage_comments`
   - `pages_show_list`
   - `pages_read_engagement`
3. Descubra o seu `IG_USER_ID` consultando `/me/accounts?fields=id,name,instagram_business_account{id,username}` no Graph API Explorer.
4. Copie `.env.example` para `.env` na raiz do projeto e preencha:

```env
META_API_VERSION=v27.0
IG_USER_ID=17841400000000000
IG_ACCESS_TOKEN=seu_token_aqui
```

> Nunca versione o arquivo `.env` nem a pasta `data/` (ambos já estão no `.gitignore`).

### 2. Instalar dependências e testar a conexão

```powershell
# Backend ETL & API
cd packages\etl
uv sync
uv run python -m src.ingest.smoke_test
```

### 3. Popular o Warehouse DuckDB

```powershell
# Carga inicial (histórico + Business Discovery + comentários anonimizados)
cd packages\etl
uv run python -m src.ingest.meta_api --mode backfill

# Opcional: importar CSV histórico de Stories colocado em data/raw/
uv run python -m src.ingest.stories_seed
```

### 4. Subir o Dashboard e a API

Na raiz do repositório (Windows PowerShell):

```powershell
.\start_dashboard.ps1
```

Ou manualmente em dois terminais:
- API FastAPI: `cd packages\etl; uv run uvicorn src.api.server:app --host 127.0.0.1 --port 8000`
- Dashboard Next.js: `cd apps\dashboard; pnpm install; pnpm dev`

Acesse **http://localhost:3000**.

---

## Adaptando para outra conta

Para tornar o projeto neutro para qualquer perfil do Instagram, os pontos acoplados ao `@pesca.icrj` estão concentrados em:
1. `packages/etl/src/transform/classifier.py` (`OWN_USERNAME`, `PILLAR_RULES`, `MODALITY_RULES`, `audit_profile_seo`)
2. `packages/etl/src/transform/strategy_playbook.py` (`MONTHLY_CALENDAR_ICRJ`, `TOURNAMENT_10_DAY_PLAYBOOK`, `COMPETITOR_WATCHLIST`)
3. `packages/etl/src/api/services.py` (`PILLAR_TARGETS`, `decision_matrix`, `dm_attribution_templates`)
4. `apps/dashboard/src/features/modality-filter/ModalityFilter.tsx` e labels em `apps/dashboard/src/shared/lib/format.ts`

---

## Testes & Qualidade

```powershell
# Backend Python
cd packages\etl
uv run ruff check src tests
uv run python -m unittest discover -s tests -v

# Frontend Next.js
cd apps\dashboard
pnpm typecheck
pnpm build
```
