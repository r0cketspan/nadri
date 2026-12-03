"""`/ws` — 접속 검사, 메시지 읽고 쓰기, 통화 하나만 유지하기."""

import asyncio
import json
import logging
from dataclasses import dataclass, field

from fastapi import APIRouter, WebSocket

from nadri.core.config import Settings
from nadri.voice.session import CallSession, Models
from nadri.voice.vad import FRAME_BYTES

log = logging.getLogger(__name__)
router = APIRouter()

MAX_JSON_BYTES = 4096
# 옛 접속에 마지막 메시지를 보낼 때 기다리는 최대 시간(초). 멈춘 브라우저가 새 접속을 막지 않게 한다
FAREWELL_TIMEOUT_S = 1.0


@dataclass
class VoiceState:
    """서버 하나가 나눠 쓰는 것."""

    settings: Settings
    models: Models
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    current: "Connection | None" = None


class Connection:
    """브라우저 접속 하나."""

    def __init__(self, ws: WebSocket, state: VoiceState) -> None:
        """
        Args:
            ws: 받아들인 WebSocket
            state: 서버 공용 상태
        """
        self._ws = ws
        self._state = state
        self._out: asyncio.Queue[dict | bytes] = asyncio.Queue()
        self._work: asyncio.Task[None] | None = None
        self._replaced = False
        self.done = asyncio.Event()  # 통화 정리가 끝남

    def replace(self) -> None:
        """새 접속이 왔으므로 이 접속을 끝낸다."""
        self._replaced = True
        if self._work is not None:
            self._work.cancel()

    async def run(self) -> None:
        """통화가 끝나거나 새 접속에 밀려날 때까지 돈다."""
        # 1) 자리를 먼저 차지하고 옛 접속을 끝낸다
        prev, self._state.current = self._state.current, self
        self._work = asyncio.create_task(self._serve(prev))
        if prev is not None:
            prev.replace()
        try:
            await asyncio.wait([self._work])
            if not self._work.cancelled() and (error := self._work.exception()):
                log.error("통화 오류", exc_info=error)
            # 2) 밀려났으면 이유를 알리고 닫는다
            if self._replaced:
                await self._farewell()
        finally:
            self._work.cancel()
            if self._state.current is self:
                self._state.current = None
            # 3) 앞 통화를 기다리다 밀려났어도, 앞 통화가 정리된 뒤에야 다음 접속을 들인다
            if prev is not None:
                await prev.done.wait()
            self.done.set()

    async def _farewell(self) -> None:
        """다른 창에서 접속했음을 알리고 닫는다. 이미 끊겼으면 그냥 넘어간다."""
        try:
            async with asyncio.timeout(FAREWELL_TIMEOUT_S):
                await self._ws.send_json({"type": "end", "reason": "replaced"})
                await self._ws.close()
        except Exception as e:
            log.info("옛 접속이 이미 끊김: %s", type(e).__name__)

    async def _serve(self, prev: "Connection | None") -> None:
        """모델과 옛 통화를 기다린 뒤 통화를 시작한다."""
        # 1) 모델이 준비될 때까지 안내한다
        if not self._state.ready.is_set():
            await self._ws.send_json({"type": "loading"})
            await self._state.ready.wait()
        # 2) 옛 통화의 정리가 끝난 뒤 새 통화를 받는다
        if prev is not None:
            await prev.done.wait()
        # 3) 읽기와 쓰기를 함께 돌린다. 읽기가 끝나면 통화 끝
        models = self._state.models
        session = CallSession(models, self._state.settings, self._out.put_nowait)
        self._out.put_nowait({"type": "ready", "sample_rate": models.tts.sample_rate})
        writer = asyncio.create_task(self._write())
        try:
            await self._read(session)
        finally:
            writer.cancel()
            await session.close()

    async def _write(self) -> None:
        """쌓인 것을 순서대로 보낸다. 끊기면 멈춘다(읽기 쪽이 통화를 끝낸다)."""
        try:
            while True:
                item = await self._out.get()
                if isinstance(item, bytes):
                    await self._ws.send_bytes(item)
                else:
                    await self._ws.send_json(item)
        except Exception as e:
            log.info("보내기 멈춤: %s", type(e).__name__)

    async def _read(self, session: CallSession) -> None:
        """끊기거나 `stop`이 올 때까지 받는다. 크기나 모양이 다른 것은 버린다."""
        while (msg := await self._ws.receive())["type"] == "websocket.receive":
            # 1) 소리
            if (pcm := msg.get("bytes")) is not None:
                if len(pcm) == FRAME_BYTES:
                    session.on_audio(pcm)
                continue
            # 2) JSON
            text = msg.get("text") or ""
            if len(text.encode()) > MAX_JSON_BYTES:
                continue
            try:
                data = json.loads(text)
            except (ValueError, RecursionError):
                continue
            if not isinstance(data, dict):
                continue
            if data.get("type") == "stop":
                await self._ws.close()
                return
            session.on_message(data)


@router.websocket("/ws")
async def voice_ws(ws: WebSocket) -> None:
    """화면 주소를 확인하고 통화를 연다."""
    state: VoiceState = ws.app.state.voice
    # 다른 사이트가 이 서버에 접속하지 못하게 막는다. 받기 전에 닫으면 403이 된다
    allowed = [o.strip() for o in state.settings.allowed_origins.split(",")]
    if ws.headers.get("origin") not in allowed:
        await ws.close()
        return
    await ws.accept()
    await Connection(ws, state).run()
