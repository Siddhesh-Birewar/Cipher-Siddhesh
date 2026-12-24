"""Handlers for Telegram bot commands (/start, /help, /language)."""

from app.intake.language import SUPPORTED_LANGUAGES


def handle_bot_command(command: str, args: str | None = None) -> tuple[str, str | None]:
    """Return (reply_text, selected_language_or_none) for supported bot commands."""
    normalized_cmd = (command or "").strip().split("@", 1)[0].lower()
    if normalized_cmd == "/start":
        return (
            "Welcome to CIPHER (Citizen Intake & Public Help Resolution)!\n\n"
            "I am your Intake Assistant. You can report civic grievances here in your "
            "preferred language using text, photos, PDF documents, or voice messages.\n\n"
            "How it works:\n"
            "1. Describe your issue and location.\n"
            "2. I will prepare a structured grievance draft.\n"
            "3. You review and confirm the draft before any grievance is registered.\n\n"
            "Use /help for instructions or /language to view supported languages.",
            None,
        )

    if normalized_cmd == "/help":
        return (
            "How to submit a grievance on CIPHER:\n\n"
            "1. Send a message describing the problem and where it is located "
            "(for example: 'I want to report a road damage grievance in Pune.').\n"
            "2. You may also attach a photograph, PDF document, or voice message.\n"
            "3. If any detail is missing, I will ask a quick follow-up question.\n"
            "4. Review the summary I send back and reply YES to register your grievance.\n\n"
            "Commands:\n"
            "/start - Welcome & overview\n"
            "/help - Grievance submission guide\n"
            "/language - View or select supported languages",
            None,
        )

    if normalized_cmd == "/language":
        if args:
            candidate = args.strip().title()
            if candidate in SUPPORTED_LANGUAGES:
                return (
                    f"Language preference updated to {candidate}. "
                    "You can now send your grievance message.",
                    candidate,
                )
            return (
                f"'{args.strip()}' is not in the supported language list.\n\n"
                "Supported languages:\n" + ", ".join(SUPPORTED_LANGUAGES),
                None,
            )

        lang_list = "\n".join(f"- {lang}" for lang in SUPPORTED_LANGUAGES)
        return (
            "CIPHER supports the following languages:\n"
            f"{lang_list}\n\n"
            "You can write directly in any of these languages, or set your preference "
            "with /language <LanguageName> (for example: /language Marathi).",
            None,
        )

    return (
        "Unknown command. Use /start, /help, or /language, or simply describe your grievance.",
        None,
    )
