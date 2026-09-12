"""Idempotently configure the seven approved OBSIDIAN symposium events.

This command is explicit and guarded. It never deletes documents and is limited
to the target event codes plus the category records required by the Event model.
"""
from __future__ import annotations

import os
from typing import Any

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.models.events import EventCapability, EventStatus
from app.services.events import EventService


PROJECT = "obsidian-b25e6"
CONFIRMATION = "YES"
TARGET_CODES = (
    "CIPHERTALK",
    "OVERTHEWIRE",
    "CYBER-DETECTIVE",
    "HACK-THE-MIND",
    "BYTE-KNIGHT",
    "ADZAP",
    "EAGLE-EYE",
)

CATEGORIES = {
    "Paper Presentation": "Technical paper presentation events",
    "Cybersecurity Challenge": "Cybersecurity challenge events",
    "Cyber Investigation": "Cyber investigation events",
    "Cyber Quiz Challenge": "Cybersecurity quiz events",
    "Chess": "Chess and strategy events",
    "Creative / Non-Technical": "Creative non-technical events",
    "Observation Challenge": "Observation challenge events",
}


def _bullets(items: list[str]) -> str:
    return "\n".join(f"• {item}" for item in items)


def _numbered(items: list[str]) -> str:
    return "\n".join(f"{index}. {item}" for index, item in enumerate(items, 1))


