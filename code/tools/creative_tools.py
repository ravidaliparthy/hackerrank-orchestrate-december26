"""Creative retrieval, video segment metrics, and VLM media inspection tools."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2

from .db import DATASET_DIR, get_connection, is_on_or_before
from .retrieval_tools import _resolve_as_of, query_delivery

CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache" / "media_vlm"


def get_creative(
    campaign_id: Optional[str] = None,
    ad_id: Optional[str] = None,
    include_peer: bool = True,
) -> Dict[str, Any]:
    """Fetch ad copy, CTA, ad_source, brand, and media path from ads.sqlite."""
    conn = get_connection("ads.sqlite")
    sql = "SELECT * FROM ads WHERE 1=1"
    params: List[Any] = []
    if ad_id:
        sql += " AND ad_id = ?"
        params.append(ad_id)
    if campaign_id:
        sql += " AND campaign_id = ?"
        params.append(campaign_id)
    if not include_peer:
        sql += " AND ad_source = 'campaign'"
    sql += " ORDER BY ad_id"
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()

    for r in rows:
        r["source_id"] = r["ad_id"]
        mp = r.get("media_path") or ""
        ext = Path(mp).suffix.lower()
        if ext in (".jpg", ".jpeg", ".png", ".webp"):
            r["media_type"] = "image"
        elif ext in (".mp4", ".mov", ".webm"):
            r["media_type"] = "video"
        else:
            r["media_type"] = "none"
    return {"ads": rows}


def _ms_to_ts(ms: int) -> str:
    sec = ms / 1000.0
    m = int(sec // 60)
    s = sec - m * 60
    if abs(s - round(s)) < 1e-3:
        return f"{m:02d}:{int(round(s)):02d}"
    return f"{m:02d}:{s:04.1f}"


def get_video_segments(
    case_id: str,
    as_of: Optional[str] = None,
    ad_id: Optional[str] = None,
    delivery_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Query video_segment_metrics for case_id with reported_on <= as_of."""
    as_of = _resolve_as_of(case_id, as_of)
    deliv_res = query_delivery(case_id=case_id, as_of=as_of, ad_id=ad_id)
    deliv_map = {d["delivery_id"]: d for d in deliv_res["deliveries"]}
    if delivery_id:
        deliv_map = {k: v for k, v in deliv_map.items() if k == delivery_id}
    if not deliv_map:
        return {"case_id": case_id, "as_of": as_of, "segments": []}

    conn = get_connection("video_segment_metrics.sqlite")
    ph = ",".join("?" for _ in deliv_map)
    rows = conn.execute(
        f"SELECT * FROM video_segment_metrics WHERE delivery_id IN ({ph}) ORDER BY delivery_id, segment_start_ms",
        list(deliv_map.keys()),
    ).fetchall()
    conn.close()

    segments = []
    for r in rows:
        seg = dict(r)
        if not is_on_or_before(seg.get("reported_on"), as_of):
            continue
        d = deliv_map[seg["delivery_id"]]
        start_pb = int(seg.get("playbacks_at_start") or 0)
        end_pb = int(seg.get("playbacks_at_end") or 0)
        clicks = int(seg.get("cta_clicks") or 0)
        seg["source_id"] = seg["segment_report_id"]
        seg["ad_id"] = d["ad_id"]
        seg["scope_id"] = d["scope_id"]
        seg["timestamp_range"] = f"{_ms_to_ts(seg['segment_start_ms'])}–{_ms_to_ts(seg['segment_end_ms'])}"
        seg["drop_off_pct"] = round(100.0 * (start_pb - end_pb) / start_pb, 2) if start_pb > 0 else None
        seg["cta_clicks_per_100_starts"] = round(100.0 * clicks / start_pb, 2) if start_pb > 0 else None
        segments.append(seg)

    return {"case_id": case_id, "as_of": as_of, "segments": segments}


def _extract_video_frames_b64(video_path: Path, max_frames: int = 5) -> List[Dict[str, str]]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if total_frames <= 0:
        cap.release()
        return []
    indices = [int(i * (total_frames - 1) / max(1, max_frames - 1)) for i in range(max_frames)]
    frames = []
    for idx in sorted(set(indices)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            continue
        ts_sec = idx / fps
        ts_str = f"{int(ts_sec // 60):02d}:{ts_sec % 60:04.1f}"
        ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ok_enc:
            frames.append(
                {
                    "timestamp": ts_str,
                    "b64": base64.b64encode(buf.tobytes()).decode("ascii"),
                }
            )
    cap.release()
    return frames


def inspect_media(
    ad_id: str,
    focus_question: Optional[str] = None,
    vlm_client: Any = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect an ad's image or video keyframes using a VLM (cached on disk)."""
    res = get_creative(ad_id=ad_id)
    if not res["ads"]:
        return {"error": f"Unknown ad_id: {ad_id}"}
    ad = res["ads"][0]
    rel_path = ad.get("media_path")
    if not rel_path:
        return {"ad_id": ad_id, "source_id": ad_id, "media_type": "none", "observation": "Text-only ad; no media file."}

    media_file = DATASET_DIR / rel_path
    if not media_file.exists():
        return {"ad_id": ad_id, "source_id": ad_id, "error": f"Media file missing: {rel_path}"}

    q_text = focus_question or "Describe the visual scene, on-screen text, product/offer shown, and timestamps if video."
    cache_key = hashlib.sha256(f"{ad_id}|{rel_path}|{q_text}".encode("utf-8")).hexdigest()[:24]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{cache_key}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    images_b64: List[Dict[str, str]] = []
    if ad["media_type"] == "image":
        b64 = base64.b64encode(media_file.read_bytes()).decode("ascii")
        images_b64.append({"timestamp": "still", "b64": b64})
    elif ad["media_type"] == "video":
        images_b64 = _extract_video_frames_b64(media_file, max_frames=5)

    if not images_b64:
        return {"ad_id": ad_id, "source_id": ad_id, "error": "Could not decode media frames."}

    if vlm_client is None:
        return {
            "ad_id": ad_id,
            "source_id": ad_id,
            "media_path": rel_path,
            "media_type": ad["media_type"],
            "frames_extracted": [f["timestamp"] for f in images_b64],
            "observation": "VLM client not configured; frames extracted only.",
        }

    obs, usage = vlm_client.describe_media(
        ad_id=ad_id,
        media_type=ad["media_type"],
        images_b64=images_b64,
        question=q_text,
        model=model,
    )
    out = {
        "ad_id": ad_id,
        "source_id": ad_id,
        "media_path": rel_path,
        "media_type": ad["media_type"],
        "frames_inspected": [f["timestamp"] for f in images_b64],
        "observation": obs,
        "vlm_usage": usage,
    }
    cache_path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out
