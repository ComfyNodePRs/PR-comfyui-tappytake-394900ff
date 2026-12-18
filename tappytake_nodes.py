"""TappyTake for ComfyUI: one node that turns a prompt into a 30-second video with sound.

Standard library only, so installing the node pulls in nothing else.
"""

import json
import os
import time
import urllib.error
import urllib.request
import uuid

API = os.environ.get("TAPPYTAKE_API_URL", "https://api.tappytake.com").rstrip("/")
RATIOS = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"]
POLL_SEC = 15
MAX_WAIT_SEC = 60 * 60  # renders take about 11 minutes; give up waiting (not the render) after an hour

ERRORS = {
    401: "The TappyTake API key is missing or invalid. Create one at https://tappytake.com/developers#keys",
    402: "Not enough TappyTake credits for another video. Top up at https://tappytake.com/studio",
    403: "API access is part of the TappyTake Pro and Studio plans: https://tappytake.com/#pricing",
    429: "You already have the most videos in line your plan allows. Wait for one to finish, then run again.",
}


class TappyTakeError(RuntimeError):
    pass


def _key(api_key: str) -> str:
    key = (api_key or "").strip() or os.environ.get("TAPPYTAKE_API_KEY", "").strip()
    if not key:
        raise TappyTakeError("Add your TappyTake API key: set the TAPPYTAKE_API_KEY environment variable, or fill the api_key field.")
    return key


def _call(method: str, path: str, key: str, body: dict | None = None, headers: dict | None = None) -> dict:
    req = urllib.request.Request(
        f"{API}{path}", method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "comfyui-tappytake/1.0",
                 **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise TappyTakeError(ERRORS.get(e.code, f"TappyTake API error {e.code}: {detail}")) from None


def _create(prompt: str, ratio: str, key: str) -> dict:
    # One Idempotency-Key per run: a retry after a dropped connection returns the same video instead of charging twice.
    idem = str(uuid.uuid4())
    for attempt in range(3):
        try:
            return _call("POST", "/v1/videos", key, {"prompt": prompt, "ratio": ratio}, {"Idempotency-Key": idem})
        except urllib.error.URLError:
            if attempt == 2:
                raise
            time.sleep(5)
    raise AssertionError("unreachable")


def _interrupted() -> bool:
    try:
        import comfy.model_management as mm
        return mm.processing_interrupted()
    except ImportError:
        return False


def _output_dir() -> str:
    try:
        import folder_paths
        base = folder_paths.get_output_directory()
    except ImportError:
        base = os.path.join(os.getcwd(), "output")
    path = os.path.join(base, "tappytake")
    os.makedirs(path, exist_ok=True)
    return path


def generate(prompt: str, ratio: str, api_key: str = "", sleep=time.sleep) -> tuple[str, str, str]:
    """Submit, wait, download. Returns (local mp4 path, video url, video id)."""
    if len(prompt.strip()) < 3:
        raise TappyTakeError("Write a prompt first (at least 3 characters).")
    key = _key(api_key)
    video = _create(prompt.strip(), ratio, key)
    vid = video["id"]
    print(f"[TappyTake] Rendering {vid} (about 11 minutes). Your library: https://tappytake.com/studio?v={vid}")
    waited = 0
    while video["status"] not in ("succeeded", "failed"):
        if _interrupted() or waited >= MAX_WAIT_SEC:
            raise TappyTakeError(f"Stopped waiting. The video keeps rendering and will appear in your library: https://tappytake.com/studio?v={vid}")
        sleep(POLL_SEC)
        waited += POLL_SEC
        video = _call("GET", f"/v1/videos/{vid}", key)
    if video["status"] == "failed":
        raise TappyTakeError("The render failed and its credits were refunded. Try again, or adjust the prompt.")
    path = os.path.join(_output_dir(), f"tappytake-{vid}.mp4")
    urllib.request.urlretrieve(video["video_url"], path)
    return path, video["video_url"], vid


class TappyTakeVideo:
    """Prompt in, 30-second 720p video with sound out. Spends one video's credits per new render."""

    CATEGORY = "TappyTake"
    FUNCTION = "run"
    RETURN_TYPES = ("VIDEO", "STRING", "STRING")
    RETURN_NAMES = ("video", "video_url", "video_id")
    OUTPUT_NODE = True
    DESCRIPTION = __doc__

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": "",
                                      "tooltip": "One line of look, then [0-10s] [10-20s] [20-30s] shots, then an Audio: line. Dialogue and narration welcome."}),
                "ratio": (RATIOS, {"default": "16:9"}),
            },
            "optional": {
                # ComfyUI reuses a node's last result while its inputs are unchanged, so an accidental re-run never pays twice.
                "take": ("INT", {"default": 1, "min": 1, "max": 9999, "tooltip": "Change this number to render the same prompt again (a new video, new credits)."}),
                # Left blank, the key comes from TAPPYTAKE_API_KEY, so it isn't saved inside shared workflow files.
                "api_key": ("STRING", {"default": "", "tooltip": "Leave blank to use the TAPPYTAKE_API_KEY environment variable. A key typed here is saved in the workflow file."}),
            },
        }

    def run(self, prompt, ratio, take=1, api_key=""):
        path, url, vid = generate(prompt, ratio, api_key)
        from comfy_api.input_impl import VideoFromFile  # ComfyUI's native video type (needs a recent ComfyUI)
        return (VideoFromFile(path), url, vid)


NODE_CLASS_MAPPINGS = {"TappyTakeVideo": TappyTakeVideo}
NODE_DISPLAY_NAME_MAPPINGS = {"TappyTakeVideo": "TappyTake Video (30s with sound)"}
