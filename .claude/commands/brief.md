---
description: Ranked reading list (files + line numbers) for a task, from the project map
argument-hint: <task description>
allowed-tools: Bash(python3 scripts/generate_ai_context.py:*), Bash(python scripts/generate_ai_context.py:*)
---
Run `python3 scripts/generate_ai_context.py brief "$ARGUMENTS"`, then read only the files and line ranges needed, then do the task: $ARGUMENTS
