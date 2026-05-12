from typing import Dict, Any, Tuple


def infer_personality(signals: Dict[str, Any]) -> Tuple[Dict[str, float], float]:
    traits = {
        "visual_vs_textual": 0.5,
        "calm_vs_restless": 0.5,
        "depth_vs_breadth": 0.5,
        "methodical_vs_exploratory": 0.5,
        "abstract_vs_concrete": 0.5,
        "solitary_vs_collaborative": 0.5,
    }
    confidences = {}

    # visual_vs_textual
    browser = signals.get("browser", {})
    obsidian = signals.get("obsidian", {})
    visual_ratio = browser.get("visual_ratio", 0)
    video_ratio = browser.get("video_ratio", 0)
    note_count = obsidian.get("note_count", 0)
    total_words = obsidian.get("total_words", 0)

    if note_count > 0 or visual_ratio > 0:
        score = (visual_ratio * 0.6 + video_ratio * 0.4)
        if total_words > 50000:
            score = score * 0.7 + 0.15
        traits["visual_vs_textual"] = min(max(score, 0.0), 1.0)
        confidences["visual_vs_textual"] = min(1.0, (note_count / 100) + visual_ratio * 2)
    else:
        confidences["visual_vs_textual"] = 0.1

    # calm_vs_restless
    avg_session = browser.get("avg_session_seconds", 0)
    session_lengths = browser.get("session_lengths", [])
    git = signals.get("git", {})
    commit_freq = git.get("commit_frequency_per_day", 0)
    completion_ratio = obsidian.get("completion_ratio", 0.5)

    if avg_session > 0 or commit_freq > 0:
        session_score = min(avg_session / 1800, 1.0)
        freq_score = min(commit_freq / 10, 1.0)
        completion_score = completion_ratio
        score = session_score * 0.4 + (1 - freq_score) * 0.3 + completion_score * 0.3
        traits["calm_vs_restless"] = min(max(score, 0.0), 1.0)
        confidences["calm_vs_restless"] = min(1.0, (len(session_lengths) / 50) + commit_freq)
    else:
        confidences["calm_vs_restless"] = 0.1

    # depth_vs_breadth
    avg_note_length = obsidian.get("avg_note_length", 0)
    link_density = obsidian.get("link_density", 0)
    domain_count = browser.get("domain_count", 0)
    vocab_richness = obsidian.get("vocab_richness", 0)

    if avg_note_length > 0 or domain_count > 0:
        depth_score = min(avg_note_length / 1000, 1.0)
        link_score = min(link_density / 10, 1.0)
        breadth_penalty = min(domain_count / 200, 1.0)
        vocab_score = min(vocab_richness * 3, 1.0)
        score = depth_score * 0.35 + link_score * 0.25 + (1 - breadth_penalty) * 0.2 + vocab_score * 0.2
        traits["depth_vs_breadth"] = min(max(score, 0.0), 1.0)
        confidences["depth_vs_breadth"] = min(1.0, (note_count / 50) + (domain_count / 50))
    else:
        confidences["depth_vs_breadth"] = 0.1

    # methodical_vs_exploratory
    folder_depth = obsidian.get("avg_folder_depth", 0)
    git_commit_msg_len = git.get("avg_commit_message_length", 0)
    memories = signals.get("memories", {})
    question_count = memories.get("question_count", 0)

    if folder_depth > 0 or git_commit_msg_len > 0:
        folder_score = min(folder_depth / 3, 1.0)
        msg_score = min(git_commit_msg_len / 80, 1.0)
        question_score = min(question_count / 100, 1.0)
        score = folder_score * 0.3 + msg_score * 0.3 + (1 - question_score) * 0.4
        traits["methodical_vs_exploratory"] = min(max(score, 0.0), 1.0)
        confidences["methodical_vs_exploratory"] = min(1.0, folder_depth + (git.get("total_commits", 0) / 100))
    else:
        confidences["methodical_vs_exploratory"] = 0.1

    # abstract_vs_concrete
    avg_sentence_length = obsidian.get("avg_sentence_length", 0)
    topics = memories.get("topics", {})
    abstract_topics = {"philosophy", "mathematics", "logic", "theory", "concept", "abstraction",
                       "metaphysics", "epistemology", "ontology", "semantics", "category"}
    abstract_mentions = sum(1 for t in topics if any(a in t for a in abstract_topics))
    abstract_ratio = abstract_mentions / len(topics) if topics else 0

    if avg_sentence_length > 0 or topics:
        sentence_score = min(avg_sentence_length / 25, 1.0)
        score = sentence_score * 0.5 + abstract_ratio * 0.5
        traits["abstract_vs_concrete"] = min(max(score, 0.0), 1.0)
        confidences["abstract_vs_concrete"] = min(1.0, (note_count / 50) + (len(topics) / 30))
    else:
        confidences["abstract_vs_concrete"] = 0.1

    # solitary_vs_collaborative
    coauthor_ratio = git.get("coauthor_ratio", 0)
    languages = git.get("languages", {})
    oss_langs = {"Python", "JavaScript", "TypeScript", "Go", "Rust"}
    oss_ratio = sum(languages.get(l, 0) for l in oss_langs) / sum(languages.values()) if languages else 0

    if coauthor_ratio > 0 or languages:
        score = coauthor_ratio * 0.6 + oss_ratio * 0.4
        traits["solitary_vs_collaborative"] = min(max(score, 0.0), 1.0)
        confidences["solitary_vs_collaborative"] = min(1.0, coauthor_ratio * 3 + (sum(languages.values()) / 100))
    else:
        confidences["solitary_vs_collaborative"] = 0.1

    for trait in traits:
        conf = confidences.get(trait, 0.1)
        if conf < 0.3:
            traits[trait] = 0.5

    overall_confidence = sum(confidences.values()) / len(confidences) if confidences else 0.0
    return traits, overall_confidence
