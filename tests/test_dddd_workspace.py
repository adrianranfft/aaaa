from pathlib import Path
from unittest.mock import Mock

import pytest

from aaaa_common import siril_adapter as adapter


@pytest.mark.parametrize("keep", [True, False])
@pytest.mark.parametrize("error", [None, RuntimeError, adapter.Cancelled])
def test_workspace(tmp_path, keep, error):
    old = tmp_path / "old.fit"
    old.write_bytes(b"old")
    siril = Mock()
    siril.get_siril_wd.return_value = str(tmp_path)
    log = Mock()
    runner = adapter.SirilRunner(siril, log)
    failure = error() if error else None
    try:
        with adapter.profile_workspace(runner, tmp_path, keep) as work:
            frame = Path(work) / "test.fit"
            frame.write_bytes(b"frame")
            if error is adapter.Cancelled:
                runner.cancel.set()
            if failure:
                raise failure
    except Exception as exc:
        assert exc is failure
    else:
        assert not error
    siril.cmd.assert_called_once_with(*adapter.C.cd(str(tmp_path)))
    assert frame.exists() == keep
    assert Path(work).exists() == keep
    assert old.read_bytes() == b"old"
    if keep:
        assert work in log.call_args.args[0]


def test_cleanup_failure_preserves_error(tmp_path, monkeypatch):
    runner = adapter.SirilRunner(Mock(), Mock())
    runner.siril.get_siril_wd.return_value = str(tmp_path)
    monkeypatch.setattr(adapter.shutil, "rmtree", Mock(side_effect=PermissionError("locked")))
    with pytest.raises(RuntimeError, match="measurement"):
        with adapter.profile_workspace(runner, tmp_path) as work:
            raise RuntimeError("measurement")
    assert work in runner.log.call_args.args[0]
    assert "locked" in runner.log.call_args.args[0]
