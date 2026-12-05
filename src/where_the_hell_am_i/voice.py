"""Quirky, sarcastic, intelligent personality strings for Where the Hell Am I?"""

from __future__ import annotations

BANNER_QUIPS = [
    "You opened a mysterious repo and immediately questioned your life choices. Let's draw a map.",
    "Reading 500 files by hand builds character. Running whereami builds shipping velocity.",
    "No README? No architecture diagram? No problem. Grab a flashlight.",
    "Cartography for codebases that were clearly 'documented in Slack two years ago.'",
]

SCAN_STAGE_MESSAGES = {
    "scan": "Sniffing out source files and politely ignoring node_modules...",
    "graph": "Untangling imports and figuring out who wakes up whom...",
    "trace": "Following data from shiny front doors down to dark database basements...",
    "tour": "Writing the onboarding tour the previous developer promised to write...",
    "atlas": "Assembling an offline interactive Atlas so you can stop grepping blindly...",
}

VERDICT_TIERS = [
    (85, "Clean Cartography", "Surprisingly civil. You can actually tell where things live without a spirit medium."),
    (70, "Mildly Haunted", "Mostly navigable, with a few haunted corridors and load-bearing utility files."),
    (50, "Load-Bearing Spaghetti", "Touch one helper file and half the repo files a noise complaint."),
    (0, "Abandon Hope All Ye Who cd Here", "Circular imports, mystery hubs, and brave architectural choices. Good luck."),
]


def pick_verdict(score: int) -> tuple[str, str]:
    for floor, title, quip in VERDICT_TIERS:
        if score >= floor:
            return title, quip
    return VERDICT_TIERS[-1][1], VERDICT_TIERS[-1][2]


def blast_radius_quip(count: int) -> str:
    if count == 0:
        return "Blast radius: 0 files. A peaceful leaf node. Safe for your first PR."
    if count <= 2:
        return f"Blast radius: {count} file(s). Mildly consequential. Run tests before bragging."
    if count <= 6:
        return f"Blast radius: {count} files will feel it if you rename something here."
    return f"Blast radius: {count} files will cry if you break this. Tread softly and carry unit tests."


def cycle_quip(cycle_count: int) -> str:
    if cycle_count == 0:
        return "Zero circular imports. Either disciplined architecture or pure luck."
    if cycle_count == 1:
        return "1 circular import loop found. Two files are trapped in an eternal mutual-admiration society."
    return f"{cycle_count} circular import loops found. Modules are importing each other like a group chat."


def orphan_quip(orphan_count: int) -> str:
    if orphan_count == 0:
        return "No orphan files detected. Everything appears to have a job."
    if orphan_count == 1:
        return "1 orphan file found. Either a standalone script or a relic from 2022."
    return f"{orphan_count} orphan files found. Nobody imports them; inspect before deleting."
