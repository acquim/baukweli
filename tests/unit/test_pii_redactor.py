"""Tests for the PII redactor."""

import pytest

from src.services.nlp.pii_redactor import redact_pii, redact_pii_batch


class TestPIIRedaction:
    """Tests for PII redaction functionality."""

    def test_empty_text_unchanged(self):
        """Empty or None text should return as-is."""
        assert redact_pii("") == ""
        assert redact_pii(None) is None

    def test_text_without_pii_unchanged(self):
        """Text without PII should remain unchanged."""
        text = "Heizung im Badezimmer funktioniert nicht"
        result = redact_pii(text)
        assert result == text

    def test_email_redaction(self):
        """Email addresses should be redacted."""
        text = "Kontakt: max.mustermann@example.com oder info@test.de"
        result = redact_pii(text)
        assert "[EMAIL_REDACTED]" in result
        assert "max.mustermann@example.com" not in result
        assert "info@test.de" not in result

    def test_german_phone_format_redaction(self):
        """German phone numbers should be redacted."""
        phone_formats = [
            "+49 30 1234567",
            "+49 (0)30 12345678",
            "0049 30 1234567",
            "030 1234567",
            "030/1234567",
            "030-1234567",
            "0171 12345678",  # Mobile
            "01512 3456789",  # Mobile
        ]
        for phone in phone_formats:
            text = f"Rufen Sie an: {phone}"
            result = redact_pii(text)
            assert "[PHONE_REDACTED]" in result, f"Phone not redacted: {phone}"
            assert phone not in result, f"Phone still present: {phone}"

    def test_multiple_pii_types_redacted(self):
        """Multiple PII types in same text should all be redacted."""
        text = "Mieter Max Mustermann, Tel: 030 1234567, max@example.com meldet Schaden"
        result = redact_pii(text)
        assert "[PHONE_REDACTED]" in result
        assert "[EMAIL_REDACTED]" in result
        assert "030 1234567" not in result
        assert "max@example.com" not in result

    def test_batch_redaction(self):
        """Batch redaction should process multiple texts."""
        texts = [
            "Kontakt: test@example.com",
            "Anruf unter 0171 12345678",
            "Keine PII hier",
        ]
        results = redact_pii_batch(texts)
        assert len(results) == 3
        assert "[EMAIL_REDACTED]" in results[0]
        assert "[PHONE_REDACTED]" in results[1]
        assert results[2] == "Keine PII hier"

    def test_batch_empty_list(self):
        """Empty batch should return empty list."""
        assert redact_pii_batch([]) == []

    def test_partial_phone_not_over_redacted(self):
        """Numbers that aren't phone numbers should not be redacted."""
        text = "Wohnung 123 im 4. Stock"
        result = redact_pii(text)
        assert "123" in result
        assert "[PHONE_REDACTED]" not in result

    def test_international_phone_format(self):
        """International phone formats should be redacted."""
        text = "Erreichbar unter +43 1 2345678"
        result = redact_pii(text)
        assert "[PHONE_REDACTED]" in result


class TestPIIRedactionEdgeCases:
    """Edge cases for PII redaction."""

    def test_email_in_middle_of_sentence(self):
        """Email embedded in sentence should be redacted."""
        text = "Senden Sie Details an hausverwaltung@immobilien.de für weitere Infos"
        result = redact_pii(text)
        assert "[EMAIL_REDACTED]" in result
        assert "hausverwaltung@immobilien.de" not in result

    def test_multiple_emails_same_text(self):
        """Multiple emails should all be redacted."""
        text = "CC: a@b.de und c@d.de"
        result = redact_pii(text)
        assert result.count("[EMAIL_REDACTED]") == 2

    def test_phone_with_extension(self):
        """Phone numbers with extensions should be handled."""
        text = "Durchwahl: 030 1234567-89"
        result = redact_pii(text)
        # The core phone number should be redacted
        assert "1234567" not in result

    def test_preserves_non_pii_numbers(self):
        """Non-PII numbers like ticket IDs should be preserved."""
        text = "Ticket #12345 bearbeitet"
        result = redact_pii(text)
        assert "12345" in result
