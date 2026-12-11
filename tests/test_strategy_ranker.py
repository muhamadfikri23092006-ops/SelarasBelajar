from services.agent.strategy_ranker import extract_strategy_features, rank_strategies_ml


SAMPLE_CARDS = [
    {"id": "V01", "strategy_name": "Mind Mapping", "modality": "Visual", "jenis_tugas": ["makalah", "kuis"]},
    {"id": "A01", "strategy_name": "Menjelaskan dengan Suara Sendiri", "modality": "Aural", "jenis_tugas": ["presentasi"]},
    {"id": "R01", "strategy_name": "Membuat Outline Tugas", "modality": "Read/Write", "jenis_tugas": ["makalah"]},
    {"id": "K01", "strategy_name": "Latihan Soal Bertahap", "modality": "Kinesthetic", "jenis_tugas": ["kuis"]},
]


def test_rank_strategies_prefers_matching_modality_and_task():
    ranked = rank_strategies_ml(
        cards=SAMPLE_CARDS,
        dominant_preference="Read/Write",
        task_type="Makalah",
        vark_scores={"Visual": 2, "Aural": 2, "Read/Write": 12, "Kinesthetic": 2},
        reflections=[],
    )
    assert ranked[0]["id"] == "R01"
    assert 0.0 <= ranked[0]["ml_fit_score"] <= 1.0


def test_reflection_feedback_boosts_matching_strategy():
    feats_without_ref = extract_strategy_features(
        card=SAMPLE_CARDS[3],
        dominant_preference="Visual",
        task_type="Kuis",
        reflections=[],
    )
    feats_with_ref = extract_strategy_features(
        card=SAMPLE_CARDS[3],
        dominant_preference="Visual",
        task_type="Kuis",
        reflections=[
            {"strategi_terbantu": "K01 - Latihan Soal Bertahap", "skor_kepuasan": 5},
            {"strategi_terbantu": "K01 - Latihan Soal Bertahap", "skor_kepuasan": 5},
        ],
    )
    assert feats_with_ref["reflection_match"] > feats_without_ref["reflection_match"]
    assert feats_with_ref["avg_satisfaction_norm"] > feats_without_ref["avg_satisfaction_norm"]
