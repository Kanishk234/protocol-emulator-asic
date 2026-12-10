import pytest

from official_timing_audit import validate_engine_version


@pytest.mark.parametrize('version', ['3.1.0.dev8', '3.1.0rc1'])
def test_audit_engine_must_match_official_artifact(version):
    config = {'meta': {'librelane_version': version}}
    pdk = {'FLOW_VERSION': version}
    assert validate_engine_version(config, pdk, version) == version


def test_rejects_an_audit_engine_different_from_official_artifact():
    config = {'meta': {'librelane_version': '3.1.0rc1'}}
    pdk = {'FLOW_VERSION': '3.1.0rc1'}
    with pytest.raises(ValueError, match='Audit LibreLane version'):
        validate_engine_version(config, pdk, '3.1.0.dev8')


def test_rejects_official_config_version_mismatch():
    config = {'meta': {'librelane_version': '3.1.0.dev8'}}
    pdk = {'FLOW_VERSION': '3.1.0rc1'}
    with pytest.raises(ValueError, match='STA config'):
        validate_engine_version(config, pdk, '3.1.0rc1')


def test_rejects_missing_official_flow_version():
    with pytest.raises(ValueError, match='missing its flow version'):
        validate_engine_version({'meta': {}}, {}, '3.1.0rc1')
