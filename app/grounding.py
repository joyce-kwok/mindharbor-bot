from __future__ import annotations

GROUNDING_FLOWS: dict[str, dict] = {
    "breath": {
        "title": "🌬️ 4-7-8 呼吸法（零壓力放鬆）",
        "steps": [
            "第 1 步：搵個舒服嘅姿勢坐好或者挨住，放低膊頭。\n準備好就按「下一步」。",
            "第 2 步：**用鼻慢慢吸氣 4 秒**（心入面數：1… 2… 3… 4…）。\n吸完按「下一步」。",
            "第 3 步：**輕輕閉氣 7 秒**（唔使太用力，1… 2… 3… 4… 5… 6… 7…）。\n數完按「下一步」。",
            "第 4 步：**用口慢慢呼氣 8 秒**，好似吹熄蠟燭咁慢慢吐氣。\n吐完按「完成 / 再做一輪」。",
        ],
    },
    "54321": {
        "title": "🌿 5-4-3-2-1 感官著陸練習（幫個腦返嚟當下）",
        "steps": [
            "第 1 步（視覺）：望吓身邊，喺心入面搵出 **5 樣你見到嘅嘢**（例如：盞燈、隻杯、條線…）。\n搵到就按「下一步」。",
            "第 2 步（觸覺）：感受吓 **4 樣你摸到／感覺到嘅嘢**（例如：衫嘅質感、張凳、腳板踩住地下…）。\n感覺完按「下一步」。",
            "第 3 步（聽覺）：停低聽吓 **3 樣你聽到嘅聲音**（例如：冷氣聲、車聲、自己呼吸聲…）。\n聽到就按「下一步」。",
            "第 4 步（嗅覺）：留意吓 **2 樣你聞到嘅氣味**（如果聞唔到，可以諗兩隻你鍾意嘅味）。\n完成按「下一步」。",
            "第 5 步（味覺）：感受 **1 樣口入面嘅味道**（或者飲一啖水）。\n做得好好，你已經返返嚟呢一刻。",
        ],
    },
}


GROUNDING_FLOWS_EN: dict[str, dict] = {
    "breath": {
        "title": "🌬️ 4-7-8 Breathing (Zero-Pressure Reset)",
        "steps": [
            "Step 1: Find a comfortable seat, drop your shoulders, and unclench your jaw.\nTap Next when ready.",
            "Step 2: **Inhale slowly through your nose for 4 seconds** (1… 2… 3… 4…).\nTap Next.",
            "Step 3: **Gently hold your breath for 7 seconds** (1… 2… 3… 4… 5… 6… 7…).\nTap Next.",
            "Step 4: **Exhale slowly through your mouth for 8 seconds**, like blowing out a candle.\nYou can repeat or finish below.",
        ],
    },
    "54321": {
        "title": "🌿 5-4-3-2-1 Grounding Exercise",
        "steps": [
            "Step 1 (Sight): Look around and quietly name **5 things you can see**.\nTap Next when ready.",
            "Step 2 (Touch): Notice **4 things you can physically feel** (fabric, chair, feet on the floor).\nTap Next.",
            "Step 3 (Sound): Pause and listen for **3 distinct sounds** around you.\nTap Next.",
            "Step 4 (Smell): Notice **2 scents** in the air (or think of two favorite smells).\nTap Next.",
            "Step 5 (Taste): Notice **1 taste** in your mouth (or take a slow sip of water).\nWell done — you're back in the present moment.",
        ],
    },
}


def get_grounding_step(flow: str, step_idx: int, lang: str = "zh") -> tuple[str, bool]:
    """Return (formatted_text, is_last_step)."""
    flows = GROUNDING_FLOWS_EN if lang == "en" else GROUNDING_FLOWS
    data = flows[flow]
    steps = data["steps"]
    idx = max(0, min(step_idx, len(steps) - 1))
    is_last = idx == len(steps) - 1
    text = f"**{data['title']}**\n\n{steps[idx]}"
    return text, is_last
