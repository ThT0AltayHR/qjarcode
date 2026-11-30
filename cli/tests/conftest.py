import os
import sys
from pathlib import Path

import pytest

# never send loopback traffic (mock backend) through an HTTP proxy
for _k in ("no_proxy", "NO_PROXY"):
    _v = os.environ.get(_k, "")
    os.environ[_k] = ",".join(x for x in (_v, "127.0.0.1", "localhost") if x)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SRC = HERE.parent / "src"
if SRC.exists() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture(autouse=True)
def qjc_home(tmp_path, monkeypatch):
    h = tmp_path / "qjhome"
    out = tmp_path / "models_out"
    h.mkdir()
    out.mkdir()
    monkeypatch.setenv("QJARCODE_HOME", str(h))
    monkeypatch.setenv("QJARCODE_MODEL_OUT", str(out))
    monkeypatch.setenv("QJARCODE_SKIP_UPDATE_CHECK", "1")
    monkeypatch.delenv("QJARCODE_TOKEN", raising=False)
    monkeypatch.delenv("QJARCODE_API", raising=False)
    import qjarcode.i18n as i18n

    i18n.set_lang("tr")
    return h


@pytest.fixture
def mock():
    from mock_server import MockServer

    srv = MockServer().start()
    os.environ["QJARCODE_API"] = srv.base
    yield srv
    os.environ.pop("QJARCODE_API", None)
    srv.stop()
