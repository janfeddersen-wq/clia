# CLIA - CLI Coding Assistant

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

An enterprise-grade, fully async CLI Coding Assistant with multi-agent orchestration, human-in-the-loop approval, extended thinking support, and a plugin-based tool system.

## Features

- **🤖 Multi-Agent Orchestration**: Powered by PydanticAI for intelligent agent pipelines
- **🔧 Plugin-Based Tool System**: Extensible tool registry with auto-discovery
- **✅ Human-in-the-Loop Approval**: Configurable approval gates with YOLO mode
- **🧠 Extended Thinking Support**: Capture and display model reasoning
- **💾 Persistent Conversations**: SQLite-backed session, thread, and message storage
- **🔄 Hot-Reload Configuration**: Watchdog-powered config file monitoring
- **🎨 Rich Terminal UI**: Built with prompt-toolkit for a polished CLI experience
- **🌐 Multi-Provider Support**: OpenAI, Anthropic, Ollama, and Google
- **⚡ Fully Async**: Built from the ground up with asyncio

## Installation

```bash
# Install from source
pip install -e .

# With development dependencies
pip install -e ".[dev]"
```

## Quick Start

```bash
# Run the CLI
clia

# Or via Python module
python -m clia
```

## Configuration

Create a configuration file at `~/.config/clia/config.yaml`:

```yaml
provider:
  name: anthropic
  model: claude-3-5-sonnet-20241022
  api_key: ${ANTHROPIC_API_KEY}

approval:
  yolo_mode: false
  dangerous_operations:
    - shell_execute
    - file_write
    - file_delete

thinking:
  enabled: true
  display: collapsed
```

See `config/default.yaml` for all available options.

## Architecture

```
clia/
├── core/           # Event bus, queues, rate limiting, shutdown handling
├── config/         # Configuration models, loading, and hot-reload
├── persistence/    # SQLite database, repositories, migrations
├── tools/          # Tool registry, approval workflow, built-in tools
├── agents/         # Agent orchestration, pipelines, workers
├── providers/      # LLM provider implementations
├── thinking/       # Extended thinking extraction and formatting
├── cli/            # Terminal UI, input/output handling
├── process/        # Subprocess execution, PTY handling
└── utils/          # Shared utilities
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run tests with coverage
pytest --cov=clia --cov-report=term-missing

# Type checking
mypy src/clia

# Linting
ruff check src/clia tests

# Formatting
black src/clia tests
```

## Project Structure

This project follows a modular, layered architecture:

- **Core Layer**: Event-driven infrastructure with async queues and graceful shutdown
- **Config Layer**: Pydantic models with YAML loading and hot-reload
- **Persistence Layer**: Repository pattern over async SQLite
- **Tool Layer**: Registry-based tool system with approval workflow
- **Agent Layer**: Orchestrated pipelines with background workers
- **Provider Layer**: Unified interface for multiple LLM providers
- **CLI Layer**: Rich terminal interface with prompt-toolkit

## License

MIT License - see [LICENSE](LICENSE) for details.
