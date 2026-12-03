"""Classificador determinístico, Score de SEO Instagram 2026 e Auditoria de Perfil ICRJ."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any

OWN_USERNAME = "pesca.icrj"

PILLAR_COMPETICOES = "1_competicoes_alto_mar"
PILLAR_GENTE_TRADICAO = "2_gente_tradicao_geracoes"
PILLAR_CIENCIA_CONSERVACAO = "3_ciencia_conservacao_legislacao"
PILLAR_TECNICA_TRALHA = "4_tecnica_tralha_bastidores"
PILLAR_COMUNIDADE_SERVICO = "5_comunidade_servico_social"

MODALITY_OCEANICA = "Oceanica"
MODALITY_COSTEIRA = "Costeira"
MODALITY_OPEN_25 = "Open 25"
MODALITY_PESCA_DE_CAIS = "Pesca de Cais"
MODALITY_PESCA_SUBMARINA = "Pesca Submarina"
MODALITY_INSTITUCIONAL = "Institucional"


def normalize_text(text: str | None) -> str:
    """Normaliza texto para minúsculas sem acentos para matching determinístico."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return ascii_text.lower()


_normalize_text = normalize_text


def _compile_weighted(patterns: list[tuple[str, int]]) -> tuple[tuple[re.Pattern[str], int], ...]:
    return tuple((re.compile(pattern, re.IGNORECASE), weight) for pattern, weight in patterns)


