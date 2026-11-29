"""Redaction par Claude : titres, stat du jour, legende. Claude ne recoit que des faits
calcules et doit les reutiliser tels quels. Sans cle API, un texte de secours est produit."""
from __future__ import annotations

import json
import re

from . import config

SYSTEM = """Tu écris pour @tourdepenalite, un compte Instagram français de statistiques de biathlon.
Ton : simple, punchy, chaleureux, pour des fans. Phrases courtes. Tutoiement collectif interdit.
Règles strictes :
- Utilise UNIQUEMENT les faits et chiffres fournis. N'invente aucun chiffre, aucun record, aucune citation, aucune info sur la vie des athlètes.
- Ne modifie aucun nombre. N'ajoute pas de superlatif historique ("historique", "record") sauf s'il est dans les faits.
- Pas de tiret cadratin. Pas d'année ni de date (elles sont dans le visuel).
- Un fait marqué « saison passée » ou « saison 25-26 » concerne la saison précédente : ne le présente JAMAIS comme la saison en cours (pas de « mène le général », « en tête du général », « leader »). Écris par exemple « vainqueur du général la saison dernière ».
- Avant la première course de la saison, il n'existe pas de classement général : n'en parle pas au présent.
- Réponds uniquement avec un objet JSON valide, sans texte autour.

Légende Instagram (champ "caption"), optimisée pour la découverte :
- Ligne 1 = accroche de 90 caractères maximum, visible avant « plus » : le nom de l'athlète et le fait le plus fort. Un emoji au plus.
- Puis 2 à 4 lignes courtes, avec en clair les mots que les fans recherchent : biathlon, Coupe du monde, le lieu, la discipline, les noms des Français.
- Dernière ligne : une question simple qui appelle un commentaire. Pour un carrousel, invite aussi à faire défiler.
- Pas d'appel à s'abonner, partager ou enregistrer, ni de hashtag : ils sont ajoutés automatiquement."""

HASHTAGS = "#biathlon #biathlonfrance #coupedumondebiathlon #equipedefrance"  # secours


# Appel a l'action en fin de legende (abonnement, partage, enregistrement), varie d'un post a l'autre.
CTA_FEED = [
    "💾 Enregistrez ce post · 🔁 Partagez-le à un fan de biathlon · ➕ Abonnez-vous à @tourdepenalite pour toutes les stats",
    "➕ Suivez @tourdepenalite pour les stats de chaque course · 🔁 Partagez à vos amis fans de biathlon · 💾 Enregistrez pour plus tard",
    "🔁 Un ami fan de biathlon doit voir ça ? Partagez-lui · 💾 Enregistrez · ➕ Abonnez-vous à @tourdepenalite",
]
CTA_REEL = [
    "🔁 Partagez ce Reel à un fan de biathlon · 💾 Enregistrez-le · ➕ Abonnez-vous à @tourdepenalite pour revivre chaque course",
    "➕ Suivez @tourdepenalite pour revivre chaque course tir par tir · 🔁 Partagez · 💾 Enregistrez",
]


def cta(text: str, reel: bool = False) -> str:
    import hashlib
    pool = CTA_REEL if reel else CTA_FEED
    return pool[int(hashlib.md5(text.encode()).hexdigest(), 16) % len(pool)]


def _finish(cap: str, tags: list[str] | None, reel: bool = False) -> str:
    cap = (cap or "").strip()
    return cap + "\n\n" + cta(cap, reel) + "\n\n" + hashtags(tags)


def _tag(text: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "#" + re.sub(r"[^A-Za-z0-9]", "", t).lower()


def hashtags(extra: list[str] | None = None) -> str:
    """5 hashtags maximum (limite Instagram depuis decembre 2025) : #biathlon + les plus precis."""
    tags = ["#biathlon"]
    for x in (extra or []) + ["biathlonfrance", "coupedumondebiathlon"]:
        t = _tag(x)
        if len(t) > 3 and t not in tags:
            tags.append(t)
    return " ".join(tags[:5])


def _ask(prompt: str) -> dict | None:
    if not config.ANTHROPIC_API_KEY:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        msg = client.messages.create(model=config.CLAUDE_MODEL, max_tokens=900, system=SYSTEM,
                                     messages=[{"role": "user", "content": prompt}])
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        m = re.search(r"\{.*\}", text, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception as exc:  # le texte de secours prend le relais
        print("captions: echec Claude", exc)
        return None


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", s or ""))


def _safe(text: str, facts: str, limit: int) -> bool:
    """Garde-fou : tout nombre ecrit par Claude doit exister dans les faits fournis."""
    return bool(text) and len(text) <= limit and _numbers(text) <= _numbers(facts)


def post_race(meta: dict, facts: str, candidates: list[dict], fallback_headline: str,
              fallback_caption: str | None = None, tags: list[str] | None = None) -> dict:
    cand_txt = "\n".join(f"{i}. {c['fact']}" for i, c in enumerate(candidates[:6]))
    prompt = f"""Course : {meta['label']} à {meta['site']}.
Faits calculés :
{facts}
Stats candidates pour la slide "La stat du jour" :
{cand_txt or '(aucune)'}

Rends ce JSON :
{{"headline": "titre du podium, 45 caractères max, sur le vainqueur ou le meilleur Français",
"stat_index": numéro de la stat candidate la plus partageable (priorité aux Français si elle est forte),
"stat_headline": "phrase choc de 60 caractères max reprenant cette stat",
"stat_detail": "phrase d'explication de 140 caractères max",
"caption": "légende Instagram selon les consignes : accroche, 2 à 4 lignes avec les mots-clés, question finale"}}"""
    out = _ask(prompt) or {}
    all_facts = facts + "\n" + cand_txt
    res = {
        "headline": out.get("headline") if _safe(out.get("headline"), all_facts, 60) else fallback_headline,
        "caption": out.get("caption") if _safe(out.get("caption"), all_facts, 1500) else (fallback_caption or facts),
    }
    idx = out.get("stat_index", 0) if isinstance(out.get("stat_index"), int) else 0
    if candidates:
        c = candidates[min(max(idx, 0), len(candidates) - 1)]
        res["stat"] = {
            "big": c["big"],
            "headline": out.get("stat_headline") if _safe(out.get("stat_headline"), c["fact"], 80) else c.get("short", c["fact"]),
            "detail": out.get("stat_detail") if _safe(out.get("stat_detail"), c["fact"], 170) else c["fact"],
        }
    res["caption"] = _finish(res["caption"], tags)
    return res


def generic(kind: str, facts: str, fallback_headline: str, fallback_caption: str, tags: list[str] | None = None) -> dict:
    prompt = f"""Type de post : {kind}.
Faits calculés :
{facts}

Rends ce JSON :
{{"headline": "titre de 45 caractères max", "caption": "légende Instagram selon les consignes : accroche, 2 à 4 lignes avec les mots-clés, question finale"}}"""
    out = _ask(prompt) or {}
    head = out.get("headline") if _safe(out.get("headline"), facts, 60) else fallback_headline
    cap = out.get("caption") if _safe(out.get("caption"), facts, 1500) else fallback_caption
    return {"headline": head, "caption": _finish(cap, tags, reel="reel" in kind.lower())}