def target_events(category_ids: dict[str, str]) -> dict[str, dict[str, Any]]:
    return {
        "CIPHERTALK": {
            "code": "CIPHERTALK", "name": "CipherTalk", "short_label": "Paper",
            "category_id": category_ids["Paper Presentation"], "capability": EventCapability.TEAM,
            "min_team_size": 1, "max_team_size": 4, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.",
            "environment": "On-stage presentation",
            "duration": "7 minutes presentation + 2 minutes Q&A",
            "submission_deadline": "On or before 15th September 2026",
            "description": "CipherTalk is a paper presentation event where participants present a technical or cybersecurity-related topic using a PowerPoint presentation. Teams must clearly identify a problem, propose a solution, and explain the technology stack used.",
            "mechanics": "The submitted PPT must clearly address:\n" + _bullets(["Problem Statement", "Proposed Solution", "Technology Stack"]) + "\n\nThe presentation must contain 10–12 slides and each team receives 7 minutes followed by 2 minutes of Q&A.",
            "rules": _numbered([
                "The submitted PowerPoint presentation must be submitted on or before 15th September 2026.",
                "The presentation must contain 10–12 slides.",
                "Each team will receive 7 minutes for presentation followed by 2 minutes of Q&A.",
                "The presentation must clearly address the problem statement, proposed solution, and technology stack.",
                "All team members must maintain proper discipline during the event.",
                "Any form of malpractice or violation of event rules may lead to disqualification.",
            ]),
            "restrictions": _bullets([
                "Only the submitted PowerPoint presentation may be used for the presentation.",
                "The PPT must be submitted on or before 15th September 2026.",
                "The presentation must contain 10–12 slides.",
                "The presentation is limited to 7 minutes, followed by 2 minutes of Q&A.",
                "The presentation must clearly cover the Problem Statement, Proposed Solution, and Technology Stack.",
                "Any malpractice or violation of the event rules may result in disqualification.",
            ]),
            "judging": _bullets(["Problem Understanding", "Proposed Solution", "Technical Accuracy", "Technology Stack", "Presentation Quality", "Clarity of Explanation", "Response during Q&A"]),
        },
        "OVERTHEWIRE": {
            "code": "OVERTHEWIRE", "name": "OverTheWire", "short_label": "Linux",
            "category_id": category_ids["Cybersecurity Challenge"], "capability": EventCapability.INDIVIDUAL,
            "min_team_size": 1, "max_team_size": 1, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "Simulated Linux terminal",
            "duration": "60 minutes",
            "description": "OverTheWire is a simulated Linux terminal challenge consisting of 10 missions. Participants must solve progressively challenging tasks using basic Linux commands and submit the correct flag to unlock each subsequent level.",
            "mechanics": "The challenge consists of 10 missions requiring basic Linux commands such as ls, cd, cat, grep, and related commands.\nParticipants must find and submit the correct flag to unlock the next level.\nExample flag format: FLAG{example_text}\n\nEverything required for the challenge is available within the provided web interface.",
            "rules": _numbered([
                "Participants must use only the provided web interface.",
                "Outside terminals and external tools are prohibited.",
                "AI tools and outside assistance are strictly prohibited.",
                "Participants must submit the correct flag to progress through the missions.",
                "Any attempt to bypass the challenge environment or obtain outside assistance may result in disqualification.",
                "The challenge timer continues even if a participant becomes disconnected.",
            ]),
            "restrictions": _bullets([
                "The challenge must be completed only through the provided simulated Linux terminal/web interface.",
                "Outside terminals are strictly prohibited.",
                "External tools or outside assistance are not permitted.",
                "AI tools including ChatGPT, Gemini, and similar tools are strictly prohibited.",
                "Participants must not obtain assistance from another person.",
                "The challenge timer continues even if the participant becomes disconnected.",
                "Any violation of the tool or assistance policy will result in direct disqualification.",
            ]),
            "judging": _bullets(["Total score", "Fewest hints used", "Fastest completion time", "Hints may result in score deductions."]),
        },
        "CYBER-DETECTIVE": {
            "code": "CYBER-DETECTIVE", "name": "Cyber Detective", "short_label": "Investigation",
            "category_id": category_ids["Cyber Investigation"], "capability": EventCapability.TEAM,
            "min_team_size": 2, "max_team_size": 2, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "Printed case file",
            "duration": "60 minutes",
            "description": "Cyber Detective is a case-based cybersecurity investigation event in which teams analyze a printed case file containing clues, evidence, logs, emails, images, messages, encoded clues, and other digital evidence to solve an assigned cybercrime case.",
            "mechanics": "Participants will receive a printed case file containing clues, evidence, and investigation questions.\nTeams must analyze the provided evidence and solve the assigned cybercrime case.\nEvidence may include logs, emails, images, messages, encoded clues, and other digital evidence.\nParticipants may write, highlight, underline, and make notes on the provided case file.",
            "rules": _numbered([
                "Mobile phones, internet access, AI tools, and external assistance are strictly prohibited.",
                "Participants must not communicate with or obtain answers from other teams.",
                "Teams must submit answers within the 60-minute time limit.",
                "Participants may write, highlight, underline, and make notes on the provided case file.",
                "Any form of malpractice or violation of event rules may lead to disqualification.",
            ]),
            "restrictions": _bullets([
                "Mobile phones and other electronic devices are strictly prohibited.",
                "Internet access and external online resources are prohibited.",
                "AI tools including ChatGPT, Gemini, and similar tools are strictly prohibited.",
                "Participants must not communicate with or obtain answers from other teams.",
                "Only the provided case file and permitted writing materials may be used.",
                "Answers must be submitted within the allotted time.",
                "Any malpractice or violation of event rules may result in disqualification.",
            ]),
            "judging": _bullets(["Accuracy of Answers", "Evidence Analysis", "Logical Reasoning", "Correct Identification of the Suspect", "Final Flag", "In case of a tie, the team that submits the correct final answer first receives priority."]),
        },
        "HACK-THE-MIND": {
            "code": "HACK-THE-MIND", "name": "Hack the Mind", "short_label": "Quiz",
            "category_id": category_ids["Cyber Quiz Challenge"], "capability": EventCapability.TEAM,
            "min_team_size": 2, "max_team_size": 2, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "Live Blooket session",
            "duration": None,
            "description": "Hack the Mind is a live cybersecurity quiz challenge conducted through Blooket. Teams compete through multiple rounds covering cybersecurity trivia, visual recognition, and phishing analysis.",
            "mechanics": "Lobby access:\n• Visit play.blooket.com and enter the 7-digit Game ID projected on the main screen or scan the provided QR code.\n• No Blooket account is required.\n• Teams must enter their official team name as their Blooket nickname for accurate leaderboard tracking.\n\nRound structure:\nRound 1 – The Prelims: 25 general cybersecurity trivia questions.\nRound 2 – Visual Recon: 15 visual questions requiring teams to identify cybersecurity tools, software logos, or hardware shown on screen.\nRound 3 – Threat Hunting: 10 “Phishing or Legit” scenarios in which teams analyze emails or URLs and identify them as malicious or safe.\n\nGame mechanics:\n• While waiting in the lobby, teams may select a Blook avatar.\n• During the rounds, correct answers trigger in-game events and point rewards according to the Blooket game mode selected by the host.",
            "rules": "Teams must enter the official team name as their Blooket nickname and follow the host's live session instructions.",
            "restrictions": _bullets([
                "Exactly 2 members must participate as one team using a single connected device.",
                "No secondary device may be used during active answering periods.",
                "Mobile phones, smartwatches, and other additional electronic devices are prohibited.",
                "Outside internet searches are strictly prohibited during active answering periods.",
                "AI tools including ChatGPT, Gemini, and similar tools are strictly prohibited.",
                "External communication and outside assistance are prohibited.",
                "Teams must use their official team name as their Blooket nickname.",
                "Any team caught cheating will be directly disqualified.",
            ]),
            "judging": "Scores are calculated automatically by the Blooket system based on accuracy and speed. The team ranked first on the final projected leaderboard wins.",
        },
        "BYTE-KNIGHT": {
            "code": "BYTE-KNIGHT", "name": "Byte & Knight", "short_label": "Chess",
            "category_id": category_ids["Chess"], "capability": EventCapability.INDIVIDUAL,
            "min_team_size": 1, "max_team_size": 1, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "In-person / over-the-board",
            "duration": "10 minutes per player (10|0), using chess clocks provided by the organizers",
            "description": "Byte & Knight is an in-person over-the-board chess competition where participants compete using chess clocks under a 10-minute-per-player time control.",
            "mechanics": "Tournament format:\n• Knockout (single-elimination) or Swiss format depending on the final number of registered players.\n\nTouch-move rule:\n• If a player intentionally touches their own piece, they must move it if a legal move exists.\n• If a player touches an opponent's piece, they must capture it if legal.\n\nDisputes and pauses:\n• If an issue or dispute arises, players must immediately pause the clock and raise their hand.\n• No outside assistance, crowd interference, or talking is permitted.",
            "rules": _bullets([
                "Illegal moves will be handled according to the rules specified by the event arbiters.",
                "A second illegal move results in immediate loss of the match.",
                "Players must follow the event arbiter's decisions and chess rules.",
                "Any malpractice or violation of event rules may result in disqualification.",
            ]),
            "restrictions": _bullets([
                "The event is strictly individual; team registration is not permitted.",
                "Mobile phones, smartwatches, and Bluetooth earpieces are strictly prohibited during active play.",
                "All prohibited devices must be completely turned off and stored away.",
                "No outside assistance, crowd interference, or talking is permitted.",
                "Players must pause the clock and raise their hand if a dispute or issue arises.",
            ]),
            "judging": "All decisions and match results finalized by the event arbiters and coordinators are final.",
        },
        "ADZAP": {
            "code": "ADZAP", "name": "AdZap", "short_label": "Creative",
            "category_id": category_ids["Creative / Non-Technical"], "capability": EventCapability.TEAM,
            "min_team_size": 2, "max_team_size": 4, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "Live stage performance",
            "duration": "5 minutes per team",
            "description": "AdZap is a fun, creative non-technical event in which teams create and perform a short advertisement based on a product, service, or concept assigned by the organizers.",
            "mechanics": "Each team will be assigned a product, service, or topic by the organizers.\nTeams will receive 10 minutes of preparation time.\nThe advertisement must be created and performed live on stage.\nTeams are encouraged to use creativity, humor, acting, storytelling, and innovative presentation techniques.\nThe advertisement must have a clear product name, concept, and selling point.\nSafe and organizer-approved props may be used.\nThe performance must be completed within the allotted time.",
            "rules": _numbered([
                "The assigned topic or product cannot be changed.",
                "Teams must prepare and perform within the allotted time.",
                "Mobile phones, internet searches, AI tools, and outside assistance are prohibited during preparation and performance.",
                "Teams must not insult, defame, or intentionally target any individual, college, community, religion, or organization.",
                "Vulgar, offensive, discriminatory, or inappropriate content is strictly prohibited.",
                "Dangerous props, fire, sharp objects, or substances that may damage the venue are prohibited.",
                "Teams must not interfere with another team's performance.",
                "Participants must maintain discipline and follow coordinator instructions.",
                "Exceeding the maximum performance time may result in mark deduction.",
                "Any malpractice or violation of the rules may result in disqualification.",
            ]),
            "restrictions": _bullets([
                "The assigned product, service, or topic cannot be changed.",
                "Teams must prepare and perform within the allotted time.",
                "Mobile phones, internet searches, AI tools, and outside assistance are prohibited.",
                "Teams must not insult, defame, or intentionally target individuals, colleges, communities, religions, or organizations.",
                "Vulgar, offensive, discriminatory, or inappropriate content is prohibited.",
                "Dangerous props, fire, sharp objects, or hazardous substances are prohibited.",
                "Teams must not interfere with another team's performance.",
                "Only safe and organizer-approved props may be used.",
                "Exceeding the maximum performance time may result in mark deduction.",
                "Any malpractice or violation may result in disqualification.",
            ]),
            "judging": "Creativity & Originality – 25%\nActing & Presentation – 20%\nAdvertising Concept & Product Promotion – 20%\nHumor & Audience Engagement – 15%\nTeam Coordination – 10%\nTime Management – 10%\n\nJudging decisions made by the judges and event coordinators are final.",
        },
        "EAGLE-EYE": {
            "code": "EAGLE-EYE", "name": "Eagle Eye", "short_label": "Observation",
            "category_id": category_ids["Observation Challenge"], "capability": EventCapability.INDIVIDUAL,
            "min_team_size": 1, "max_team_size": 1, "fee_paise": 15000,
            "waitlist_enabled": False, "registration_open": True, "is_active": True,
            "is_published": True, "status": EventStatus.OPEN,
            "eligibility": "Open to all college students.", "environment": "Images / cyber-themed pictures / screens",
            "duration": None,
            "description": "Eagle Eye is a fun observation-based event that tests participants' attention, memory, and ability to identify tiny differences and hidden details. Participants will observe images, cyber-themed pictures, or screens for a limited time and identify changes, missing objects, or unusual details.",
            "mechanics": "Each participant will be given a limited time to observe the displayed image or screen.\nParticipants must identify differences, missing objects, or hidden details.\nAnswers must be submitted within the given time.\nEach correct answer earns points.\nIn case of a tie, a tie-breaker round will be conducted.",
            "rules": _numbered([
                "The event can be played individually.",
                "Participants must observe each displayed image or screen only for the time permitted by the organizers.",
                "Answers must be submitted within the specified time.",
                "Mobile phones and electronic devices are not allowed during the event.",
                "Participants must not discuss answers with other participants.",
                "No outside assistance is permitted.",
                "In case of a tie, the organizers will conduct a tie-breaker round.",
                "Any malpractice or violation may result in disqualification.",
            ]),
            "restrictions": _bullets([
                "The event is conducted individually.",
                "Participants must observe each displayed image or screen only for the time permitted by the organizers.",
                "Answers must be submitted within the specified time.",
                "Mobile phones and electronic devices are strictly prohibited during the event.",
                "Participants must not discuss answers with other participants.",
                "No outside assistance is permitted.",
                "Participants must identify differences, missing objects, or hidden details independently.",
                "In case of a tie, the organizers will conduct a tie-breaker round.",
                "Any malpractice or violation may result in disqualification.",
            ]),
            "judging": _bullets(["Correct identification of differences", "Identification of missing objects", "Identification of hidden details", "Accuracy", "Score", "Tie-breaker performance where required"]),
        },
    }