PILLAR_RULES: dict[str, tuple[tuple[re.Pattern[str], int], ...]] = {
    PILLAR_COMPETICOES: _compile_weighted(
        [
            (r"\btorneios?\b|\bcampeonatos?\b|\bcompeticoes?\b|\bcompeticao\b", 3),
            (r"\bmarlin\s+rio\b|\bcabo\s+frio\s+marlin\b|\binvitational\b", 4),
            (r"\bowc\b|offshore\s+world\s+championship|\bfesta\s+oceanica\b", 3),
            (r"\bpeixes?\s+de\s+bico\b|\boutboard\s+division\b|\boffshore\s*27\b", 3),
            (r"\bopen\s*25\b|\boutboard\b", 3),
            (r"\b(?:1a|2a|3a|4a|5a|\d+a|\d+o|\d+°)?\s*etapa\b", 2),
            (r"\bcampe[ao]s?\b|\bpodio\b|\btrofeus?\b|\bpremiac[ao]o\b|\bheptacampe\w*\b", 2),
            (r"\bclassificac[ao]o\b|\branking\b|\bplacar\b|\bvencedor(?:es|a|as)?\b", 2),
            (r"\bpesagem\b|\blargada\b|\bequipe\b|\bembarcac[ao]o\b|\bembarcacoes\b", 2),
            (r"\balto[\s-]?mar\b|\boceanica\b|\boffshore\b", 2),
            (r"\bsailfish\b|\bagulhao\b|\bwahoo\b|\bdourado\b|\batum\b|\bmarli[mn]\b", 2),
            (r"\bprova\b|\bprovas\b|\bdisputa\b|\bpesca\s+esportiva\b|\bgrand\s+slam\b", 1),
        ]
    ),
    PILLAR_GENTE_TRADICAO: _compile_weighted(
        [
            (r"\bmemoria\s*1934\b|\bdesde\s*1934\b|\b1934\b|\bcentenario\b", 4),
            (r"\bold\s+salts?\b|\byoung\s+guns?\b|\bponta\s+negra\b", 3),
            (r"\btradicao\b|\bhistoric[oa]\b|\bhistoria\b|\blegado\b|\bpioneir[oa]s?\b", 3),
            (r"\bgerac(?:ao|oes)\b|\bfamilia\b|\bpai\s+e\s+filh[oa]\b|\bfilhos?\b", 3),
            (r"\bmarinheir[oa]s?\b|\bmates?\b|\bmulheres\s+pescadoras\b|\bcapitas?\b", 3),
            (r"\bhomenagem\b|\bmemoria\b|\baniversario\b|\bcomemorac[ao]o\b", 3),
            (r"\binfantil\b|\bcriancas?\b|\bjovens?\b|\bveteranos?\b|\bgincana\b|\bjulina\b", 2),
            (r"\bdiretoria\b|\bdiretor\b|\bcomodoro\b|\bsoci[oa]s?\b|\bfundador\b", 2),
            (r"\bconfraternizac[ao]o\b|\bamigos?\b|\bturma\b|\borgulho\b", 2),
            (r"\bpescador(?:es|a|as)?\b|\bparabens\b|\bobrigad[oa]\b|\biate\s+clube\b|\bicrj\b", 1),
        ]
    ),
    PILLAR_CIENCIA_CONSERVACAO: _compile_weighted(
        [
            (r"\bdefesos?\b|\bfiperj\b|\bibama\b|\bicmbio\b", 4),
            (r"\bprojeto\s+marli[mn]\b|\bargos\b|\biccat\b|\bciencia\s+cidada\b", 4),
            (r"\bressurgencia\b|\bkeep\s+fish\s+wet\b|\bcircle\s+hooks?\b|\banzol\s+circular\b", 4),
            (r"\bmeros?\s+do\s+brasil\b|\bprojeto\s+albatroz\b|\bbillfish\s+foundation\b", 4),
            (
                r"\bbandeiras?\s+de\s+soltura\b|\bponta[\s-]?cabeca\b|"
                r"\btag\s*(?:&|and)\s*release\b",
                3,
            ),
            (r"\bconservac[ao]o\b|\bpreservac[ao]o\b|\bsustentab\w*\b|\bsustentavel\b", 3),
            (r"\bpesque\s+e\s+solte\b|\bcatch\s+and\s+release\b|\bsoltura\b|\btagging\b", 3),
            (r"\bmarcacao\b|\bpesquisa\b|\bciencia\b|\bcientific[oa]\b|\bbiolog\w*\b", 3),
            (r"\blegislac[ao]o\b|\bportaria\b|\btamanho\s+minimo\b|\bproibic[ao]o\b", 3),
            (
                r"\brecifal\b|\brecifais\b|\bcherne\b|"
                r"\bpeixe[\s-]?batata\b|\bcaranguejo[\s-]?uca\b",
                3,
            ),
            (r"\bmero\b|\blagosta\b|\beducacao\s+ambiental\b|\boceano\s+limpo\b", 2),
        ]
    ),
    PILLAR_TECNICA_TRALHA: _compile_weighted(
        [
            (r"\bslow\s+jig(?:ging)?\b|\bspeed\s+jig(?:ging)?\b|\bassist\s+hooks?\b", 4),
            (r"\biscas?\s+artificiais\b|\biscas?\s+naturais\b|\bchecklist\s+tecnico\b", 4),
            (
                r"\btralha\b|\bequipamentos?\b|\bcarretilha\b|"
                r"\bmolinete\b|\brevisao\s+de\s+tralha\b",
                3,
            ),
            (r"\biscas?\b|\banzol\b|\banzois\b|\bchumbada\b|\bjig(?:ging)?\b|\btrolling\b", 3),
            (
                r"\bcorrico\b|\barremesso\b|\bvara\s+de\s+pesca\b|"
                r"\bvaras?\b|\blider\b|\bouttrigger\b",
                2,
            ),
            (r"\btutorial\b|\bcomo\s+fazer\b|\bmontagem\b|\bregulagem\b|\bsetup\b", 3),
            (r"\bno\s+de\s+pesca\b|\bnos\s+de\s+pesca\b|\bdicas?\b|\btecnicas?\b", 2),
            (r"\bbastidores\b|\bpreparac[ao]o\b|\bmanutenc[ao]o\b|\bseguranca\s+em\s+apneia\b", 2),
            (r"\bsonar\b|\bradar\b|\bgps\b|\btabela\s+de\s+mare\b|\bstarlink\b|\bdeadcat\b", 2),
        ]
    ),
    PILLAR_COMUNIDADE_SERVICO: _compile_weighted(
        [
            (
                r"\bencontro\s+de\s+comandantes\b|"
                r"\bcanal\s+de\s+transmissao\b|\bboletim\s+pesca\b",
                4,
            ),
            (r"\binscric(?:ao|oes)\b|\bregulamento\b|\bedital\b|\bpescaicrj\.com\b", 3),
            (r"\bcalendario\b|\bprogramac[ao]o\b|\bagenda\b|\bhorarios?\b|\bjanela\s+extra\b", 3),
            (r"\baviso\b|\bcomunicado\b|\bsecretaria\b|\bservico\b|\bfuncionamento\b", 3),
            (r"\bgalleryqr\b|\bflickr\b|\bpergula\b|\bfesta\s+tematica\b", 3),
            (r"\bconvite\b|\bparticipe\b|\bvenha\b|\blink\s+na\s+bio\b", 2),
            (r"\bjantar\b|\balmoco\b|\bchurrasco\b|\bfesta\b|\bevento\b", 2),
            (r"\bsolidari[oa]\b|\bacao\s+social\b|\bdoac(?:ao|oes)\b", 3),
            (r"\bpatrocin\w*\b|\bparceir[oa]s?\b|\bapoio\b|\bwhatsapp\b|\btelefone\b", 2),
        ]
    ),
}

