"""CLI interface for Prompt Agent."""

import asyncio
import json
import sys
import uuid
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from prompt_agent.config import settings
from prompt_agent.logging_config import setup_logging
from prompt_agent.models.config import OptimizationConfig
from prompt_agent.models.prompt import Variable

app = typer.Typer(
    name="promptagent",
    help="Multi-agent prompt engineering and optimization system",
    add_completion=False,
)

console = Console()


@app.callback()
def main_callback():
    """Initialize logging on startup."""
    setup_logging()


@app.command()
def create(
    purpose: Optional[str] = typer.Option(
        None,
        "--purpose",
        "-p",
        help="Free-form description of prompt intent (for generation)",
    ),
    prompt_file: Optional[Path] = typer.Option(
        None,
        "--prompt",
        help="Path to existing prompt draft to improve",
        exists=True,
    ),
    variables: Optional[str] = typer.Option(
        None,
        "--variables",
        "-v",
        help="Comma-separated variables (name:type,name:type)",
    ),
    known_problems: Optional[str] = typer.Option(
        None,
        "--known-problems",
        "-k",
        help="Semicolon-separated list of known problems to address",
    ),
    config_file: Optional[Path] = typer.Option(
        None,
        "--config",
        "-c",
        help="JSON config file with all inputs",
        exists=True,
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        "-m",
        help="OpenRouter model for running the prompt",
    ),
    max_iterations: int = typer.Option(
        5,
        "--max-iterations",
        "-i",
        help="Maximum optimization iterations",
        min=1,
        max=20,
    ),
    output_file: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file for final prompt (stdout if not provided)",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        help="Show detailed orchestrator reasoning",
    ),
) -> None:
    """Generate and optimize a prompt."""
    try:
        # Load configuration
        if config_file:
            config = _load_config_file(config_file)
        else:
            config = _build_config_from_args(
                purpose=purpose,
                prompt_file=prompt_file,
                variables=variables,
                known_problems=known_problems,
                model=model,
                max_iterations=max_iterations,
            )

        # Run optimization
        console.print("\n[bold green]Prompt Agent - Optimization Starting[/bold green]\n")
        
        result = asyncio.run(_run_optimization(config, verbose))

        # Output results
        if output_file:
            output_file.write_text(result.current_prompt)
            console.print(f"\n[green]✓ Final prompt saved to: {output_file}[/green]")
        else:
            console.print("\n[bold]Final Prompt:[/bold]")
            console.print(result.current_prompt)

    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {e}", err=True)
        sys.exit(1)


@app.command()
def serve(
    host: str = typer.Option(
        "127.0.0.1",
        "--host",
        help="Host to bind",
    ),
    port: int = typer.Option(
        8000,
        "--port",
        help="Port to bind",
        min=1,
        max=65535,
    ),
    reload: bool = typer.Option(
        False,
        "--reload",
        help="Enable auto-reload for development",
    ),
) -> None:
    """Start web interface."""
    try:
        import uvicorn

        from prompt_agent.web.app import app as web_app

        console.print(f"\n[bold green]Starting Prompt Agent server...[/bold green]")
        console.print(f"Server running at: [blue]http://{host}:{port}[/blue]")
        console.print(f"[dim]Press Ctrl+C to stop[/dim]\n")

        uvicorn.run(
            web_app,
            host=host,
            port=port,
            reload=reload,
            log_level="info" if not reload else "debug",
        )
    except ImportError:
        console.print(
            "[bold red]Error:[/bold red] FastAPI/Uvicorn not installed. "
            "Install with: pip install promptagent[web]",
        )
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)


