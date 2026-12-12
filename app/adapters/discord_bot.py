from __future__ import annotations

import discord

from app.core import CoreResponse, MindHarborCore
from app.grounding import get_grounding_step


class ConsentView(discord.ui.View):
    def __init__(self, core: MindHarborCore, uid: str) -> None:
        super().__init__(timeout=300)
        self.core = core
        self.uid = uid

    @discord.ui.button(label="✅ 我明白並開始使用", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_accept_consent("discord", self.uid)
        await interaction.response.edit_message(content=resp.text, view=None)


class ModeView(discord.ui.View):
    def __init__(self, core: MindHarborCore, uid: str) -> None:
        super().__init__(timeout=180)
        self.core = core
        self.uid = uid

    @discord.ui.button(label="🔥 /vent 焚化", style=discord.ButtonStyle.danger)
    async def vent(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_mode("discord", self.uid, "vent")
        await interaction.response.edit_message(content=resp.text, view=None)

    @discord.ui.button(label="📝 /session 單次小結", style=discord.ButtonStyle.primary)
    async def session(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_mode("discord", self.uid, "session")
        await interaction.response.edit_message(content=resp.text, view=None)

    @discord.ui.button(label="📓 /journal 長期記憶", style=discord.ButtonStyle.secondary)
    async def journal(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_mode("discord", self.uid, "journal")
        await interaction.response.edit_message(content=resp.text, view=None)


class StyleView(discord.ui.View):
    def __init__(self, core: MindHarborCore, uid: str) -> None:
        super().__init__(timeout=180)
        self.core = core
        self.uid = uid

    @discord.ui.button(label="🫂 純粹傾聽", style=discord.ButtonStyle.primary)
    async def listener(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_style("discord", self.uid, "listener")
        await interaction.response.edit_message(content=resp.text, view=None)

    @discord.ui.button(label="🧭 蘇格拉底提問", style=discord.ButtonStyle.secondary)
    async def socratic(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_style("discord", self.uid, "socratic")
        await interaction.response.edit_message(content=resp.text, view=None)

    @discord.ui.button(label="🛠️ 理性行動派", style=discord.ButtonStyle.secondary)
    async def action(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_style("discord", self.uid, "action")
        await interaction.response.edit_message(content=resp.text, view=None)


class LangView(discord.ui.View):
    def __init__(self, core: MindHarborCore, uid: str) -> None:
        super().__init__(timeout=180)
        self.core = core
        self.uid = uid

    @discord.ui.button(label="🇭🇰 香港廣東話 / 中文", style=discord.ButtonStyle.primary)
    async def zh(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_lang("discord", self.uid, "zh")
        await interaction.response.edit_message(content=resp.text, view=None)

    @discord.ui.button(label="🇬🇧 English", style=discord.ButtonStyle.secondary)
    async def en(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        resp = await self.core.handle_set_lang("discord", self.uid, "en")
        await interaction.response.edit_message(content=resp.text, view=None)


class GroundingMenuView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=300)

    @discord.ui.button(label="🌬️ 4-7-8 呼吸法", style=discord.ButtonStyle.primary)
    async def breath(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        text, is_last = get_grounding_step("breath", 0)
        await interaction.response.edit_message(content=text, view=GroundingStepView("breath", 0, is_last))

    @discord.ui.button(label="🌿 5-4-3-2-1 感官著陸", style=discord.ButtonStyle.success)
    async def sense(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        text, is_last = get_grounding_step("54321", 0)
        await interaction.response.edit_message(content=text, view=GroundingStepView("54321", 0, is_last))


class GroundingStepView(discord.ui.View):
    def __init__(self, flow: str, step_idx: int, is_last: bool) -> None:
        super().__init__(timeout=300)
        self.flow = flow
        self.step_idx = step_idx
        if is_last:
            btn_repeat = discord.ui.Button(label="🔄 再做一輪", style=discord.ButtonStyle.secondary)
            btn_done = discord.ui.Button(label="✅ 完成", style=discord.ButtonStyle.success)
            btn_repeat.callback = self._repeat
            btn_done.callback = self._done
            self.add_item(btn_repeat)
            self.add_item(btn_done)
        else:
            btn_next = discord.ui.Button(label="下一步 ➡️", style=discord.ButtonStyle.primary)
            btn_next.callback = self._next
            self.add_item(btn_next)

    async def _next(self, interaction: discord.Interaction) -> None:
        nxt = self.step_idx + 1
        text, is_last = get_grounding_step(self.flow, nxt)
        await interaction.response.edit_message(content=text, view=GroundingStepView(self.flow, nxt, is_last))

    async def _repeat(self, interaction: discord.Interaction) -> None:
        text, is_last = get_grounding_step(self.flow, 0)
        await interaction.response.edit_message(content=text, view=GroundingStepView(self.flow, 0, is_last))

    async def _done(self, interaction: discord.Interaction) -> None:
        await interaction.response.edit_message(content="🫂 做得好好，隨時想再傾或者再做練習都得。", view=None)


class MemoryDeleteView(discord.ui.View):
    def __init__(self, core: MindHarborCore, uid: str, resp: CoreResponse) -> None:
        super().__init__(timeout=180)
        self.core = core
        self.uid = uid
        for m in (resp.memories or [])[:4]:
            btn = discord.ui.Button(label=f"🗑️ 刪 #{m.id}", style=discord.ButtonStyle.secondary)
            btn.callback = self._make_delete_cb(m.id)
            self.add_item(btn)
        btn_all = discord.ui.Button(label="🧹 全部清空", style=discord.ButtonStyle.danger)
        btn_all.callback = self._forget_all
        self.add_item(btn_all)

    def _make_delete_cb(self, mem_id: int):
        async def _cb(interaction: discord.Interaction) -> None:
            r = await self.core.handle_delete_memory_item("discord", self.uid, mem_id)
            await interaction.response.send_message(r.text, ephemeral=True)
        return _cb

    async def _forget_all(self, interaction: discord.Interaction) -> None:
        r = await self.core.handle_forget("discord", self.uid)
        await interaction.response.edit_message(content=r.text, view=None)


class MindHarborDiscordClient(discord.Client):
    def __init__(self, core: MindHarborCore) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.core = core

    def _view_for(self, resp: CoreResponse, uid: str) -> discord.ui.View | None:
        if resp.action == "consent":
            return ConsentView(self.core, uid)
        if resp.action == "mode_menu":
            return ModeView(self.core, uid)
        if resp.action == "style_menu":
            return StyleView(self.core, uid)
        if resp.action == "lang_menu":
            return LangView(self.core, uid)
        if resp.action == "memory_menu":
            return MemoryDeleteView(self.core, uid, resp)
        return None

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return

        is_dm = isinstance(message.channel, discord.DMChannel)
        if not is_dm and not (self.user and self.user in message.mentions):
            return

        content = message.content
        if self.user:
            content = content.replace(f"<@{self.user.id}>", "").replace(f"<@!{self.user.id}>", "").strip()

        uid = str(message.author.id)
        if content.startswith("/") or content.startswith("!"):
            parts = content[1:].split(maxsplit=1)
            cmd = parts[0].lower() if parts else ""
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd == "start":
                resp = await self.core.handle_start("discord", uid, arg)
            elif cmd in {"vent", "session", "journal"}:
                resp = await self.core.handle_set_mode("discord", uid, cmd)
            elif cmd == "mode":
                resp = await self.core.handle_set_mode("discord", uid, arg.lower())
            elif cmd == "style":
                resp = await self.core.handle_set_style("discord", uid, arg.lower())
            elif cmd == "lang":
                resp = await self.core.handle_set_lang("discord", uid, arg.lower())
            elif cmd == "ground":
                await message.reply("🫶 **情緒急救箱（免打字、免費）**\n揀一個你想做嘅練習：", view=GroundingMenuView())
                return
            elif cmd == "burn":
                resp = await self.core.handle_burn("discord", uid)
            elif cmd == "end":
                resp = await self.core.handle_end_session("discord", uid)
            elif cmd == "memory":
                if not is_dm:
                    await message.reply("🔒 為保護隱私，請私訊（DM）我使用 `/memory`。")
                    return
                resp = await self.core.handle_memory_view("discord", uid)
            elif cmd == "forget":
                resp = await self.core.handle_forget("discord", uid)
            elif cmd == "link":
                if not is_dm:
                    await message.reply("🔒 請私訊（DM）我使用 `/link`。")
                    return
                resp = await self.core.handle_link("discord", uid, arg)
            elif cmd == "checkin":
                resp = await self.core.handle_checkin("discord", uid, arg)
            elif cmd == "usage":
                resp = await self.core.handle_usage("discord", uid)
            elif cmd == "geninvites":
                resp = await self.core.handle_geninvites("discord", uid, arg)
            else:
                resp = None

            if resp is not None:
                view = self._view_for(resp, uid)
                if view is not None:
                    await message.reply(resp.text, view=view)
                else:
                    await message.reply(resp.text)
                return

        scope = "dm" if is_dm else f"dc_chan_{message.channel.id}"
        resp = await self.core.handle_chat("discord", uid, content, is_public=not is_dm, channel_scope=scope)
        view = self._view_for(resp, uid)
        if view is not None:
            await message.reply(resp.text, view=view)
        else:
            await message.reply(resp.text)
