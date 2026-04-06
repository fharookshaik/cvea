from __future__ import annotations

import tempfile
from pathlib import Path

from cvea.config import Config, load_config


def test_default_config():
    config = Config()

    assert config.testing.enabled is False
    assert config.testing.docker.timeout == 300
    assert config.testing.docker.memory_limit == "2g"
    assert config.llm.model == "gpt-4o"
    assert config.llm.provider == ""


def test_load_config_from_yaml():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("""
testing:
  enabled: true
  docker:
    timeout: 600
    memory_limit: 4g

llm:
  provider: openrouter
  model: openrouter/free
""")
        config_path = Path(f.name)

    try:
        config = load_config(config_path)

        assert config.testing.enabled is True
        assert config.testing.docker.timeout == 600
        assert config.testing.docker.memory_limit == "4g"
        assert config.llm.provider == "openrouter"
        assert config.llm.model == "openrouter/free"
    finally:
        config_path.unlink()


def test_load_config_nonexistent():
    config = load_config(Path("/nonexistent/path.yaml"))

    assert config.testing.enabled is False
    assert config.llm.model == "gpt-4o"


def test_llm_config_defaults():
    from cvea.config import LLMConfig as ConfigModel

    cfg = ConfigModel()

    assert cfg.model == "gpt-4o"
    assert cfg.provider == ""
    assert cfg.temperature == 0.0


def test_llm_config_with_values():
    from cvea.config import LLMConfig as ConfigModel

    cfg = ConfigModel(
        provider="openrouter",
        model="minimax/m2.5",
        temperature=0.5,
    )

    assert cfg.provider == "openrouter"
    assert cfg.model == "minimax/m2.5"
    assert cfg.temperature == 0.5