MODALITY_RULES: dict[str, tuple[tuple[re.Pattern[str], int], ...]] = {
    MODALITY_OPEN_25: _compile_weighted(
        [
            (r"\bopen\s*25\b", 5),
            (r"\b25\s*pes\b|\biscas\s+artificiais\b", 3),
        ]
    ),
    MODALITY_PESCA_SUBMARINA: _compile_weighted(
        [
            (r"\bpesca\s*submarina\b|\bpesca\s*sub\b|\bpescasub\b|\bsubmarina\b", 5),
            (r"\bapneia\b|\bmergulho\b|\barbalete\b|\barpao\b|\bdivecom\b|\bcbpds\b", 3),
            (r"\bcaca\s+submarina\b|\bsubaquatic[oa]\b", 3),
        ]
    ),
    MODALITY_PESCA_DE_CAIS: _compile_weighted(
        [
            (r"\bpesca\s+de\s+cais\b|\bno\s+cais\b|\bdo\s+cais\b|\bcais\b|\bgincana\b", 4),
            (r"\bpier\b|\bmolhe\b|\btrapiche\b|\bvarinha\b|\betapa\s+julina\b", 3),
        ]
    ),
    MODALITY_COSTEIRA: _compile_weighted(
        [
            (r"\bpesca\s+costeira\b|\bcosteiras?\b", 4),
            (r"\bcagarras\b|\btijucas\b|\bcosteao\b|\bilhas?\b|\bilha\s+das\s+palmas\b", 2),
            (r"\brobalo\b|\banchova\b|\bolho\s+de\s+boi\b|\bbadejo\b|\bgaroupa\b", 2),
            (r"\bsororoca\b|\bxareu\b|\bcorvina\b|\bpescada\b|\bpampo\b", 2),
        ]
    ),
    MODALITY_OCEANICA: _compile_weighted(
        [
            (r"\bpesca\s+oceanica\b|\bfesta\s+oceanica\b|\boceanica\b|\boceano\b", 4),
            (r"\bmarli[mn]\b|\bpeixes?\s+de\s+bico\b|\bowc\b|\boutboard\b|\boffshore\b", 4),
            (r"\balto[\s-]?mar\b|\binvitational\b|\bgrand\s+slam\b", 3),
            (r"\bsailfish\b|\bagulhao\b|\bdourado\b|\batum\b|\bwahoo\b", 2),
        ]
    ),
}

