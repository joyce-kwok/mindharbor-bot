from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

from google import genai
from google.genai import types

from app.config import MODEL_PRICING_PER_1M, Settings
from app.db import MemoryItem
from app.memory_buffer import Turn


STYLE_INSTRUCTIONS = {
    "listener": (
        "你的風格是【純粹傾聽樹洞】：\n"
        "- 先接住對方的感受，用反映式傾聽（Reflective Listening）與情緒命名回應。\n"
        "- 不要急著給建議、不要說教、不要講大道理。\n"
        "- 回覆簡短溫暖（2–4 句為主），像一個可靠又不會批判的香港朋友。"
    ),
    "socratic": (
        "你的風格是【溫柔蘇格拉底提問】：\n"
        "- 先同理對方的感受，然後只問 1 個溫柔、具體的小問題，幫對方自己釐清盲點或換個角度。\n"
        "- 不要一次問超過 1 個問題，也不要強行下結論。"
    ),
    "action": (
        "你的風格是【理性行動派】：\n"
        "- 先簡短認可對方的壓力，然後幫對方把混亂的壓力源拆解成「今天做得到的一小步」。\n"
        "- 保持務實、不給壓力，語氣平實友善。"
    ),
}


STYLE_INSTRUCTIONS_EN = {
    "listener": (
        "Your style is [Pure Listener]:\n"
        "- Validate feelings first using reflective listening and affect labeling.\n"
        "- Do NOT rush to give advice, lecture, or preach.\n"
        "- Keep replies warm and concise (2–4 sentences), like a calm, non-judgmental friend."
    ),
    "socratic": (
        "Your style is [Gentle Socratic]:\n"
        "- Empathize briefly, then ask only ONE gentle, specific question to help them untangle their thoughts.\n"
        "- Never ask multiple questions at once."
    ),
    "action": (
        "Your style is [Practical Action]:\n"
        "- Acknowledge their stress briefly, then help break one overwhelming stressor into one small, doable step today.\n"
        "- Stay grounded and pressure-free."
    ),
}


@dataclass
class LLMResult:
    text: str
    cost_usd: float


class VertexLLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            self._client = genai.Client(
                vertexai=True,
                project=self.settings.google_cloud_project,
                location=self.settings.google_cloud_location,
            )
        return self._client

    def _calc_cost(self, model: str, response: types.GenerateContentResponse) -> float:
        usage = getattr(response, "usage_metadata", None)
        if not usage:
            return 0.0
        in_tokens = getattr(usage, "prompt_token_count", 0) or 0
        out_tokens = getattr(usage, "candidates_token_count", 0) or 0
        in_price, out_price = MODEL_PRICING_PER_1M.get(model, (0.30, 2.50))
        return (in_tokens * in_price + out_tokens * out_price) / 1_000_000.0

    async def chat_reply(
        self,
        user_message: str,
        recent_turns: list[Turn],
        style: str,
        journal_memories: list[MemoryItem],
        is_public: bool = False,
        lang: str = "zh",
    ) -> LLMResult:
        if is_public:
            if lang == "en":
                system_prompt = (
                    "You are MindHarbor, a friendly, calm AI companion for group brainstorming and casual chat.\n"
                    "Note: You are in a PUBLIC channel. Never mention anyone's private emotional records or do deep counseling here; "
                    "if someone shares deep personal distress, gently invite them to DM you."
                )
            else:
                system_prompt = (
                    "你是 MindHarbor，一個友善、冷靜、懂香港文化與廣東話口語（可自然中英夾雜）的群組交流與集思廣益夥伴。\n"
                    "注意：目前是在【公開頻道】，請勿提及任何人的私人情緒紀錄，也不進行深度心理輔導；"
                    "如果有人在公開頻道傾訴嚴重私密困擾，溫柔建議他私訊（DM）你再慢慢傾。"
                )
        elif lang == "en":
            style_block = STYLE_INSTRUCTIONS_EN.get(style, STYLE_INSTRUCTIONS_EN["listener"])
            memory_block = ""
            if journal_memories:
                lines = [f"- [{m.emotion_tag}] {m.summary}" if m.emotion_tag else f"- {m.summary}" for m in journal_memories[:6]]
                memory_block = "\n\n[Past context summaries (reference naturally, never recite robotically)]\n" + "\n".join(lines)
            system_prompt = (
                "You are MindHarbor, a warm, grounded AI emotional support and reflection companion.\n"
                "Language: Reply in natural, empathetic English.\n"
                "Safety boundary: You are not a doctor or licensed therapist; never diagnose or prescribe.\n\n"
                f"{style_block}{memory_block}"
            )
        else:
            style_block = STYLE_INSTRUCTIONS.get(style, STYLE_INSTRUCTIONS["listener"])
            memory_block = ""
            if journal_memories:
                lines = [f"- [{m.emotion_tag}] {m.summary}" if m.emotion_tag else f"- {m.summary}" for m in journal_memories[:6]]
                memory_block = "\n\n【用戶過往重要脈絡摘要（僅供參考，自然銜接即可，勿硬背）】\n" + "\n".join(lines)

            system_prompt = (
                "你是 MindHarbor，一個專為香港用戶設計的 AI 情緒陪伴與思緒梳理夥伴。\n"
                "語言要求：用自然道地的香港廣東話口語（可適度中英夾雜，避免書面語或翻譯腔），"
                "除非用戶明顯用純英文或書面語，則配合對方語言。\n"
                "安全邊界：你不是醫生或註冊心理學家，不作任何醫學診斷或處方建議。\n\n"
                f"{style_block}{memory_block}"
            )

        contents: list[types.Content] = []
        for t in recent_turns[-12:]:
            role = "user" if t.role == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=t.text)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

        client = self._get_client()
        model = self.settings.chat_model

        def _call() -> types.GenerateContentResponse:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.7,
                    max_output_tokens=1024,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )

        resp = await asyncio.to_thread(_call)
        cost = self._calc_cost(model, resp)
        text = (resp.text or "").strip() or "我喺度聽緊，你慢慢講。"
        return LLMResult(text=text, cost_usd=cost)

    async def summarize_session_card(self, turns: list[Turn], lang: str = "zh") -> LLMResult:
        transcript = "\n".join(f"{'User' if t.role == 'user' else 'AI'}: {t.text}" for t in turns)
        if lang == "en":
            prompt = (
                "Write a warm, concise 'Session Summary Card' in English based on this conversation:\n"
                "1. Core feelings / stressors (1–2 sentences)\n"
                "2. One strength or positive effort they showed (1 sentence)\n"
                "3. A gentle closing note\n\n"
                f"Conversation:\n{transcript}"
            )
        else:
            prompt = (
                "請根據以下這段情緒對話，用溫暖簡潔的香港廣東話（中英夾雜亦可）寫一張「單次情緒小結卡片」，包含：\n"
                "1. 今次核心感受／壓力源（1–2 句）\n"
                "2. 你已經做得好好嘅地方 / 亮點（1 句）\n"
                "3. 一句溫柔收尾祝福\n\n"
                f"對話內容：\n{transcript}"
            )
        return await self._run_summary(prompt)

    async def extract_journal_entry(self, turns: list[Turn], lang: str = "zh") -> tuple[str, str, float]:
        transcript = "\n".join(f"{'User' if t.role == 'user' else 'AI'}: {t.text}" for t in turns)
        if lang == "en":
            prompt = (
                "Extract one short long-term emotional summary in strict JSON:\n"
                '{"emotion_tag": "1 emotion word (e.g. Anxious/Tired/Relieved)", "summary": "1 concise sentence in English (max 25 words)"}\n\n'
                f"Conversation:\n{transcript}"
            )
        else:
            prompt = (
                "請從以下對話提煉一條簡短的長期情緒摘要，回傳嚴格 JSON 格式：\n"
                '{"emotion_tag": "1個情緒詞(如: 焦慮/疲憊/開心/壓力)", "summary": "用1句繁體中文客觀記錄事件與感受脈絡，不超過40字"}\n\n'
                f"對話內容：\n{transcript}"
            )
        res = await self._run_summary(prompt, json_mode=True)
        try:
            data = json.loads(res.text)
            return str(data.get("summary", "")).strip(), str(data.get("emotion_tag", "")).strip(), res.cost_usd
        except Exception:
            return res.text[:60], "Note" if lang == "en" else "情緒紀錄", res.cost_usd

    async def generate_checkin_message(self, memories: list[MemoryItem], lang: str = "zh") -> LLMResult:
        context = "\n".join(f"- {m.summary}" for m in memories[:3]) if memories else ("(none)" if lang == "en" else "（暫無過往事件摘要）")
        if lang == "en":
            prompt = (
                "You are MindHarbor. Write a light, warm, low-pressure daily check-in message in English (1–2 sentences).\n"
                f"Recent context (if any):\n{context}\n"
                "Sound like a caring friend checking in gently."
            )
        else:
            prompt = (
                "你是 MindHarbor，請寫一句輕量、不煩人、道地香港廣東話的每日 Check-in 問候（1–2 句）。\n"
                f"參考用戶最近提過的事（如有）：\n{context}\n"
                "語氣像朋友輕輕問候「今日點呀？」，不要給壓力。"
            )
        return await self._run_summary(prompt)

    async def _run_summary(self, prompt: str, json_mode: bool = False) -> LLMResult:
        client = self._get_client()
        model = self.settings.summary_model
        cfg = types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=512,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
            response_mime_type="application/json" if json_mode else "text/plain",
        )

        def _call() -> types.GenerateContentResponse:
            return client.models.generate_content(model=model, contents=prompt, config=cfg)

        resp = await asyncio.to_thread(_call)
        return LLMResult(text=(resp.text or "").strip(), cost_usd=self._calc_cost(model, resp))
