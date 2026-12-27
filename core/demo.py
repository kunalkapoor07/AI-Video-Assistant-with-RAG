"""Synthetic meeting fixture for offline demo and retrieval checks."""
from core.timeline import Segment, search_excerpts, stamp_range, render_transcript

SEGMENTS = [
    Segment(0, 14, "Priya welcomes the project team and confirms the April pilot."),
    Segment(16, 31, "Amit will prepare the onboarding checklist by Friday."),
    Segment(34, 52, "The budget is capped at fifty thousand rupees for the pilot."),
    Segment(55, 72, "Sara will organize usability interviews with six volunteers."),
    Segment(75, 90, "The team approved postponing paid advertising until June."),
    Segment(92, 104, "The unresolved question is whether the dashboard needs an export button."),
]


class DemoSearch:
    """Show matching source text, rather than pretend to generate AI answers."""
    def invoke(self, query):
        results = search_excerpts(query, SEGMENTS, k=3)
        if not results:
            return "No matching keyword evidence in the synthetic transcript."
        return "\n\n".join(
            f"[{stamp_range(item.start, item.end)}] {item.text}"
            for item in results
        )


def demo_result():
    return {
        "title": "Synthetic April pilot planning",
        "transcript": render_transcript(SEGMENTS),
        "summary": "Synthetic example: the team discussed onboarding, budgets, interviews and promotion.",
        "action_items": "Amit: onboarding checklist by Friday. Sara: six volunteer interviews.",
        "key_decisions": "Pilot budget capped at fifty thousand rupees. Paid advertising delayed until June.",
        "open_questions": "Does the dashboard need an export button?",
        "rag_chain": DemoSearch(),
        "demo_mode": True,
    }


EXPECTED = [
    ("onboarding checklist", 16),
    ("pilot budget", 34),
    ("usability interviews", 55),
    ("paid advertising", 75),
    ("export button", 92),
]


def offline_report():
    hits = sum(bool(found and found[0].start == expected) for question, expected in EXPECTED
               for found in [search_excerpts(question, SEGMENTS)])
    return {"queries": len(EXPECTED), "top_one_hits": hits, "accuracy": hits / len(EXPECTED)}


if __name__ == "__main__":
    print(offline_report())
