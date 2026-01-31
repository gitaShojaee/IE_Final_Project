import re
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TooManyRequests,
    TranscriptsDisabled,
    VideoUnavailable,
)

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class YouTubeTranscriptError(ValueError):
    pass


def extract_youtube_video_id(youtube_url):
    if not youtube_url:
        raise YouTubeTranscriptError("Please provide a YouTube link.")

    parsed = urlparse(youtube_url)
    netloc = parsed.netloc.lower()
    video_id = None

    if netloc.endswith("youtu.be"):
        video_id = parsed.path.lstrip("/")
    elif "youtube.com" in netloc:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/", "/live/")):
            parts = parsed.path.split("/")
            if len(parts) > 2:
                video_id = parts[2]
        else:
            video_id = parse_qs(parsed.query).get("v", [None])[0]

    if video_id:
        video_id = video_id.split("?")[0].split("&")[0]

    if not video_id or not YOUTUBE_ID_RE.match(video_id):
        raise YouTubeTranscriptError(
            "Could not extract a valid video id from the link."
        )

    return video_id


def _fetch_transcript_items(video_id, languages):
    if languages:
        return YouTubeTranscriptApi.get_transcript(video_id, languages=languages)

    try:
        return YouTubeTranscriptApi.get_transcript(video_id)
    except NoTranscriptFound:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        for transcript in transcript_list:
            return transcript.fetch()
        raise


def fetch_transcript_text(youtube_url, languages=None):
    video_id = extract_youtube_video_id(youtube_url)

    try:
        transcript_items = _fetch_transcript_items(video_id, languages)
    except TranscriptsDisabled as exc:
        raise YouTubeTranscriptError(
            "Transcripts are disabled for this video."
        ) from exc
    except VideoUnavailable as exc:
        raise YouTubeTranscriptError("This video is unavailable.") from exc
    except NoTranscriptFound as exc:
        raise YouTubeTranscriptError(
            "No transcript is available for this video."
        ) from exc
    except TooManyRequests as exc:
        raise YouTubeTranscriptError(
            "YouTube is rate-limiting requests. Please try again later."
        ) from exc
    except Exception as exc:
        raise YouTubeTranscriptError(
            "Failed to retrieve the transcript. Please try again later."
        ) from exc

    lines = []
    for item in transcript_items:
        text = item.get("text", "")
        if text:
            lines.append(text.replace("\n", " ").strip())

    if not lines:
        raise YouTubeTranscriptError("Transcript was empty for this video.")

    return "\n".join(lines)
