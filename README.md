# croissant-oven 🥐

A small test kitchen for a moving pixel figure on the iPhone's Dynamic Island. The app has one page with buttons and sample numbers. It connects to nothing.

On every push, GitHub Actions
1. builds the app without signing,
2. runs it on a simulated iPhone and records the island in seven states,
3. checks the recordings: the figure has to be there in every frame, also after the timer behind the motion grows from `9:59` to `10:00`.

The recordings are attached to each run under **Actions**.

## How the figure moves

A Live Activity cannot run its own animation. Each picture sits behind a mask made of the system's timer text, set in a font whose digits are either a full square or empty. The timer ticks, the squares open and close, and the pictures take turns. See `Shared/ClawdMotion.swift` and `tools/blink_font.py`.

## Unofficial

This is a fan project, not affiliated with or endorsed by Anthropic. Claude, Claude Code and Clawd are trademarks of Anthropic. The code is under the MIT License, the figure is not. See `LICENSE` and `THIRD_PARTY_NOTICES.md`.
