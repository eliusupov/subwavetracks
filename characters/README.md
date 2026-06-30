# Characters — recurring cover girls

This folder holds the channel's **recurring character girls**: for each one, a trained
per-character **LoRA** (so she renders consistently in any scene) plus a **character sheet**
documenting her **name, personality, appearance, and render recipe**.

> **Rule (user, 2026-06-21):** every girl gets a **distinct, documented personality** and a
> **name**, and that personality must **come through in her photos** (expressions, poses,
> settings, mood). Personality is defined **before** generating her dataset — it shapes the
> dataset, so the LoRA learns *her*, vibe included. (Girl 1 / Mira was the one exception:
> her photos were made before the personality existed, so her personality was **inferred from
> the photos** after the fact — don't do it in that order again.)

## How to make a new one

See **[CHARACTER_PLAYBOOK.md](CHARACTER_PLAYBOOK.md)** — the full create-and-train pipeline
(concept → personality → dataset → caption → train LoRA → validate → recipe), with every
gotcha we hit. Or invoke the **`create-character`** skill.

## Roster

| Name | Trigger | LoRA | Scale / CFG | Sheet |
| ---- | ------- | ---- | ----------- | ----- |
| **Mira** | `bwtgirl` | `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors` | 1.5 / CFG 7 | [mira.md](mira.md) |
| **Nadia** | `nvgirl` | `D:\ai-music\lora\nadia\nadia-000006.safetensors` (ep6) | 1.0 / CFG 7 | [nadia.md](nadia.md) |

(The LoRA `trigger` word is baked in at training time and can't change without retraining; the
**name** is just the display/personality name and can differ from the trigger.)
