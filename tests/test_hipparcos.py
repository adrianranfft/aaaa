"""Offline regression tests for DDDD catalogue access."""
from unittest.mock import Mock

import numpy as np
import pytest

from aaaa_common import stars

pytest.importorskip("astropy")


@pytest.fixture
def vizier(monkeypatch):
    module = pytest.importorskip("astroquery.vizier")
    factory = Mock()
    monkeypatch.setattr(module, "Vizier", factory)
    monkeypatch.setattr(stars, "_HIP_ROWS", 5)
    return factory


def test_mirror_and_offline_fields(vizier, tmp_path, monkeypatch):
    from requests.exceptions import HTTPError

    query = vizier.return_value.get_catalogs
    query.side_effect = [HTTPError("404"), [{
        "_RAJ2000": [359, 1, 180, 90, 45], "_DEJ2000": [0, 0, 89, 0, 0],
        "Vmag": np.ma.array([6, 7.5, 8, 3, 5], mask=[0, 0, 0, 1, 0]),
    }]]
    assert stars.query_hipparcos(0, 0, 2, cache_dir=tmp_path)[0].tolist() == [359]
    primary, mirror = vizier.call_args_list
    assert mirror.kwargs == dict(primary.kwargs, vizier_server="vizier.cfa.harvard.edu")
    assert query.call_args_list[0] == query.call_args_list[1]
    monkeypatch.setattr(stars, "_download_hipparcos", Mock(side_effect=AssertionError))
    assert stars.query_hipparcos(0, 89, 3, 9, tmp_path)[0].tolist() == [180]
    assert stars.query_hipparcos(90, 0, 1, 9, tmp_path)[0].size == 0


def test_both_fail(vizier, tmp_path):
    from requests.exceptions import Timeout

    query = vizier.return_value.get_catalogs
    query.side_effect = Timeout()
    with pytest.raises(Timeout):
        stars.query_hipparcos(10, 20, 30, cache_dir=tmp_path)
    assert query.call_count == 2
    assert not list(tmp_path.iterdir())
    stars.save_catalog_csv(tmp_path / "hip_10.0_20.0_30_7.5.csv", [11], [22], [6])
    assert stars.query_hipparcos(10, 20, 30, cache_dir=tmp_path)[0].tolist() == [11]


@pytest.mark.parametrize("tables", [[], [{"_RAJ2000": [1], "_DEJ2000": [2], "Vmag": [3]}]])
def test_incomplete_download(vizier, tmp_path, tables):
    vizier.return_value.get_catalogs.return_value = tables
    with pytest.raises(ValueError):
        stars.query_hipparcos(10, 20, 30, cache_dir=tmp_path)
    assert not list(tmp_path.iterdir())
