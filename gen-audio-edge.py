#!/usr/bin/env python3
"""
gen-audio-edge.py — 与「三上-语文（汉字骑士）」完全同款的标准神经网络中文女声 MP3 预生成脚本

音色配置（与 hanzi-knight/docs/audio/manifest.json 保持 100% 一致）：
  provider: edge-tts
  voice:    zh-CN-XiaoxiaoNeural（晓晓 · 温暖自然标准普通话女声）
  rate:     -4%
  pitch:    +0Hz
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUDIO_DIR = ROOT / "docs" / "audio"
CLIPS_DIR = AUDIO_DIR / "clips"
MANIFEST_PATH = AUDIO_DIR / "manifest.json"

VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "-4%"
PITCH = "+0Hz"

TEXTS = [
    # 14 个知识点口诀
    "一级考级不叫牌，防撞保底先打巧，能赢则赢争满分！",
    "顶级大牌先保底，绝不撞车绝不埋！",
    "次级先逼再升级，飞牌看准再出手！",
    "有将定约先清将，清光敌将立刻停！",
    "单列红黑从大排，将牌放在明手右。",
    "一方出大一方小，顶级大牌全兑现，绝不撞车不拿零！",
    "技巧花色要先打，能赢则赢别犹豫，多赢一墩冲满分！",
    "有次级先发展，逼出大牌就升级，升完立刻兑现掉！",
    "位置对了从小飞，位置错了直接拿；有将先清防将吃！",
    "八张做将七无将，有将可将吃，无将只能垫。",
    "有将拿到先清将，每轮盯紧算余量！",
    "对手清光立刻停，剩将留到最后赢！",
    "迷你桥牌加六算，正好 make 超加宕减。",
    "首攻之后再摊牌，从大到小红黑排，将牌放在明手右。",
    # 完整通关口诀歌
    "一级考级不叫牌，六张小局仔细排；顶级大牌先保底，绝不撞车绝不埋。技巧花色要早打，能赢则赢别发呆；次级大牌先发展，逼出大牌赢墩来！飞牌看准敌大牌，从小向大飞出来；位置不对别硬飞，稳拿顶级最自在！有将定约先清将，清光敌将立刻停；剩将留到最后收，步步稳赢拿满分！",
    # 5 副 6 张实战局的老师提示（清洗符号后，读音自然清晰）
    "老师提示：先打有技巧的花色方块！从南家出小方块4飞西家的方块Q一定能飞中，方块赢3墩；再打梅花注意一方出大一方出小别撞车，6墩全得！",
    "老师提示：红心K在东家一定飞不中，不用去飞红心了，直接兑现红心A拿1墩；黑桃有次级大牌KQ，先出K或Q逼出西家黑桃A升级再拿1墩，共赢2墩！",
    "专项要点：黑桃和方块两门花色都有顶级大牌AKQ分在两家，牢记一方出大、另一方出小，绝不撞车，6墩全拿！",
    "专项要点：红心有顶级大牌AKQ共3墩，梅花缺AK但有次级QJ10！先发展梅花用Q和J逼出对手的A和K，让梅花10升级成第4个赢墩！",
    "专项要点：对手共有3张红心将牌，东家只有1张黑桃！如果先打黑桃会被东家红心8将吃！必须先清2轮红心清光对手将牌，再收黑桃和剩将，6墩全得！",
    # 实战通关鼓励语音
    "太棒了！这副牌拿到了满分！",
    "不错哦，已经拿到保底赢墩！再试试冲刺满分吧！",
    "低于保底赢墩啦，考级可能会零分哦，仔细看看提示再试一次！",
    "答对啦！真厉害！",
    "再仔细想想哦！",
]


def text_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


async def synth_one(edge_tts, text: str, out_path: Path, retries: int = 3) -> None:
    last_err = None
    for attempt in range(retries):
        try:
            comm = edge_tts.Communicate(text=text, voice=VOICE, rate=RATE, pitch=PITCH)
            tmp = out_path.with_suffix(".tmp.mp3")
            await comm.save(str(tmp))
            if tmp.stat().st_size == 0:
                raise RuntimeError("empty mp3 generated")
            tmp.replace(out_path)
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            await asyncio.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"failed for {text!r}: {last_err}")


async def run_all() -> None:
    import edge_tts  # type: ignore

    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"provider": "edge-tts", "voice": VOICE, "rate": RATE, "pitch": PITCH, "items": {}}

    sem = asyncio.Semaphore(6)
    done = 0

    async def worker(t: str) -> None:
        nonlocal done
        rel = f"clips/{text_hash(t)}.mp3"
        out = AUDIO_DIR / rel
        async with sem:
            if not (out.exists() and out.stat().st_size > 0):
                await synth_one(edge_tts, t, out)
            manifest["items"][t] = rel
            done += 1
            print(f"  [{done}/{len(TEXTS)}] {rel} ({out.stat().st_size}B)")

    await asyncio.gather(*(worker(t) for t in TEXTS))

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"DONE: {len(manifest['items'])} clips -> {MANIFEST_PATH}")


if __name__ == "__main__":
    try:
        asyncio.run(run_all())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