PILLAR_PRIORITY: tuple[str, ...] = (
    PILLAR_COMPETICOES,
    PILLAR_GENTE_TRADICAO,
    PILLAR_CIENCIA_CONSERVACAO,
    PILLAR_TECNICA_TRALHA,
    PILLAR_COMUNIDADE_SERVICO,
)

MODALITY_PRIORITY: tuple[str, ...] = (
    MODALITY_OPEN_25,
    MODALITY_PESCA_SUBMARINA,
    MODALITY_PESCA_DE_CAIS,
    MODALITY_COSTEIRA,
    MODALITY_OCEANICA,
)

RE_SEO_GEO_ENTITY = re.compile(
    r"\b(icrj|iate\s+clube|rio\s+de\s+janeiro|cabo\s+frio|urca|angra|ilha\s+das\s+palmas|"
    r"baia\s+de\s+guanabara|costa\s+rica)\b"
)
RE_SEO_TOPIC_ENTITY = re.compile(
    r"\b(pesca|torneio|campeonato|etapa|marli[mn]|oceanica|costeira|open\s*25|cais|"
    r"submarina|defeso|soltura|barco|lancha|equipe)\b"
)


@dataclass(frozen=True)
class MediaClassification:
    """Resultado completo do enriquecimento determinístico + SEO Score de uma mídia."""

    editorial_pillar: str
    fishing_modality: str
    hashtag_count: int
    is_external_collab: bool
    seo_score: int


RE_HASHTAG = re.compile(r"(?<!\w)#[A-Za-z0-9_À-ÿ]+")
GENERIC_HASHTAGS: frozenset[str] = frozenset(
    {
        "reels", "reelsinstagram", "reel", "explore", "explorepage", "viral",
        "fyp", "foryou", "foryoupage", "instagram", "instagood", "photooftheday",
        "trending", "feed", "post", "video", "follow", "like", "likes",
    }
)
RE_CONVERSATION_CTA = re.compile(
    r"\?|\b(comente|comenta|conta\s+aqui|diz\s+ai|me\s+conta|qual\s+voce|"
    r"o\s+que\s+voce\s+acha|voce\s+ja|ja\s+pescou|marca\s+aqui|envie|manda\s+no)\b"
)


def count_hashtags(caption: str | None) -> int:
    """Conta hashtags válidas (`#termo`) na legenda, ignorando `#` soltos."""
    if not caption:
        return 0
    return len(RE_HASHTAG.findall(caption))


def find_generic_hashtags(caption: str | None) -> list[str]:
    """Identifica hashtags genéricas de baixo poder de distribuição (ex.: #reels, #explore)."""
    if not caption:
        return []
    found: list[str] = []
    for raw in RE_HASHTAG.findall(caption):
        slug = normalize_text(raw.lstrip("#"))
        if slug in GENERIC_HASHTAGS:
            found.append(raw)
    return found


def has_conversation_prompt(caption: str | None) -> bool:
    """Detecta perguntas ou convites explícitos à conversa na legenda (Metricool 2026)."""
    if not caption:
        return False
    norm = normalize_text(caption)
    return bool(RE_CONVERSATION_CTA.search(norm))


def detect_external_collab(owner_username: str | None) -> bool:
    """Retorna True quando o dono da mídia não é o perfil oficial @pesca.icrj."""
    normalized = (owner_username or "").strip().lstrip("@").lower()
    if not normalized:
        return False
    return normalized != OWN_USERNAME


