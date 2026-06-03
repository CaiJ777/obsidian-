from typing import Any, Dict, Tuple


def choose_category(text: str, taxonomy: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    categories = taxonomy["categories"]
    default_name = taxonomy.get("default_category", "未分类")
    lowered = text.lower()
    best_name = default_name
    best_score = 0
    for name, item in categories.items():
        score = 0
        for keyword in item.get("keywords", []):
            if str(keyword).lower() in lowered:
                score += 1
        if score > best_score:
            best_name = name
            best_score = score
    return best_name, categories[best_name]
