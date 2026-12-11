from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


@dataclass(frozen=True)
class StrategyRankerModel:
    """Model Logistic Regression ringan untuk memprediksi peluang kecocokan strategi."""

    bias: float = -0.35
    w_modality_match: float = 1.15
    w_task_match: float = 0.85
    w_multi_modal_bonus: float = 0.25
    w_reflection_match: float = 0.90
    w_avg_satisfaction: float = 0.22

    def predict_proba(self, features: dict[str, float]) -> float:
        z = (
            self.bias
            + self.w_modality_match * features.get("modality_match", 0.0)
            + self.w_task_match * features.get("task_match", 0.0)
            + self.w_multi_modal_bonus * features.get("multi_modal", 0.0)
            + self.w_reflection_match * features.get("reflection_match", 0.0)
            + self.w_avg_satisfaction * features.get("avg_satisfaction_norm", 0.5)
        )
        z = max(min(z, 20.0), -20.0)
        return 1.0 / (1.0 + math.exp(-z))


DEFAULT_RANKER = StrategyRankerModel()


def _normalize_modality(modality: str) -> str:
    m = (modality or "").strip().lower()
    if "visual" in m:
        return "visual"
    if "aural" in m or "auditori" in m:
        return "aural"
    if "read" in m or "write" in m:
        return "read/write"
    if "kinest" in m:
        return "kinesthetic"
    return m


def _extract_active_modalities(dominant_preference: str, vark_scores: dict[str, Any] | None = None) -> list[str]:
    dom_str = str(dominant_preference or "").strip().lower()
    scores = vark_scores or {}
    numeric_scores = {
        _normalize_modality(k): float(v)
        for k, v in scores.items()
        if isinstance(v, (int, float))
    }
    if len(numeric_scores) == 4 and len(set(numeric_scores.values())) == 1 and max(numeric_scores.values()) > 0:
        return ["visual", "aural", "read/write", "kinesthetic"]

    parts = [p.strip() for p in dom_str.split("&") if p.strip()]
    if len(parts) >= 3 or "multi modal" in dom_str:
        return ["visual", "aural", "read/write", "kinesthetic"]

    norm_parts = [_normalize_modality(p) for p in parts if _normalize_modality(p)]
    return norm_parts or ["visual"]


def extract_strategy_features(
    card: dict[str, Any],
    dominant_preference: str,
    task_type: str = "",
    vark_scores: dict[str, Any] | None = None,
    reflections: list[dict[str, Any]] | None = None,
) -> dict[str, float]:
    active_mods = _extract_active_modalities(dominant_preference, vark_scores)
    card_mod = _normalize_modality(str(card.get("modality", "")))
    modality_match = 1.0 if card_mod in active_mods else 0.0
    multi_modal = 1.0 if len(active_mods) >= 3 else 0.0

    t_type = (task_type or "").strip().lower()
    card_tasks = [str(j).strip().lower() for j in (card.get("jenis_tugas") or [])]
    task_match = 1.0 if (t_type and any(t_type in jt or jt in t_type for jt in card_tasks)) else 0.0

    cid = str(card.get("id", "")).strip().lower()
    cname = str(card.get("strategy_name", "")).strip().lower()
    refl_list = reflections or []

    refl_hits = 0.0
    sat_scores: list[float] = []
    for item in refl_list:
        if not isinstance(item, dict):
            continue
        strat_text = str(item.get("strategi_terbantu", "")).lower()
        if (cid and cid in strat_text) or (cname and cname in strat_text):
            refl_hits += 1.0
        raw_score = item.get("skor_kepuasan")
        if isinstance(raw_score, (int, float)):
            sat_scores.append(float(raw_score))

    reflection_match = min(refl_hits, 3.0) / 3.0
    avg_sat = (sum(sat_scores) / len(sat_scores)) if sat_scores else 3.0
    avg_satisfaction_norm = max(0.0, min(1.0, (avg_sat - 1.0) / 4.0))

    return {
        "modality_match": modality_match,
        "task_match": task_match,
        "multi_modal": multi_modal,
        "reflection_match": reflection_match,
        "avg_satisfaction_norm": avg_satisfaction_norm,
    }


def rank_strategies_ml(
    cards: list[dict[str, Any]],
    dominant_preference: str,
    task_type: str = "",
    vark_scores: dict[str, Any] | None = None,
    reflections: list[dict[str, Any]] | None = None,
    model: StrategyRankerModel = DEFAULT_RANKER,
) -> list[dict[str, Any]]:
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for idx, card in enumerate(cards):
        feats = extract_strategy_features(
            card=card,
            dominant_preference=dominant_preference,
            task_type=task_type,
            vark_scores=vark_scores,
            reflections=reflections,
        )
        prob = model.predict_proba(feats)
        enriched = dict(card)
        enriched["ml_fit_score"] = round(prob, 4)
        scored.append((prob, -idx, enriched))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored]
