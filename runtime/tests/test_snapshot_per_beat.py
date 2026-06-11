# 该文件由 Cursor 自动生成
"""replay_until_story_time / snapshotPerBeat 行为。"""
from __future__ import annotations

import json

from runtime.events import append_event, replay_until_story_time


def test_replay_until_story_time_filters(temp_project_root) -> None:
    root = temp_project_root
    (root / "state").mkdir(parents=True, exist_ok=True)
    append_event(
        root, kind="bible_revision", project_id="test",
        summary="init", story_time="INIT",
    )
    append_event(
        root, kind="scene_confirmed", project_id="test",
        summary="场景A", story_time="2024-01-01T10:00:00",
        source_refs={"sceneId": "s1"},
    )
    append_event(
        root, kind="scene_confirmed", project_id="test",
        summary="场景B", story_time="2024-01-02T10:00:00",
        source_refs={"sceneId": "s2"},
    )

    snap_a = replay_until_story_time(root, "2024-01-01T12:00:00")
    snap_b = replay_until_story_time(root, "2024-01-02T12:00:00")

    assert snap_a.get("storyTime") == "2024-01-01T10:00:00"
    assert snap_b.get("storyTime") == "2024-01-02T10:00:00"
