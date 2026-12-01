from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError

from app.core.config import settings

logger = logging.getLogger(__name__)


class GeneratedMCQ(BaseModel):
    question_text: str = Field(..., min_length=5)
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_option_index: int = Field(..., ge=0, le=3)
    explanation: str = Field(default="")


class GeneratedExamPayload(BaseModel):
    questions: list[GeneratedMCQ] = Field(..., min_length=10, max_length=10)


class GeneratedCatchUpPayload(BaseModel):
    summary: str = Field(..., min_length=30)
    questions: list[GeneratedMCQ] = Field(..., min_length=5, max_length=5)


@dataclass
class AIGenerationResult:
    provider: str
    mode: str  # "live_llm" | "deterministic_fallback"
    data: Any


class AIService:
    """Real multi-provider LLM client (Gemini / OpenAI / Anthropic) with strict JSON validation."""

    def _resolve_provider(self) -> tuple[str | None, str | None]:
        pref = settings.AI_PROVIDER
        candidates: list[tuple[str, str | None]] = []
        if pref == "gemini":
            candidates = [("gemini", settings.GEMINI_API_KEY)]
        elif pref == "openai":
            candidates = [("openai", settings.OPENAI_API_KEY)]
        elif pref == "anthropic":
            candidates = [("anthropic", settings.ANTHROPIC_API_KEY)]
        else:  # auto
            candidates = [
                ("gemini", settings.GEMINI_API_KEY),
                ("openai", settings.OPENAI_API_KEY),
                ("anthropic", settings.ANTHROPIC_API_KEY),
            ]
        for provider, key in candidates:
            if key and key.strip():
                return provider, key.strip()
        return None, None

    @staticmethod
    def _extract_json_object(raw_text: str) -> dict[str, Any]:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("LLM response did not contain a valid JSON object.")
        return json.loads(cleaned[start : end + 1])

    async def _call_gemini(self, api_key: str, system_prompt: str, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=settings.AI_HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            body = resp.json()
        return body["candidates"][0]["content"]["parts"][0]["text"]

    async def _call_openai(self, api_key: str, system_prompt: str, user_prompt: str) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.OPENAI_MODEL,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=settings.AI_HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()
        return body["choices"][0]["message"]["content"]

    async def _call_anthropic(self, api_key: str, system_prompt: str, user_prompt: str) -> str:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.ANTHROPIC_MODEL,
            "max_tokens": 4096,
            "temperature": 0.3,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        async with httpx.AsyncClient(timeout=settings.AI_HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()
        return body["content"][0]["text"]

    async def _invoke_llm(self, provider: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
        if provider == "gemini":
            return await self._call_gemini(api_key, system_prompt, user_prompt)
        if provider == "openai":
            return await self._call_openai(api_key, system_prompt, user_prompt)
        if provider == "anthropic":
            return await self._call_anthropic(api_key, system_prompt, user_prompt)
        raise ValueError(f"Unsupported AI provider: {provider}")

    @staticmethod
    def _extract_sentences_and_keywords(text: str) -> tuple[list[str], list[str]]:
        raw_sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?;\n])\s+", text.strip())
            if len(s.strip()) >= 12
        ]
        if not raw_sentences:
            raw_sentences = [text.strip()]

        stop_words = {
            "uchun", "bilan", "hamda", "orqali", "sifatida", "bo'yicha", "asosida",
            "degani", "hisoblanadi", "bo'ladi", "qiladi", "mumkin", "kerak", "haqida",
            "tizimi", "mavzu", "darsda", "their", "about", "which", "where", "there",
            "these", "those", "being", "having", "under", "after", "before",
        }
        tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿʻʼ'’\-]{5,}", text)
        keywords: list[str] = []
        seen: set[str] = set()
        for tok in tokens:
            clean = tok.strip("-'’ʻʼ")
            low = clean.lower()
            if len(clean) >= 5 and low not in stop_words and low not in seen:
                seen.add(low)
                keywords.append(clean)
        return raw_sentences, keywords

    def _deterministic_note_questions(
        self,
        *,
        subject_name: str,
        title: str,
        note_text: str,
        count: int,
    ) -> list[GeneratedMCQ]:
        """Deterministic text-derived fallback when no live LLM API key is configured."""
        sentences, keywords = self._extract_sentences_and_keywords(note_text)
        while len(keywords) < 12:
            keywords.extend(
                [
                    f"{subject_name} qonuniyati",
                    f"{title} tushunchasi",
                    "Asosiy ta'rif",
                    "Amaliy qo'llanilishi",
                    "Tahliliy usul",
                    "Formula va bog'liqlik",
                    "Nazorat mezonlari",
                    "Qiyosiy xulosa",
                    "Mantiqiy ketma-ketlik",
                    "Tizimli yondashuv",
                    "Tajriba natijasi",
                    "Nazariy asos",
                ]
            )

        questions: list[GeneratedMCQ] = []
        for idx in range(count):
            sent = sentences[idx % len(sentences)]
            # Pick a keyword appearing in this sentence if possible
            target_kw = None
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", sent, flags=re.IGNORECASE):
                    target_kw = kw
                    break
            if target_kw is None:
                target_kw = keywords[idx % len(keywords)]

            distractors: list[str] = []
            offset = idx + 1
            while len(distractors) < 3 and offset < len(keywords) + 20:
                cand = keywords[offset % len(keywords)]
                if cand.lower() != target_kw.lower() and cand not in distractors:
                    distractors.append(cand)
                offset += 1
            while len(distractors) < 3:
                distractors.append(f"Muqobil tushuncha #{len(distractors) + 1}")

            correct_pos = idx % 4
            options = distractors[:3]
            options.insert(correct_pos, target_kw)

            masked_sentence = re.sub(
                rf"\b{re.escape(target_kw)}\b",
                "______",
                sent,
                count=1,
                flags=re.IGNORECASE,
            )
            if masked_sentence != sent:
                q_text = (
                    f"[{subject_name} — {title}] Konspektdagi quyidagi fikrda tushib qolgan "
                    f"asosiy tushunchani toping: \"{masked_sentence}\""
                )
            else:
                snippet = sent[:150] + ("..." if len(sent) > 150 else "")
                q_text = (
                    f"[{subject_name} — {title}] \"{snippet}\" mazmuniga eng mos keluvchi "
                    f"asosiy atamani tanlang (savol #{idx + 1}):"
                )

            questions.append(
                GeneratedMCQ(
                    question_text=q_text,
                    options=options,
                    correct_option_index=correct_pos,
                    explanation=f"Manba konspekt jumlasi asosida to'g'ri javob: {target_kw}.",
                )
            )
        return questions

    async def generate_exam_from_notes(
        self,
        *,
        subject_name: str,
        title: str,
        note_text: str,
        image_reference_url: str | None = None,
    ) -> AIGenerationResult:
        provider, api_key = self._resolve_provider()

        if provider and api_key:
            system_prompt = (
                "You are an expert Uzbek school pedagogy AI for 'Mening Maktabim'. "
                "Generate exactly 10 high-quality multiple-choice questions strictly grounded in the student's lesson notes. "
                "Write in the same language as the student's notes (Uzbek by default). "
                "Return ONLY valid JSON matching: "
                '{"questions": [{"question_text": "...", "options": ["A", "B", "C", "D"], '
                '"correct_option_index": 0, "explanation": "..."}]} '
                "with exactly 10 questions and 4 options each."
            )
            user_prompt = (
                f"Subject: {subject_name}\n"
                f"Topic/Title: {title}\n"
                f"Image Reference: {image_reference_url or 'None'}\n"
                f"Student Notes:\n{note_text}"
            )
            try:
                raw = await self._invoke_llm(provider, api_key, system_prompt, user_prompt)
                parsed_dict = self._extract_json_object(raw)
                validated = GeneratedExamPayload.model_validate(parsed_dict)
                return AIGenerationResult(
                    provider=provider,
                    mode="live_llm",
                    data=validated,
                )
            except (httpx.HTTPError, ValueError, KeyError, ValidationError) as exc:
                logger.warning("Live AI provider '%s' failed for notes-to-test: %s", provider, exc)
                if not settings.AI_ALLOW_DETERMINISTIC_FALLBACK:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"AI provayderi ({provider}) javobini qayta ishlashda xatolik: {exc}",
                    ) from exc
        elif not settings.AI_ALLOW_DETERMINISTIC_FALLBACK:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "AI provayder API kaliti (.env ichida GEMINI_API_KEY, OPENAI_API_KEY yoki "
                    "ANTHROPIC_API_KEY) sozlanmagan."
                ),
            )

        fallback_questions = self._deterministic_note_questions(
            subject_name=subject_name,
            title=title,
            note_text=note_text,
            count=10,
        )
        return AIGenerationResult(
            provider="deterministic_nlp",
            mode="deterministic_fallback",
            data=GeneratedExamPayload(questions=fallback_questions),
        )

    async def generate_spravka_catchup(
        self,
        *,
        subject_name: str,
        lesson_topic: str,
        lesson_description: str | None,
        absence_reason: str,
    ) -> AIGenerationResult:
        provider, api_key = self._resolve_provider()

        if provider and api_key:
            system_prompt = (
                "You are an empathetic AI Tutor for 'Mening Maktabim' helping a student catch up on a missed lesson. "
                "Write in clear Uzbek language. Produce a structured lesson catch-up summary and exactly 5 comprehension "
                "multiple-choice questions. Return ONLY valid JSON matching: "
                '{"summary": "...", "questions": [{"question_text": "...", "options": ["A", "B", "C", "D"], '
                '"correct_option_index": 0, "explanation": "..."}]}'
            )
            user_prompt = (
                f"Subject: {subject_name}\n"
                f"Missed Lesson Topic: {lesson_topic}\n"
                f"Lesson Details: {lesson_description or 'Standard curriculum topic'}\n"
                f"Student Absence Context: {absence_reason}"
            )
            try:
                raw = await self._invoke_llm(provider, api_key, system_prompt, user_prompt)
                parsed_dict = self._extract_json_object(raw)
                validated = GeneratedCatchUpPayload.model_validate(parsed_dict)
                return AIGenerationResult(
                    provider=provider,
                    mode="live_llm",
                    data=validated,
                )
            except (httpx.HTTPError, ValueError, KeyError, ValidationError) as exc:
                logger.warning("Live AI provider '%s' failed for online-spravka: %s", provider, exc)
                if not settings.AI_ALLOW_DETERMINISTIC_FALLBACK:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"AI Tutor ({provider}) xatoligi: {exc}",
                    ) from exc
        elif not settings.AI_ALLOW_DETERMINISTIC_FALLBACK:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI Tutor uchun API kaliti .env faylida sozlanmagan.",
            )

        source_text = (
            f"{subject_name} fanidan '{lesson_topic}' mavzusi bo'yicha qoldirilgan dars konspekti. "
            f"{lesson_description or ''} "
            f"Asosiy maqsad: {lesson_topic} tushunchasini tushunish, asosiy qoidalarni tahlil qilish, "
            f"amaliy misollar orqali mustahkamlash va nazorat savollariga tayyorlanish."
        )
        summary = (
            f"### Qoldirilgan dars bo'yicha qisqacha konspekt ({subject_name})\n"
            f"**Mavzu:** {lesson_topic}\n\n"
            f"1. **Mavzuning mohiyati:** {lesson_description or f'{lesson_topic} mavzusining asosiy nazariy tamoyillari va darslikdagi ta’riflari.'}\n"
            f"2. **O'zlashtirish rejasi:** Avval asosiy atamalarni daftarga yozib oling, so'ngra 2–3 ta amaliy mashq bajaring.\n"
            f"3. **Tekshiruv:** Quyidagi 5 ta tushunish testini yakunlaganingizda o'zlashtirish holatingiz tizimda qayd etiladi.\n"
            f"*(Eslatma: Ushbu konspekt deterministik non-live rejimda yaratildi — jonli AI uchun .env ga API kalit qo'shing.)*"
        )
        questions = self._deterministic_note_questions(
            subject_name=subject_name,
            title=lesson_topic,
            note_text=source_text,
            count=5,
        )
        return AIGenerationResult(
            provider="deterministic_nlp",
            mode="deterministic_fallback",
            data=GeneratedCatchUpPayload(summary=summary, questions=questions),
        )


ai_service = AIService()
