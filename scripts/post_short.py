# /// script
# requires-python = ">=3.12"
# dependencies = ["av>=14", "google-api-python-client>=2.100", "google-auth-oauthlib>=1.2"]
# ///
"""Upload a video file to YouTube as a Short.

Every input must be supplied by the caller. Nothing is defaulted, added or rewritten.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

CONFIG = Path.home() / ".config" / "post-short"
CLIENT_SECRET = CONFIG / "client_secret.json"
TOKEN = CONFIG / "token.json"
POSTED = CONFIG / "posted.json"
SCOPES = ["https://www.googleapis.com/auth/youtube"]
MAX_SECONDS = 180

CATEGORIES = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music", "15": "Pets & Animals",
    "17": "Sports", "19": "Travel & Events", "20": "Gaming", "22": "People & Blogs",
    "23": "Comedy", "24": "Entertainment", "25": "News & Politics", "26": "Howto & Style",
    "27": "Education", "28": "Science & Technology", "29": "Nonprofits & Activism",
}
FIELDS = {
    "title": str, "description": str, "tags": list, "category": str,
    "made_for_kids": bool, "synthetic_content": bool, "paid_promotion": bool,
    "notify_subscribers": bool, "visibility": str, "publish_at": (str, type(None)),
}


class PostError(Exception):
    pass


def check_video(path: Path) -> None:
    if not path.is_file():
        raise PostError(f"No such file: {path}")
    import av

    try:
        with av.open(str(path)) as media:
            has_audio = bool(media.streams.audio)
            seconds = (media.duration or 0) / av.time_base
            frame = next(media.decode(video=0))
            width, height, rotation = frame.width, frame.height, frame.rotation
    except (av.FFmpegError, IndexError, StopIteration):
        raise PostError(f"{path.name} isn't a playable video.") from None
    if seconds <= 0:
        raise PostError(f"Couldn't read the length of {path.name}.")
    if abs(int(rotation)) % 180 == 90:
        width, height = height, width
    print(f"{path.name}: {width}x{height}, {seconds:.1f}s")
    if width > height:
        raise PostError("The video is wider than it is tall. Shorts must be vertical or square.")
    if seconds > MAX_SECONDS:
        raise PostError("The video is over 3 minutes, so YouTube won't treat it as a Short.")
    if seconds > 60:
        print("Warning: Shorts over 1 minute are blocked worldwide if they have an active copyright claim.")
    if not has_audio:
        print("Warning: the video has no audio track.")


def build_body(inputs: dict) -> dict:
    if not isinstance(inputs, dict):
        raise PostError("The inputs file must hold a JSON object.")
    missing, unknown = FIELDS.keys() - inputs.keys(), inputs.keys() - FIELDS.keys()
    if missing:
        raise PostError(f"Ask the user for: {', '.join(sorted(missing))}")
    if unknown:
        raise PostError(f"Unknown inputs: {', '.join(sorted(unknown))}")
    for name, kind in FIELDS.items():
        if not isinstance(inputs[name], kind):
            raise PostError(f"{name} has the wrong type.")

    title, description, tags = inputs["title"], inputs["description"], inputs["tags"]
    if not title.strip():
        raise PostError("The title is empty.")
    if len(title) > 100:
        raise PostError(f"The title is {len(title)} characters; the limit is 100.")
    if len(description.encode()) > 5000:
        raise PostError(f"The description is {len(description.encode())} bytes; the limit is 5000.")
    if not all(isinstance(t, str) and t.strip() for t in tags):
        raise PostError("Every tag must be non-empty text.")
    if any(c in text for text in (title, description, *tags) for c in "<>"):
        raise PostError("YouTube doesn't allow < or > in the title, description or tags.")
    # YouTube counts separating commas, and two quote marks around tags with spaces.
    cost = sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)
    if cost > 500:
        raise PostError(f"The tags use {cost} characters; the limit is 500.")
    if inputs["category"] not in CATEGORIES:
        raise PostError("Unknown category id. Run: categories")

    visibility, at = inputs["visibility"], inputs["publish_at"]
    if visibility not in ("private", "unlisted", "public", "scheduled"):
        raise PostError("visibility must be private, unlisted, public or scheduled.")
    if (visibility == "scheduled") != (at is not None):
        raise PostError("publish_at is needed for scheduled videos, and only for those.")
    status = {
        "privacyStatus": "private" if visibility == "scheduled" else visibility,
        "selfDeclaredMadeForKids": inputs["made_for_kids"],
        "containsSyntheticMedia": inputs["synthetic_content"],
    }
    if at is not None:
        try:
            when = datetime.strptime(at, "%Y-%m-%d %H:%M").astimezone()
        except ValueError:
            raise PostError('publish_at must look like "2027-01-15 18:00".') from None
        if when <= datetime.now().astimezone():
            raise PostError("The scheduled time is in the past.")
        status["publishAt"] = when.isoformat(timespec="seconds")
    return {
        "snippet": {"title": title, "description": description, "tags": tags, "categoryId": inputs["category"]},
        "status": status,
        "paidProductPlacementDetails": {"hasPaidProductPlacement": inputs["paid_promotion"]},
    }


def save_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)


def import_client(source: Path) -> None:
    """Save the Google OAuth client file where the skill looks for it."""
    if not source.is_file():
        raise PostError(f"No such file: {source}")
    try:
        text = source.read_text(encoding="utf-8")
        data = json.loads(text)
    except ValueError:
        raise PostError("That isn't a Google OAuth client file.") from None
    if not isinstance(data, dict) or "installed" not in data:
        raise PostError("That isn't a Desktop app OAuth client. Create one of type Desktop app and use its JSON file.")
    save_private(CLIENT_SECRET, text)
    print(f"Saved: {CLIENT_SECRET}")


def status() -> None:
    print(f"Google client file: {'ready' if CLIENT_SECRET.exists() else 'MISSING'}")
    if not TOKEN.exists():
        print("YouTube sign-in: MISSING")
        return
    print_channel(service())
    print("Ready to post.")


def login():
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CLIENT_SECRET.exists():
        raise PostError("The Google client file is missing. Follow SETUP.md.")
    creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES).run_local_server(port=0)
    save_private(TOKEN, creds.to_json())


def service():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    if not TOKEN.exists():
        raise PostError("YouTube isn't connected. Follow SETUP.md.")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        try:
            creds.refresh(Request())
        except RefreshError:
            raise PostError("The YouTube sign-in has expired. Run: login") from None
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def print_channel(yt) -> None:
    items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        raise PostError("This Google account has no YouTube channel.")
    print(f"Channel: {items[0]['snippet']['title']}")


def upload(video: Path, inputs_file: Path, dry_run: bool, again: bool) -> None:
    check_video(video)
    inputs = json.loads(inputs_file.read_text(encoding="utf-8"))
    body = build_body(inputs)
    with video.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if digest in posted and not again:
        raise PostError(f"This video was already posted: {posted[digest]}")
    if dry_run:
        print(f"Category: {CATEGORIES[inputs['category']]}")
        print(f"Notify subscribers: {inputs['notify_subscribers']}")
        print(json.dumps(body, indent=2, ensure_ascii=False))
        print("Dry run: nothing was uploaded.")
        return

    from googleapiclient.http import MediaFileUpload

    yt = service()
    media = MediaFileUpload(str(video), mimetype="video/*", chunksize=8 * 1024 * 1024, resumable=True)
    request = yt.videos().insert(
        part=",".join(body), body=body, media_body=media, notifySubscribers=inputs["notify_subscribers"]
    )
    response = None
    while response is None:
        progress, response = request.next_chunk(num_retries=3)
        if progress:
            print(f"{progress.progress():.0%}", flush=True)
    url = f"https://youtube.com/shorts/{response['id']}"
    print(f"Uploaded: {url}", flush=True)
    status = response.get("status", {})
    print(f"Visibility: {status.get('privacyStatus')}")
    if status.get("publishAt"):
        print(f"Goes public: {status['publishAt']}")
    posted[digest] = url
    save_private(POSTED, json.dumps(posted, indent=2))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("video", type=Path)
    for name in ("categories", "status", "login", "channel"):
        sub.add_parser(name)
    sub.add_parser("import-client").add_argument("file", type=Path)
    up = sub.add_parser("upload")
    up.add_argument("video", type=Path)
    up.add_argument("inputs", type=Path)
    up.add_argument("--dry-run", action="store_true")
    up.add_argument("--again", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "check":
            check_video(args.video.expanduser())
        elif args.command == "categories":
            print("\n".join(f"{k}: {v}" for k, v in CATEGORIES.items()))
        elif args.command == "status":
            status()
        elif args.command == "import-client":
            import_client(args.file.expanduser())
        elif args.command == "login":
            login()
            print_channel(service())
        elif args.command == "channel":
            print_channel(service())
        else:
            upload(args.video.expanduser(), args.inputs, args.dry_run, args.again)
    except PostError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
