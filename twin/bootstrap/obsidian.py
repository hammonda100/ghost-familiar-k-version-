import re
import json
import math
from pathlib import Path
from typing import Dict, List, Any, Tuple
from collections import Counter


def analyze_vault(vault_path: str) -> Dict[str, Any]:
    vault = Path(vault_path).expanduser()
    if not vault.exists():
        return {"error": "Vault path does not exist"}

    md_files = list(vault.rglob("*.md"))
    if not md_files:
        return {"error": "No markdown files found"}

    note_count = len(md_files)
    total_words = 0
    total_links = 0
    tag_counter = Counter()
    folder_depths = []
    sentence_lengths = []
    all_text = []
    task_done = 0
    task_total = 0

    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8", errors="ignore")
        all_text.append(text)
        words = text.split()
        total_words += len(words)

        # Links [[...]]
        links = re.findall(r'\[\[([^\]]+)\]\]', text)
        total_links += len(links)

        # Tags #tag
        tags = re.findall(r'#([a-zA-Z0-9_/-]+)', text)
        tag_counter.update(tags)

        # Folder depth
        rel = md_file.relative_to(vault)
        folder_depths.append(len(rel.parts) - 1)

        # Sentence length
        sentences = re.split(r'[.!?]+', text)
        for s in sentences:
            s = s.strip()
            if s:
                sentence_lengths.append(len(s.split()))

        # Tasks
        done_tasks = re.findall(r'- \[x\] .+', text)
        pending_tasks = re.findall(r'- \[ \] .+', text)
        task_done += len(done_tasks)
        task_total += len(done_tasks) + len(pending_tasks)

    avg_note_length = total_words / note_count if note_count else 0
    avg_sentence_length = sum(sentence_lengths) / len(sentence_lengths) if sentence_lengths else 0
    link_density = total_links / note_count if note_count else 0
    avg_folder_depth = sum(folder_depths) / len(folder_depths) if folder_depths else 0
    completion_ratio = task_done / task_total if task_total else 0

    # Vocabulary richness (unique words / total words)
    all_words = " ".join(all_text).lower().split()
    unique_words = set(re.findall(r'[a-z]+', " ".join(all_text).lower()))
    vocab_richness = len(unique_words) / len(all_words) if all_words else 0

    # TF-IDF for top concepts
    top_concepts = _extract_top_concepts(all_text, n=30)

    return {
        "note_count": note_count,
        "avg_note_length": avg_note_length,
        "link_density": link_density,
        "top_tags": dict(tag_counter.most_common(20)),
        "avg_folder_depth": avg_folder_depth,
        "completion_ratio": completion_ratio,
        "avg_sentence_length": avg_sentence_length,
        "vocab_richness": vocab_richness,
        "top_concepts": top_concepts,
        "total_words": total_words,
    }


def _extract_top_concepts(texts: List[str], n: int = 30) -> List[Tuple[str, float]]:
    # Simple TF-IDF extraction
    from collections import defaultdict
    import re

    # Tokenize and clean
    docs = []
    for text in texts:
        words = re.findall(r'[a-z]{3,15}', text.lower())
        # Filter common stop words
        stop = {"the","and","for","are","but","not","you","all","can","had","her","was","one","our","out","day","get","has","him","his","how","its","may","new","now","old","see","two","way","who","boy","did","she","use","her","than","them","well","were","will","with","have","this","that","from","they","know","want","been","good","much","some","time","very","when","come","here","just","like","long","make","many","over","such","take","than","them","well","were","what","your","said","each","which","their","would","there","could","other","after","first","never","these","think","where","being","every","great","might","shall","still","those","while","about","before","right","through","years","should","little","around","another","because","between","without","something","nothing","everything","someone","anyone","everyone","myself","himself","herself","itself","ourselves","themselves"}
        words = [w for w in words if w not in stop]
        docs.append(words)

    if not docs:
        return []

    # Compute TF-IDF
    tfidf = defaultdict(float)
    for word in set(w for doc in docs for w in doc):
        df = sum(1 for doc in docs if word in doc)
        idf = math.log(len(docs) / (df + 1)) + 1
        for doc in docs:
            tf = doc.count(word) / len(doc) if doc else 0
            tfidf[word] += tf * idf

    sorted_concepts = sorted(tfidf.items(), key=lambda x: x[1], reverse=True)
    return sorted_concepts[:n]
