# TappyTake for ComfyUI

One node, **TappyTake Video**: write a prompt, get a 30-second 720p video with its own sound (dialogue, narration, effects and music). The MP4 is saved to `ComfyUI/output/tappytake/` and comes out as a native `VIDEO`, so you can wire it into **Save Video** or any video node.

> **Needs a TappyTake API key.** API access is part of the TappyTake Pro and Studio plans (see [pricing](https://tappytake.com/#pricing)). Each video spends one video's credits.

## Install

- **ComfyUI Manager:** search for **TappyTake** and click Install, then restart ComfyUI.
- **Or by hand:** download `comfyui-tappytake.zip` from https://tappytake.com/developers#comfyui (or clone this repository) into `ComfyUI/custom_nodes/`, then restart ComfyUI.

Needs a recent ComfyUI with native video support (the `VIDEO` type and the Save Video node).

## API key

API access is part of the Pro and Studio plans. Create a key at https://tappytake.com/developers#keys, then either:

- set the environment variable `TAPPYTAKE_API_KEY=tt_...` before starting ComfyUI (recommended: the key stays out of workflow files you share), or
- paste it into the node's `api_key` field (it is then saved inside the workflow file).

## Use

- `prompt`: one line of look (genre, lens, light), then `[0-10s]`, `[10-20s]`, `[20-30s]` shots, then an `Audio:` line. Put spoken lines in quotes with who says them.
- `ratio`: 16:9, 9:16, 1:1, 4:3, 3:4 or 21:9.
- `take`: ComfyUI reuses the last result while inputs are unchanged, so re-running never pays twice. Change `take` to render the same prompt again.

Each new render spends one video's credits and takes about 11 minutes; the node waits and shows the result when it is done. If you cancel, the video keeps rendering and appears in your TappyTake library. Failed renders return their credits.