def _category_ids(service: EventService) -> dict[str, str]:
    ids: dict[str, str] = {}
    for name, description in CATEGORIES.items():
        category = service.categories.get_one_by_field("normalized_name", name.casefold())
        if category is None:
            category = service.create_category(name, description)
        elif not category.is_active:
            raise RuntimeError(f"Required event category is inactive: {name}")
        ids[name] = category.id
    return ids


def _existing_event(service: EventService, code: str):
    claim = service._claim("event-code", code).get()
    if claim.exists:
        target_id = (claim.to_dict() or {}).get("target_id")
        return service.events.get_by_id(target_id) if isinstance(target_id, str) else None
    return service.events.get_one_by_field("code", code)


def seed_final_events(service: EventService) -> dict[str, str]:
    category_ids = _category_ids(service)
    results: dict[str, str] = {}
    payloads = target_events(category_ids)
    for code in TARGET_CODES:
        existing = _existing_event(service, code)
        if existing is None:
            service.create_event(payloads[code])
            results[code] = "CREATED"
        else:
            service.update_event(existing.id, payloads[code])
            results[code] = "UPDATED"
    return results


def _validate_runtime(settings: Settings) -> None:
    if settings.app_env != "production" or settings.firebase_project_id != PROJECT or settings.firestore_emulator_host is not None:
        raise SystemExit(f"Final production seed requires APP_ENV=production, project {PROJECT}, and no emulator")
    if os.environ.get("OBSIDIAN_FINAL_EVENT_SEED_CONFIRM") != CONFIRMATION:
        raise SystemExit("Set OBSIDIAN_FINAL_EVENT_SEED_CONFIRM=YES to authorize this production write")


def main() -> None:
    settings = Settings()
    _validate_runtime(settings)
    results = seed_final_events(EventService(get_firestore_client(settings)))
    print("FINAL_EVENT_SEED=COMPLETE")
    for code in TARGET_CODES:
        print(f"{code}={results[code]}")


if __name__ == "__main__":
    main()
