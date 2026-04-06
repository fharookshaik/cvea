from __future__ import annotations

import time

from litellm import acompletion, completion
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel

from cvea.config import LLMConfig

console = Console()


class LLMProvider:
    def __init__(self, config: LLMConfig):
        self.config = config
        self._call_count = 0

    async def generate(self, prompt: str, system_prompt: str = "") -> str:
        self._call_count += 1
        call_id = self._call_count

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        model = self.config.model
        if self.config.provider and not model.startswith(f"{self.config.provider}/"):
            model = f"{self.config.provider}/{model}"

        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": self.config.temperature,
            "stream": True,
        }

        if self.config.base_url:
            kwargs["api_base"] = self.config.base_url
        if self.config.api_key:
            kwargs["api_key"] = self.config.api_key

        console.print(f"\n[bold cyan]LLM Call #{call_id}[/bold cyan] [dim]model={model}[/dim]")

        start = time.time()
        full_response = ""
        full_reasoning = ""

        response_panel = Panel(
            Markdown(""),
            title="[cyan]Response[/cyan]",
            border_style="cyan",
            padding=(1, 2),
        )

        with Live(response_panel, console=console, refresh_per_second=10) as live:
            try:
                stream = await acompletion(**kwargs)
                async for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta

                    if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                        full_reasoning += delta.reasoning_content
                        reasoning_panel = Panel(
                            full_reasoning,
                            title="[yellow]Thinking[/yellow]",
                            border_style="yellow",
                            padding=(1, 2),
                        )
                        live.update(reasoning_panel)

                    if delta.content:
                        full_response += delta.content
                        response_panel = Panel(
                            Markdown(full_response),
                            title="[cyan]Response[/cyan]",
                            border_style="cyan",
                            padding=(1, 2),
                        )
                        live.update(response_panel)
            except Exception as e:
                console.print(f"[red]LLM Error: {e}[/red]")
                return ""

        elapsed = time.time() - start

        console.print()
        if full_reasoning:
            console.print(
                Panel(
                    full_reasoning,
                    title="[bold yellow]Thinking Process[/bold yellow]",
                    border_style="yellow",
                )
            )
        console.print(
            Panel(
                Markdown(full_response) if full_response else "*empty response*",
                title=f"[bold cyan]LLM Response #{call_id}[/bold cyan]",
                subtitle=f"[dim]{elapsed:.1f}s • {len(full_response)} chars[/dim]",
                border_style="cyan",
                padding=(1, 2),
            )
        )

        return full_response

    def generate_sync(self, prompt: str, system_prompt: str = "") -> str:
        self._call_count += 1
        call_id = self._call_count

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        model = self.config.model
        if self.config.provider and not model.startswith(f"{self.config.provider}/"):
            model = f"{self.config.provider}/{model}"

        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": self.config.temperature,
            "stream": True,
        }

        if self.config.base_url:
            kwargs["api_base"] = self.config.base_url
        if self.config.api_key:
            kwargs["api_key"] = self.config.api_key

        console.print(
            f"\n[bold cyan]LLM Call #{call_id}[/bold cyan] "
            f"[dim]model={model}[/dim] [yellow](sync)[/yellow]"
        )

        start = time.time()
        full_response = ""
        full_reasoning = ""

        thinking_panel = Panel(
            "Waiting for thinking...",
            title="[yellow]Thinking[/yellow]",
            border_style="yellow",
            padding=(1, 2),
        )

        with Live(thinking_panel, console=console, refresh_per_second=10) as live:
            try:
                stream = completion(**kwargs)
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta

                    if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                        full_reasoning += delta.reasoning_content
                        thinking_panel = Panel(
                            full_reasoning,
                            title="[yellow]Thinking[/yellow]",
                            border_style="yellow",
                            padding=(1, 2),
                        )
                        live.update(thinking_panel)

                    if delta.content:
                        full_response += delta.content
                        response_panel = Panel(
                            Markdown(full_response),
                            title="[cyan]Response (streaming)[/cyan]",
                            border_style="cyan",
                            padding=(1, 2),
                        )
                        live.update(response_panel)
            except Exception as e:
                console.print(f"[red]LLM Error: {e}[/red]")
                return ""

        elapsed = time.time() - start

        console.print()
        if full_reasoning:
            console.print(
                Panel(
                    full_reasoning,
                    title="[bold yellow]Thinking Process[/bold yellow]",
                    border_style="yellow",
                )
            )
        console.print(
            Panel(
                Markdown(full_response) if full_response else "*empty response*",
                title=f"[bold cyan]LLM Response #{call_id}[/bold cyan]",
                subtitle=f"[dim]{elapsed:.1f}s • {len(full_response)} chars[/dim]",
                border_style="cyan",
                padding=(1, 2),
            )
        )

        return full_response
