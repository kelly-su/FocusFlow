"""
Context Classifier for FocusFlow
Categorizes calendar events into context types based on title,
description, and attendee count using rule-based classification.
"""

import re


# Keyword patterns for each context type (case-insensitive)
CONTEXT_PATTERNS = {
    "meeting": [
        r"\b(standup|stand-up|stand up)\b",
        r"\b(sync|1[:\-]1|one-on-one|1 on 1)\b",
        r"\b(review|retro|retrospective|sprint)\b",
        r"\b(interview|debrief|kickoff|kick-off)\b",
        r"\b(all[\s-]?hands|town[\s-]?hall)\b",
        r"\b(call|meeting|huddle|check[\s-]?in)\b",
        r"\b(workshop|brainstorm|planning)\b",
        r"\b(demo|presentation|pitch)\b",
    ],
    "focus": [
        r"\b(focus|deep[\s-]?work|heads[\s-]?down)\b",
        r"\b(blocked|no[\s-]?meetings|do not book)\b",
        r"\b(coding|programming|dev[\s-]?time)\b",
        r"\b(writing|research|study|homework)\b",
        r"\b(work)\b",
    ],
    "personal": [
        r"\b(lunch|dinner|breakfast|coffee)\b",
        r"\b(gym|workout|exercise|yoga|run)\b",
        r"\b(doctor|dentist|appointment|therapy)\b",
        r"\b(pickup|drop[\s-]?off|errand)\b",
        r"\b(break|nap|personal)\b",
        r"\b(birthday|party|celebration)\b",
        r"\b(sleepover|hangout|hang out)\b",
        r"\b(yogurtland|xfish|voodoo donuts|ayce|pickleball)\b",
        r"\b(vons|groceries|grocery|target|shopping)\b",
        r"\b(naut voyage)\b",
    ],
    "transit": [
        r"\b(commute|drive|driving)\b",
        r"\b(flight|travel|airport)\b",
        r"\b(walk|walking|transit)\b",
        r"\b(uber|lyft|train|bus)\b",
        r"\b(parking)\b",
    ],
    "class": [
        r"\b(class|lecture|lab|section)\b",
        r"\b(office[\s-]?hours|recitation)\b",
        r"\b(cs\s?\d|math\s?\d|econ\s?\d)\b",
        r"\b(midterm|final|exam)\b",
        r"\b(amst|buad|mpks)\b",
    ],
    "community": [
        r"\b(church|worship|prayer|sermon)\b",
        r"\b(bible|scripture|devotion)\b",
        r"\b(small[\s-]?group|sg)\b",
        r"\b(large[\s-]?group)\b",
        r"\b(fellowship|ministry)\b",
        r"\b(gateway|ibc|icf|aacf|core)\b",
        r"\b(titus|baptism)\b",
    ],
}


def classify_event(event):
    """
    Classify a calendar event into a context type.

    Args:
        event: Dict with keys 'summary', 'description', 'attendee_count'

    Returns:
        String context type: 'meeting', 'focus', 'personal', 'transit', 'class', or 'unclassified'
    """
    title = (event.get("summary") or "").lower()
    description = (event.get("description") or "").lower()
    attendee_count = event.get("attendee_count", 0)
    searchable = f"{title} {description}"

    # Check each context type's patterns
    scores = {}
    for context, patterns in CONTEXT_PATTERNS.items():
        match_count = sum(1 for p in patterns if re.search(p, searchable))
        if match_count > 0:
            scores[context] = match_count

    # If patterns matched, return the highest-scoring context
    if scores:
        return max(scores, key=scores.get)

    # Fallback heuristic: if it has other attendees, it's probably a meeting
    if attendee_count >= 2:
        return "meeting"

    return "unclassified"


def classify_events(events):
    """
    Classify a list of calendar events.

    Args:
        events: List of event dicts

    Returns:
        List of events with 'context_type' field added
    """
    for event in events:
        event["context_type"] = classify_event(event)
    return events


# ──────────────────────────────────────────────
# Test with sample data
# ──────────────────────────────────────────────
if __name__ == "__main__":
    test_events = [
        {"summary": "Team Standup", "description": "", "attendee_count": 5},
        {"summary": "Deep Work Block", "description": "No meetings", "attendee_count": 0},
        {"summary": "Lunch with Sarah", "description": "", "attendee_count": 1},
        {"summary": "CS 401 Lecture", "description": "", "attendee_count": 0},
        {"summary": "Drive to campus", "description": "", "attendee_count": 0},
        {"summary": "Project sync with Abhijay", "description": "", "attendee_count": 1},
        {"summary": "Random Event", "description": "", "attendee_count": 0},
        {"summary": "Quarterly Review", "description": "Review Q1 metrics", "attendee_count": 8},
    ]

    classified = classify_events(test_events)
    print("Context Classification Test Results:")
    print(f"{'─' * 50}")
    for event in classified:
        print(f"  {event['summary']:30s} → {event['context_type']}")
