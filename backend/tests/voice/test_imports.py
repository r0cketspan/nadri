"""음성 패키지 없이 import 되는지 (v01 U13)."""

import subprocess
import sys

# 무거운 패키지를 import하면 바로 실패하게 막고 모듈을 모두 불러온다
CODE = """
import sys
for name in ("torch", "transformers", "supertonic", "onnxruntime", "silero_vad"):
    sys.modules[name] = None
import nadri.voice.check, nadri.voice.main, nadri.cli
"""


def test_import_without_voice_packages():
    """U13: torch 등이 없어도 import 성공."""
    subprocess.run([sys.executable, "-c", CODE], check=True)
