from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class DockerConfig(BaseModel):
    timeout: int = 300
    memory_limit: str = "2g"
    cpu_limit: int = 2
    network: bool = True
    cleanup: bool = True


class TestingConfig(BaseModel):
    enabled: bool = False
    docker: DockerConfig = Field(default_factory=DockerConfig)
    test_command: str = "auto"
    baseline: bool = True
    max_fix_attempts: int = 3
    sandbox_output_dir: str = ""


def _get_default_sandbox_dir() -> str:
    home = Path.home()
    return str(home / "Documents" / "cvea" / "sandbox_exports")


class LLMConfig(BaseModel):
    provider: str = ""
    model: str = "gpt-4o"
    base_url: str | None = os.getenv("OPENROUTER_BASE_URL") or None
    api_key: str | None = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY") or None
    temperature: float = 0.0


class Config(BaseModel):
    testing: TestingConfig = Field(default_factory=TestingConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    output_format: str = "terminal"
    enable_testing: bool = False


def load_config(path: str | Path | None = None) -> Config:
    if path is None:
        path = Path(".cvea.yaml")
    else:
        path = Path(path)

    if path.exists():
        data = yaml.safe_load(path.read_text())
        if data:
            return Config(**data)
    return Config()
