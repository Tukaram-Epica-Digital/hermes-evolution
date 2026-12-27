"""A marked, deterministic visualization exercise. Never a fallback for missing telemetry."""

import math


def sample(t, stamp):
    phase = t % 52
    nodes = []
    for i in range(2):
        u = (phase + i * 14) % 52
        alias = "Delta 4B" if u >= 26 else "Atlas 18B"
        u %= 26
        loading = u < 8
        ready = 8 <= u < 22
        active = 10 <= u < 21
        amount = 3650 if alias == "Delta 4B" else 16400
        pct = min(1, u / 8) if u < 22 else max(0, (26 - u) / 4)
        rate = round(56 + 6 * math.cos(u + 2 * i), 1)
        reading = 10 <= u < 15
        processed = int(u - 10) * 512 if reading else 2560 if u >= 15 else 0
        output = round(max(0, min(6, u - 15)) * 55)
        observed = round(u - 8, 3) if ready and u >= 8.5 else None
        nodes.append(
            dict(
                device="GB10 · demo",
                phase="init"
                if loading
                else "active"
                if active
                else "observed"
                if ready
                else "release",
                model=alias,
                alias=alias,
                gpu=round(81 + 13 * math.cos(u + i)) if active else 23 if loading else 2,
                cpu=round(24 + 15 * math.cos(u)),
                temp=round(49 + 8 * math.cos(u)),
                watts=49 if active else 18,
                ram_mib=124608,
                used_mib=round(31341 + amount * pct),
                gpu_mib=round(11600 + amount * pct),
                unified=True,
                by_process=True,
                process_mib=round(amount * pct),
                delta=round(amount / 8 if loading else 0 if ready else -amount / 4),
                read=amount * 1048576 / 8 if loading else 0,
                disk_read=amount * 1048576 / 8 if loading else 1048576,
                disk_write=2160241,
                active=int(active),
                count=1,
                tps=rate if active and not reading else 0,
                ctx=65536,
                ctx_min=65536,
                occupied=processed + output + (80 if u >= 10 else 0),
                prompt=6250,
                generated=7690 + output,
                recent_s=observed,
                recent_output=output if observed else None,
                recent_rate=round(output / observed, 3) if observed else None,
                recent_prompt=(processed if u >= 15 else 0) if observed else None,
                recent_cached=(80 if u >= 15 else 0) if observed else None,
                decode=55 if ready else None,
                last_n=96 if ready else None,
                last_tps=58.6 if ready else None,
                last_seconds=1.77 if ready else None,
                last_age=round(u - 8) if ready else None,
                queued=0,
                stamp=stamp,
                version=int((t + i * 14) // 26) + 1,
                progress=round(pct, 3) if loading else None,
            )
        )
        if reading:
            node = nodes[-1]
            node.update(input_done=processed, input_reused=80, input_capacity=65536)
            if u >= 10.5:
                node.update(input_step_s=0.5, input_step_rate=1024 if u % 1 < 0.5 else 0)
            if u >= 12:
                node.update(input_span_s=2, input_span_rate=512)
    links = [
        dict(
            up=True,
            tx=(1.1 + math.cos(t)) * 16000000,
            rx=(1.4 + math.sin(t)) * 52000000,
            speed=200000,
        ),
        dict(up=True, tx=11680, rx=8960, speed=200000),
    ]
    return dict(
        ts=stamp,
        nodes=nodes,
        links=links,
        demo=True,
        usage=dict(
            n=32,
            agents=24,
            replays=2,
            failures=1,
            age=int(t % 6),
            median=0.93,
            p95=3.19,
            channels=dict(
                agent=dict(
                    n=24, measured=23, age=int(t % 7), latest=[1_428, 92], total=[35_019, 2_117]
                ),
                ask=dict(n=2, measured=2, age=85, latest=[36, 7], total=[72, 14]),
                api=dict(n=6, measured=6, age=31, latest=[513, 19], total=[2_108, 204]),
            ),
        ),
    )
