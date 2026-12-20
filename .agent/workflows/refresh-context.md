---
description: Refresh the AI context map and get a reading list for the current task
---
1. Run `python3 scripts/generate_ai_context.py` to refresh `.ai-context/`.
2. Run `python3 scripts/generate_ai_context.py brief "<the current task>"` and read only the files/line ranges it lists.
3. Before editing any HUB file, run `python3 scripts/generate_ai_context.py impact <path>`.