def compute_instagram_seo_score(caption: str | None, hashtag_count: int) -> int:
    """Calcula score de SEO (0-100) segundo regras de indexação Google/IG 2026 (Seção 3.2)."""
    if not caption or not caption.strip():
        return 0

    lines = [ln.strip() for ln in caption.strip().splitlines() if ln.strip()]
    first_line = lines[0] if lines else ""
    first_line_clean = RE_HASHTAG.sub("", first_line).strip()
    alpha_chars_first = len(re.findall(r"[A-Za-zÀ-ÿ0-9]", first_line_clean))

    body_no_tags = RE_HASHTAG.sub("", caption).strip()
    body_alpha_len = len(re.findall(r"[A-Za-zÀ-ÿ0-9]", body_no_tags))
    norm = normalize_text(body_no_tags)

    score = 0
    # 1. Title Tag (1ª linha informativa p/ Google Search): até 35 pts
    if alpha_chars_first >= 40:
        score += 35
    elif alpha_chars_first >= 20:
        score += 20
    elif alpha_chars_first >= 8:
        score += 10

    # 2. Entidades Geográficas + Domínio de Pesca: até 30 pts
    if RE_SEO_GEO_ENTITY.search(norm):
        score += 15
    if RE_SEO_TOPIC_ENTITY.search(norm):
        score += 15

    # 3. Microartigo pesquisável (Meta Description): até 20 pts
    if body_alpha_len >= 140:
        score += 20
    elif body_alpha_len >= 70:
        score += 12
    elif body_alpha_len >= 30:
        score += 5

    # 4. Conformidade c/ limite oficial de 5 hashtags (@creators dez/2025): até 15 pts
    if 1 <= hashtag_count <= 5:
        score += 15
    elif hashtag_count == 0:
        score += 6
    # > 5 hashtags = 0 pts (penalidade de excesso)

    return min(100, score)


def audit_profile_seo(
    name: str | None,
    biography: str | None,
    website: str | None,
) -> dict[str, Any]:
    """Audita Nome, Bio e Link do perfil frente às diretrizes de SEO 2026 do Dossiê (pág. 24)."""
    norm_name = _normalize_text(name)
    norm_bio = _normalize_text(biography)

    has_keyword_in_name = "pesca" in norm_name and (
        "icrj" in norm_name or "iate" in norm_name or "rio" in norm_name
    )
    has_1934_authority = "1934" in norm_bio
    modalities_mentioned = sum(
        1
        for kw in ("oceanica", "costeira", "open 25", "cais", "submarina")
        if kw in norm_bio
    )
    has_locations = any(loc in norm_bio for loc in ("urca", "cabo frio", "angra"))
    has_cta = any(
        cta in norm_bio
        for cta in ("inscric", "calendario", "acesse", "confira", "link", "pescaicrj")
    )
    has_https_website = bool(website and website.strip().startswith("https://"))
    bio_hashtags = count_hashtags(biography)
    has_no_bio_hashtags = bio_hashtags == 0

    checks = [
        {
            "id": "name_seo",
            "label": "Campo Nome pesquisável (ex.: 'Pesca Esportiva | ICRJ — Rio de Janeiro')",
            "passed": has_keyword_in_name,
            "current": name or "—",
        },
        {
            "id": "bio_heritage",
            "label": (
                "Autoridade histórica & status operacional na 1ª linha "
                "('desde 1934' — GEO/ChatGPT)"
            ),
            "passed": has_1934_authority,
            "current": "Presente" if has_1934_authority else "Ausente na bio",
        },
        {
            "id": "bio_modalities",
            "label": "5 modalidades listadas na Bio (Oceânica, Costeira, Open 25, Cais, Submarina)",
            "passed": modalities_mentioned >= 4,
            "current": f"{modalities_mentioned}/5 modalidades citadas",
        },
        {
            "id": "bio_locations",
            "label": "Sedes e subsedes explícitas (Urca, Cabo Frio, Angra)",
            "passed": has_locations,
            "current": "Presente" if has_locations else "Ausente na bio",
        },
        {
            "id": "bio_no_hashtags",
            "label": "Bio limpa sem #hashtags clicáveis (evita fuga do visitante do perfil)",
            "passed": has_no_bio_hashtags,
            "current": (
                "Limpa (0 hashtags)"
                if has_no_bio_hashtags
                else f"{bio_hashtags} hashtag(s) na bio"
            ),
        },
        {
            "id": "bio_cta",
            "label": "Chamada para ação (CTA) apontando para inscrições/calendário ou DM",
            "passed": has_cta,
            "current": "Presente" if has_cta else "Ausente (explica 0 cliques na bio)",
        },
        {
            "id": "website_https",
            "label": "Link principal com HTTPS ativo (pescaicrj.com)",
            "passed": has_https_website,
            "current": website or "—",
        },
    ]
    passed_count = sum(1 for c in checks if c["passed"])
    return {
        "score_pct": round(passed_count / len(checks) * 100.0, 1),
        "passed_count": passed_count,
        "total_checks": len(checks),
        "recommended_name": "Pesca Esportiva | ICRJ — Rio de Janeiro",
        "recommended_bio": (
            "Departamento de Pesca Esportiva do Iate Clube do Rio de Janeiro desde 1934\n"
            "Oceânica • Costeira • Open 25 • Cais • Submarina | Urca e Cabo Frio\n"
            "Calendário, regulamentos, inscrições e acervo oficial 👇"
        ),
        "checks": checks,
    }


