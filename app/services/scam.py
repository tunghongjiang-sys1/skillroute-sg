from __future__ import annotations

import re
from typing import Any


RULES: tuple[dict[str, Any], ...] = (
    {
        "title": "Recruitment fee request",
        "pattern": r"\b(pay|payment|fee|deposit|purchase|buy|transfer)\b.{0,60}\b(training|equipment|starter kit|background check|application|uniform|course)\b",
        "points": 30,
        "explanation": "Legitimate employers normally do not ask applicants to pay fees for training, equipment, background checks or applications.",
    },
    {
        "title": "Hard-to-reverse payment",
        "pattern": r"\b(gift card|crypto(?:currency)?|bitcoin|btc|usdt|wire transfer|money transfer|western union|wise transfer)\b",
        "points": 36,
        "explanation": "The message names a payment method that is difficult to reverse or trace once sent.",
    },
    {
        "title": "Password or OTP request",
        "pattern": r"\b(password|one[- ]?time password|otp|2fa|mfa|bank login|pin number|security code|verification code)\b",
        "points": 42,
        "explanation": "Recruiters should never ask for passwords, one-time codes, PINs or banking login details.",
    },
    {
        "title": "Sensitive financial data",
        "pattern": r"\b(bank account|credit card|debit card|routing number|card number|cvv|paynow|paypal login)\b",
        "points": 26,
        "explanation": "Financial details are sensitive and should only be collected through verified payroll or HR systems after a legitimate offer.",
    },
    {
        "title": "Private messaging channel",
        "pattern": r"\b(telegram|whatsapp|signal|wechat)\b.{0,70}\b(interview|recruiter|job|hiring|offer|hr)\b|\b(interview|recruiter|job|hiring|offer|hr)\b.{0,70}\b(telegram|whatsapp|signal|wechat)\b",
        "points": 16,
        "explanation": "Moving hiring quickly to private chat apps can make the recruiter harder to verify.",
    },
    {
        "title": "Urgency pressure",
        "pattern": r"\b(act now|immediately|within (?:an )?hour|urgent|limited slots|today only|reply now|last chance|do not delay)\b",
        "points": 16,
        "explanation": "Pressure to act fast is often used to stop applicants from checking the employer independently.",
    },
    {
        "title": "No normal selection process",
        "pattern": r"\b(no interview|instant hire|guaranteed job|guaranteed income|selected without interview|hired immediately)\b",
        "points": 24,
        "explanation": "Real jobs rarely promise immediate hiring or guaranteed income without a normal screening process.",
    },
    {
        "title": "Unusual pay claim",
        "pattern": r"\b(earn|salary|income|make)\b.{0,35}\b\$?\d{3,}(?:\s*per\s*(?:day|hour|shift))\b|\b\$?\d{3,}(?:\s*per\s*(?:day|hour|shift))\b.{0,35}\b(simple|easy|part[- ]?time|few hours)\b",
        "points": 20,
        "explanation": "High pay for little stated work is a common lure in fake job messages.",
    },
    {
        "title": "Package forwarding",
        "pattern": r"\b(receive|accept|collect)\b.{0,45}\b(package|parcel|shipment)\b.{0,45}\b(reship|forward|send|mail)\b",
        "points": 38,
        "explanation": "Package-forwarding roles can be connected to stolen goods or payment fraud.",
    },
    {
        "title": "Identity document request",
        "pattern": r"\b(passport|identity card|national id|nric|singpass|driver'?s license)\b.{0,70}\b(send|photo|copy|share|upload|login)\b|\b(send|photo|copy|share|upload|login)\b.{0,70}\b(passport|identity card|national id|nric|singpass|driver'?s license)\b",
        "points": 34,
        "explanation": "Identity documents and Singpass details should only be shared through verified official channels.",
    },
    {
        "title": "Shortened or suspicious link",
        "pattern": r"\b(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly|shorturl\.at|is\.gd|cutt\.ly|rebrand\.ly)/\S+",
        "points": 18,
        "explanation": "Short links hide the real destination, making it harder to verify whether the site belongs to the employer.",
    },
    {
        "title": "Off-platform document upload",
        "pattern": r"\b(upload|submit|send)\b.{0,55}\b(resume|cv|passport|id|bank details|documents?)\b.{0,55}\b(link|form|drive|dropbox|telegram|whatsapp)\b",
        "points": 18,
        "explanation": "Requests to upload personal documents through unofficial links or chat apps need extra verification.",
    },
    {
        "title": "Personal-email recruiter",
        "pattern": r"\b(?:gmail|yahoo|hotmail|outlook|icloud)\.com\b.{0,80}\b(recruiter|hr|hiring|job|offer|interview)\b|\b(recruiter|hr|hiring|job|offer|interview)\b.{0,80}\b(?:gmail|yahoo|hotmail|outlook|icloud)\.com\b",
        "points": 14,
        "explanation": "Recruiters for established employers usually contact applicants through a company domain or verified hiring platform.",
    },
    {
        "title": "Cheque or money-mule pattern",
        "pattern": r"\b(deposit|cash|receive)\b.{0,45}\b(cheque|check|payment|funds|money)\b.{0,45}\b(send|transfer|forward|return)\b",
        "points": 38,
        "explanation": "Receiving money and forwarding part of it is a high-risk payment-fraud pattern.",
    },
    {
        "title": "Remote work lure",
        "pattern": r"\b(work from home|remote job|online job)\b.{0,70}\b(no experience|few hours|easy task|daily pay|immediate start)\b",
        "points": 18,
        "explanation": "Easy remote-work offers with immediate pay or no screening are common in fake job messages.",
    },
)


def _snippet(text: str, match: re.Match[str], radius: int = 58) -> str:
    start = max(0, match.start() - radius)
    end = min(len(text), match.end() + radius)
    snippet = " ".join(text[start:end].split())
    if start > 0:
        snippet = f"... {snippet}"
    if end < len(text):
        snippet = f"{snippet} ..."
    return snippet


def check_message(text: str) -> dict[str, Any]:
    findings = []
    score = 0
    for rule in RULES:
        match = re.search(rule["pattern"], text, re.IGNORECASE | re.DOTALL)
        if match:
            points = int(rule["points"])
            score += points
            findings.append(
                {
                    "title": rule["title"],
                    "severity": "high" if points >= 30 else "medium",
                    "explanation": rule["explanation"],
                    "evidence": _snippet(text, match),
                    "points": points,
                }
            )
    if len(findings) >= 3:
        score += 10
    score = min(100, score)
    if score >= 60:
        risk = "High"
    elif score >= 25:
        risk = "Medium"
    else:
        risk = "Low"
    advice = [
        "Verify the employer using an independently found official website or phone number.",
        "Do not send money, passwords, one-time codes or banking login details to a recruiter.",
        "Check the sender's domain, the listing date and whether the role also appears on the employer's official careers page.",
    ]
    if any(item["title"] in {"Shortened or suspicious link", "Off-platform document upload"} for item in findings):
        advice.append("Do not open links or upload documents until you have confirmed the domain belongs to the employer.")
    if any(item["title"] == "Identity document request" for item in findings):
        advice.append("Do not share identity documents or Singpass details through chat, email or unofficial forms.")
    if not findings:
        advice.insert(0, "No listed warning pattern was detected, but this does not prove the message is genuine.")
    return {
        "risk": risk,
        "score": score,
        "findings": findings,
        "advice": advice,
        "summary": f"{len(findings)} warning pattern{'s' if len(findings) != 1 else ''} found.",
    }
