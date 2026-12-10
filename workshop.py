import os


SERVICES = [
    {
        "title": "Inspektion und Wartung",
        "description": "Regelmäßige Wartung und Inspektionen für Ihr Fahrzeug.",
    },
    {
        "title": "Bremsenservice",
        "description": "Prüfung und Reparatur von Bremsen und Bremsbelägen.",
    },
    {
        "title": "Diagnose und Reparatur",
        "description": "Fehlersuche und Reparaturen für viele Fahrzeugmarken.",
    },
    {
        "title": "Reifenservice",
        "description": "Reifenwechsel und Prüfung des Reifenprofils.",
    },
]

TOPICS = [
    "Inspektion und Wartung",
    "Bremsenservice",
    "Diagnose und Reparatur",
    "Reifenservice",
    "Sonstige Anfrage",
]

FAQS = [
    {
        "question": "Wie kann ich einen Termin anfragen?",
        "answer": "Nutzen Sie das Kontaktformular. Die Werkstatt meldet sich bei Ihnen.",
    },
    {
        "question": "Welche Fahrzeugmarken werden betreut?",
        "answer": "Bitte fragen Sie direkt bei der Werkstatt nach.",
    },
    {
        "question": "Was kostet eine Reparatur?",
        "answer": "Die Kosten hängen vom Fahrzeug und vom Umfang der Arbeit ab. Fragen Sie ein individuelles Angebot an.",
    },
]


def get_workshop():
    return {
        "name": os.getenv("WORKSHOP_NAME", "AutoWerk"),
        "city": os.getenv("WORKSHOP_CITY", "Ihre Stadt"),
        "street": os.getenv("WORKSHOP_STREET", "Werkstattadresse ergänzen"),
        "phone": os.getenv("WORKSHOP_PHONE", "Telefonnummer ergänzen"),
        "email": os.getenv("WORKSHOP_EMAIL", "E-Mail-Adresse ergänzen"),
        "owner": os.getenv("WORKSHOP_OWNER", "Inhaber/in ergänzen"),
        "legal_address": os.getenv(
            "WORKSHOP_LEGAL_ADDRESS", "Vollständige Geschäftsadresse ergänzen"
        ),
    }
