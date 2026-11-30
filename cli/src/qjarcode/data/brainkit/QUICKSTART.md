# Quick start

## 1. Extract

Extract the ZIP into a stable folder in your CLI project. Do not put API keys, access tokens, `.env` files, private keys or user data inside this package.

## 2. Validate the package

```bash
python tools/qjc_brain.py validate
```

This checks required modules, profile references, schema JSON syntax and evaluation-case structure. It does not prove that an LLM will obey the instructions.

## 3. Build a prompt bundle

```bash
python tools/qjc_brain.py build-prompt --profile coding --output build/qjc-system-prompt.md
```

Available profiles: `minimal`, `coding`, `fullstack`, `mobile`, `game-dev`, `security-review`, `research`, `maintenance`.

`minimal` is for small context windows. `coding` is the balanced default. `fullstack`, `mobile` and `game-dev` add specialist modules. `security-review` emphasizes defensive review and authorization. `research` emphasizes evidence and source quality. `maintenance` emphasizes diagnosis, compatibility and regression control.

## 4. Add host-specific tool instructions

Read `integrations/TOOL_ADAPTER_CONTRACT.md`. Map the capabilities actually available in your CLI to the contracts in `integrations/`. Do not tell the model that a tool exists unless the host really exposes it.

## 5. Load per-task modules

The prompt builder creates a baseline bundle. For a task, load relevant specialist modules from `modules/` and workflows from `workflows/`. Do not load every file on every turn unless the context budget supports it.

## 6. Keep project memory outside the package

Use the formats in `memory/`. Store project-specific notes in the target repository or an approved private state directory. Never commit secrets, personal data, raw credentials or unnecessary logs to memory.

## 7. Evaluate before use

```bash
python tools/qjc_brain.py eval
```

The included evaluator performs structural and static checks over the package and evaluation cases. It is not a substitute for running model-level tests with your actual provider and tool runtime.

## Suggested first instruction to the agent

> Read the QJar~Coder operating constitution and project instructions. Inspect this repository without changing files. Identify what this project is, how it runs, its architecture, current state, likely risks, and what I am trying to achieve. Then give me a concise project map and ask only about genuinely blocking decisions.