def classify_editorial_pillar(
    caption: str | None,
    media_product_type: str | None = None,
    owner_username: str | None = None,
    timestamp: datetime | str | None = None,
) -> str:
    """Classifica a mídia em um dos 5 pilares editoriais do @pesca.icrj."""
    text = _normalize_text(caption)
    scores: dict[str, int] = {}
    for pillar, rules in PILLAR_RULES.items():
        scores[pillar] = sum(weight for pattern, weight in rules if pattern.search(text))

    best_score = max(scores.values(), default=0)
    if best_score > 0:
        for pillar in PILLAR_PRIORITY:
            if scores[pillar] == best_score:
                return pillar

    if detect_external_collab(owner_username):
        return PILLAR_COMUNIDADE_SERVICO

    product = (media_product_type or "").strip().upper()
    if product == "REELS":
        return PILLAR_GENTE_TRADICAO

    _ = timestamp
    return PILLAR_COMUNIDADE_SERVICO


def classify_fishing_modality(
    caption: str | None,
    media_product_type: str | None = None,
    owner_username: str | None = None,
    timestamp: datetime | str | None = None,
) -> str:
    """Classifica a mídia entre as 5 modalidades ICRJ ou Institucional."""
    _ = (media_product_type, owner_username, timestamp)
    text = _normalize_text(caption)
    scores: dict[str, int] = {}
    for modality, rules in MODALITY_RULES.items():
        scores[modality] = sum(weight for pattern, weight in rules if pattern.search(text))

    best_score = max(scores.values(), default=0)
    if best_score > 0:
        for modality in MODALITY_PRIORITY:
            if scores[modality] == best_score:
                return modality

    return MODALITY_INSTITUCIONAL


def classify_media(
    caption: str | None,
    media_product_type: str | None = None,
    owner_username: str | None = None,
    timestamp: datetime | str | None = None,
) -> MediaClassification:
    """Executa o enriquecimento completo + SEO score para gravação em dim_media."""
    h_count = count_hashtags(caption)
    return MediaClassification(
        editorial_pillar=classify_editorial_pillar(
            caption=caption,
            media_product_type=media_product_type,
            owner_username=owner_username,
            timestamp=timestamp,
        ),
        fishing_modality=classify_fishing_modality(
            caption=caption,
            media_product_type=media_product_type,
            owner_username=owner_username,
            timestamp=timestamp,
        ),
        hashtag_count=h_count,
        is_external_collab=detect_external_collab(owner_username),
        seo_score=compute_instagram_seo_score(caption, h_count),
    )
