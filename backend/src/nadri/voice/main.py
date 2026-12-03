"""음성 서버 — 모델을 올리고 화면과 `/ws`를 연다."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles

from nadri.core.config import Settings, get_settings
from nadri.voice.session import Models
from nadri.voice.stt.nemotron import NemotronStt
from nadri.voice.tts.supertonic import SupertonicTts
from nadri.voice.vad import SileroVad
from nadri.voice.ws import VoiceState, router

log = logging.getLogger(__name__)

# 이미지 빌드 때 만든 화면 파일
WEB_DIR = Path("/app/web")
# 메시지 하나의 최대 크기. 소리(1024)·JSON(4096)보다 넉넉하게 두고, 그보다 크면 연결을 끊는다
WS_MAX_BYTES = 65536


async def load_models(state: VoiceState) -> None:
    """모델을 올리고 준비됐음을 알린다. 실패하면 프로세스를 끝낸다(켜져 있어도 쓸 수 없으므로)."""
    try:
        await asyncio.to_thread(state.models.load)
    except Exception:
        log.exception("모델 준비 실패")
        os._exit(1)
    state.ready.set()
    log.info("모델 준비 완료")


def build_app(settings: Settings | None = None, models: Models | None = None) -> FastAPI:
    """
    FastAPI 앱을 만든다.

    Args:
        settings: 설정(기본은 환경변수)
        models: 모델(기본은 실제 모델, 테스트는 가짜)

    Returns:
        앱. 켜지면 모델을 뒤에서 올리기 시작한다
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = settings or get_settings()
    models = models or Models(NemotronStt(settings), SupertonicTts(settings), SileroVad())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """켜질 때 모델을 올리기 시작한다."""
        task = asyncio.create_task(load_models(app.state.voice))
        yield
        task.cancel()

    # 쓰지 않는 API 문서 화면은 끈다
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.voice = VoiceState(settings, models)
    app.include_router(router)

    @app.get("/health")
    async def health() -> Response:
        """모델이 준비되면 200, 그 전에는 503."""
        return Response(status_code=200 if app.state.voice.ready.is_set() else 503)

    # 화면 파일은 컨테이너에만 있다(테스트에는 없음)
    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True))
    return app


def main() -> None:
    """uvicorn으로 0.0.0.0:8080에서 서비스한다(호스트에는 127.0.0.1만 연다)."""
    import uvicorn

    uvicorn.run(build_app(), host="0.0.0.0", port=8080, ws_max_size=WS_MAX_BYTES)
