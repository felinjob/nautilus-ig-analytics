"""Mineração NLP determinística de comentários (@pesca.icrj) com conformidade LGPD."""

from __future__ import annotations

import re

from src.transform.classifier import normalize_text
from src.transform.lgpd import OFFICIAL_HANDLES

PT_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "o", "os", "as", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
        "em", "no", "na", "nos", "nas", "por", "para", "pra", "pro", "com", "sem", "sob",
        "e", "ou", "mas", "que", "se", "ao", "aos", "pelo", "pela", "pelos", "pelas",
        "como", "mais", "muito", "muita", "muitos", "ja", "foi", "ser", "esta", "esse",
        "essa", "isso", "isto", "este", "aqui", "la", "tem", "ter", "vai", "vou", "sao",
        "seu", "sua", "seus", "suas", "meu", "minha", "meus", "minhas", "nosso", "nossa",
        "nossos", "nossas", "todo", "toda", "todos", "todas", "bem", "ate", "so", "nao",
        "sim", "eu", "voce", "vcs", "ele", "ela", "eles", "elas", "me", "te",
        "lhe", "depois", "antes", "onde", "quando", "quem", "qual", "quais", "porque",
        "tudo", "nada", "cada", "dia", "muitas", "tambem", "ainda",
    }
)

RE_DUVIDA = re.compile(
    r"\?|\b(como|onde|quando|horario|horarios|inscricao|inscricoes|inscrever|valor|preco|"
    r"regulamento|edital|pode|posso|qual|quais|info|informacao|informacoes|socio|socios|"
    r"convidado|convidados|vaga|vagas|link|data|datas|taxa|categoria|categorias)\b"
)
RE_ESPECIE_TECNICA = re.compile(
    r"\b(marlin|marlim|robalo|dourado|atum|anchova|garoupa|badejo|cherne|sailfish|agulhao|"
    r"wahoo|xareu|olho\s+de\s+boi|peixe|peixes|peixao|pesca|pescaria|pescar|isca|iscas|vara|"
    r"carretilha|molinete|linha|anzol|tralha|barco|lancha|embarcacao|mar|alto\s+mar|"
    r"oceanica|costeira|submarina|apneia|mergulho|cais|soltura|defeso|jig|corrico|"
    r"milhas|bico|espada|cabo\s+frio|open\s*25)\b"
)
RE_ELOGIO = re.compile(
    r"\b(parabens|sensacional|show+|top+|excelente|lindo|linda|lindos|maravilhoso|"
    r"maravilhosa|incrivel|demais|boa+|brabo|braba|fera|feras|orgulho|sucesso|campeao|"
    r"campea|campeoes|melhores|maneiro|maneirissimo|bacana|legal|massa|fantastico|"
    r"espetacular|obrigado|obrigada|valeu|saudades|bora|vamos|aplausos|palmas|genial|"
    r"perfeito|perfeita|irado|animal|espetaculo|emocionante|admiracao|respeito)\b"
)
RE_LGPD_TOKEN = re.compile(r"\[[a-z_]+_lgpd\]")
RE_MENTION_RAW = re.compile(r"@[a-z0-9_.]+")
RE_WORD_TOKEN = re.compile(r"[a-z]{3,}")

PRAISE_EMOJIS: tuple[str, ...] = (
    "👏", "🔥", "😍", "❤", "💙", "🏆", "💪", "🚀", "🙌", "🤩", "👌", "👍", "🎉", "🥳"
)

INTENT_ORDER: tuple[str, ...] = (
    "Elogio_Torcida",
    "Especie_Tecnica",
    "Duvida_Regulamento_Inscricao",
    "Marcacao_Amigos",
    "Outros",
)


def tokenize_clean(text: str) -> list[str]:
    """Tokeniza texto em português removendo acentos, placeholders LGPD, @menções e stopwords."""
    norm = normalize_text(text)
    norm = RE_LGPD_TOKEN.sub(" ", norm)
    norm = RE_MENTION_RAW.sub(" ", norm)
    return [tok for tok in RE_WORD_TOKEN.findall(norm) if tok not in PT_STOPWORDS]


def classify_comment_intent(raw_text: str, *, has_friend_mention_flag: bool = False) -> str:
    """Classifica a intenção principal de um comentário sanitizado."""
    norm = normalize_text(raw_text)
    if RE_DUVIDA.search(norm):
        return "Duvida_Regulamento_Inscricao"

    mentions = [m.lstrip("@").lower() for m in RE_MENTION_RAW.findall(norm)]
    friend_mentions = [m for m in mentions if m not in OFFICIAL_HANDLES]
    has_friend = has_friend_mention_flag or bool(friend_mentions) or "[mention_lgpd]" in norm
    if has_friend and len(tokenize_clean(raw_text)) <= 6:
        return "Marcacao_Amigos"
    if RE_ESPECIE_TECNICA.search(norm):
        return "Especie_Tecnica"
    if RE_ELOGIO.search(norm) or any(emoji in raw_text for emoji in PRAISE_EMOJIS):
        return "Elogio_Torcida"
    if has_friend:
        return "Marcacao_Amigos"
    return "Outros"
