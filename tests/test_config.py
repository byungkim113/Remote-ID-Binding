import pytest

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, config_hash, sim_config_from_dict


def test_hash_is_stable_and_sensitive():
    assert config_hash(SimConfig()) == config_hash(SimConfig())
    assert config_hash(SimConfig()) != config_hash(SimConfig(rho_los=0.5))


def test_from_dict_rejects_unknown_keys():
    with pytest.raises(ValueError, match="unknown SimConfig keys"):
        sim_config_from_dict({"rho": 0.5})
    with pytest.raises(ValueError, match="unknown AttackConfig keys"):
        attack_config_from_dict({"separation": 3})


def test_replace_returns_new_config():
    a = AttackConfig(kind="follower")
    assert a.replace(sep_m=5.0).sep_m == 5.0 and a.sep_m == 0.0


def test_map_detectors_are_off_by_default():
    assert SimConfig().map_n_train == 0
    assert SimConfig().map_res_m < SimConfig().localizer_res_m