@app.command()
def chat(
    session_id: Optional[str] = typer.Option(
        None,
        "--session",
        "-s",
        help="Resume existing session ID",
    ),
) -> None:
    """Start interactive chat mode for prompt engineering."""
    try:
        console.print("\n[bold green]🤖 Prompt Agent - Interactive Chat Mode[/bold green]")
        console.print("[dim]Type your message and press Enter. Use /exit to quit.[/dim]\n")

        # Import here to avoid loading heavy dependencies for other commands
        from prompt_agent.parlant_system import ParlantSystem
        from prompt_agent.storage import ArtifactStore

        agent = ParlantSystem()
        store = ArtifactStore()
        active_session_id = session_id or str(uuid.uuid4())
        store.create_session(active_session_id)

        if session_id:
            console.print(f"[dim]Resumed session: {active_session_id}[/dim]\n")
        else:
            console.print(f"[dim]Session ID: {active_session_id}[/dim]")
            console.print("[blue]👋 Hi! I'm your prompt engineering assistant. What would you like to work on?[/blue]\n")

        while True:
            try:
                # Get user input
                user_input = console.input("[bold cyan]You:[/bold cyan] ").strip()

                if not user_input:
                    continue

                # Check for exit command
                if user_input.lower() in ["/exit", "/quit", "exit", "quit"]:
                    console.print("\n[green]Goodbye! 👋[/green]")
                    console.print(f"[dim]Session saved: {active_session_id}[/dim]\n")
                    break

                # Stream response
                console.print("[bold magenta]Assistant:[/bold magenta] ", end="")
                
                async def chat_async():
                    response_text = ""
                    async for chunk in agent.chat(active_session_id, user_input):
                        console.print(chunk, end="")
                        response_text += chunk
                    return response_text

                asyncio.run(chat_async())
                console.print("\n")

            except KeyboardInterrupt:
                console.print("\n\n[yellow]Interrupted. Type /exit to quit or continue chatting.[/yellow]\n")
                continue
            except EOFError:
                console.print("\n[green]Goodbye! 👋[/green]\n")
                break

    except ImportError as e:
        console.print(
            f"[bold red]Error:[/bold red] Missing dependency: {e}\n"
            "Install all dependencies with: uv sync",
            err=True,
        )
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {e}", err=True)
        sys.exit(1)




def _load_config_file(config_file: Path) -> OptimizationConfig:
    """Load configuration from JSON file."""
    try:
        data = json.loads(config_file.read_text())
        return OptimizationConfig(**data)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in config file: {e}")
    except Exception as e:
        raise ValueError(f"Failed to load config: {e}")


def _build_config_from_args(
    purpose: Optional[str],
    prompt_file: Optional[Path],
    variables: Optional[str],
    known_problems: Optional[str],
    model: Optional[str],
    max_iterations: int,
) -> OptimizationConfig:
    """Build configuration from command-line arguments."""
    # Validate inputs
    if not purpose and not prompt_file:
        raise ValueError("Either --purpose or --prompt must be provided")

    if not model:
        model = settings.default_run_model
        console.print(f"[yellow]Using default model: {model}[/yellow]")

    # Parse variables
    if not variables:
        raise ValueError("--variables is required (e.g., 'topic:string,audience:string')")

    var_list = []
    for var_def in variables.split(","):
        var_def = var_def.strip()
        if ":" not in var_def:
            raise ValueError(f"Invalid variable format: {var_def}. Expected 'name:type'")
        
        name, var_type = var_def.split(":", 1)
        var_list.append(
            Variable(
                name=name.strip(),
                type=var_type.strip(),
                description=f"Variable: {name}",
                examples=[],
            )
        )

    # Load prompt if file provided
    prompt_content = None
    if prompt_file:
        prompt_content = prompt_file.read_text()

    # Parse known problems
    problems_list = []
    if known_problems:
        problems_list = [p.strip() for p in known_problems.split(";") if p.strip()]

    return OptimizationConfig(
        purpose=purpose,
        prompt=prompt_content,
        variables=var_list,
        known_problems=problems_list,
        run_model=model,
        max_iterations=max_iterations,
    )


async def _run_optimization(config: OptimizationConfig, verbose: bool) -> any:
    """Run the optimization process."""
    raise RuntimeError(
        "CLI optimization is deprecated. Use /api/chat with the Parlant agent."
    )


if __name__ == "__main__":
    app()
