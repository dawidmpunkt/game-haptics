#!/usr/bin/env python3
"""WWHD event tap -> Steam Controller (2026): UDP JSON events -> preset -> workstation HapticEngine.

Usage (toolbox `haptics`, numpy needed):
  bridge.py [--port 47800] [--dry] [--dev /dev/hidrawN] [--map bridge_map.tsv] [--max-dist 3000] [-v]
  bridge.py --probe [preset]     play one preset, report the controller's acknowledgement, exit
Game side: WWHD_HAPTIC_UDP=127.0.0.1:47800 (wwhd-recomp-mods branch haptics-events).
Don't run while another tool writes to the controller (e.g. `measure padpcm`). Steam may send its own haptics.

Event -> key (first match in bridge_map.tsv):
  kind 0/7 sound    snd:<NAME>@<ground>, snd:<NAME>, snd:<class> name/class/spatial from catalog/event_table.tsv (decomp, static)
  kind 30 action    act:<NAME>, act:<group> catalog/link_proc.tsv (decomp, static)
  kind 10/11/12     vib:shock / vib:quake / vib:quake_custom; kind 13 releases the quakes
  kind 8 hit        hit:link | hit:link_kill | hit:on_link | hit:other (cc_at_check; gain x damage)
  kind 40 env       no play: rain / wind effects (ENV_KEYS) take drive + wind direction from it (hook K)
Own ideas: a looping sound is re-sent every game step -> it triggers once (hold: kept alive until the
re-sends stop); the same preset within --dedupe-ms plays once (a landing gives an action + a sound);
world sounds use the camera-relative direction as a left/right balance on top of the preset's own layer positions
(--pan-law equal_power|constant_sum; presets with "directional": "sweep" are mirrored / centred instead); everything
else plays as designed. bridge_map "y" = optional height override (empty = the preset's positions).
--dedupe on|direction|off: the same preset within --dedupe-ms plays once (direction: only from the same side).
Volume: seStart's vol is 1.0 for all sounds -> gain from the distance instead (curve by the SC session).
A Link action's held effect (spin charge, pushing) ends with the next action. Preset "-" = no effect.
Onboard gate (user 2026-11-18: "boat haptics only when Link is on a boat sailing"): presets in ONBOARD play only while
Link's current action is in the "boat" group (SHIP_*); all their sounds share one held effect; leaving the group
releases it. --log FILE writes every received event (JSON lines, + sound name) for checking against the game. Own code.
"""
import argparse, csv, json, math, socket, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = HERE / "catalog"
REPO = HERE.parents[1]  # game-haptics root (workstation/)

VIB_KEY = {10: "vib:shock", 11: "vib:quake", 12: "vib:quake_custom"}
SOUND_KINDS = (0, 7)  # 0 = JAIZelBasic::seStart, 7 = JAIZelAnime::startAnimSound (animation sounds:
#                       Link's footsteps etc. never reach seStart; "info" = ground type mMapInfo)
HIT_KEYS = ("hit:link", "hit:link_kill", "hit:on_link", "hit:other")  # kind 8 = cc_at_check (game hook C)
# hook K (kind 40): map keys whose effects take their drive (and wind: direction) from the environment state
ENV_KEYS = {"snd:rain_weather": "rain", "snd:JA_SE_ATM_RAIN_HARD": "rain", "snd:wind": "wind", "act:glide": "wind"}
RAIN_MAX = 250.0  # mRainCount at full rain [assumption, clamped]
ONBOARD = {"boat": "boat"}  # preset -> Link action group that must be current


def load_tables(catalog=CATALOG):
    sounds, procs = {}, {}
    with (catalog / "event_table.tsv").open() as f:
        for r in csv.DictReader(f, delimiter="\t"):
            sounds[int(r["hex"], 16)] = (r["class"], r["haptic"], r["spatial"] == "1", r["name"])
    with (catalog / "link_proc.tsv").open() as f:
        for r in csv.DictReader(f, delimiter="\t"):
            procs[int(r["id"])] = (r["name"], r["group"])
    return sounds, procs


# focus-scheduler columns of bridge_map.tsv (see its header); defaults for rows without them
MIX_COLS = ("cat", "meta", "type", "freq", "prio")
MIX_VALUES = {"cat": ("player", "enemy", "ambient", "world", "status"), "meta": ("direct", "indirect", "immersion", "music"),
              "type": ("static", "loop", "dynamic"), "freq": ("showcase", "high", "med", "low"), "prio": ("G", "P0", "P1", "P2")}
MIX_DEFAULTS = {"cat": "world", "meta": "immersion", "type": "static", "freq": "med", "prio": "P2"}


def load_map(path=HERE / "bridge_map.tsv"):
    m = {}
    with Path(path).open() as f:
        for r in csv.DictReader((ln for ln in f if not ln.startswith("#")), delimiter="\t"):
            y = (r.get("y") or "").strip()
            m[r["key"]] = {"preset": r["preset"], "mode": r["mode"], "y": float(y) if y else None,
                           "hold_s": float(r["hold_s"]),
                           **{c: (r.get(c) or MIX_DEFAULTS[c]).strip() for c in MIX_COLS}}
    return m


class Router:
    """Pure event logic: route(ev, now) / tick(now) -> actions
    ("play", tag, row, pos, gain) with pos (pan, y): pan -1..1 from the camera direction (world sounds) else None,
    y = the map's height override or None; gain from the distance (world sounds) else 1;
    ("release", tag)."""

    def __init__(self, sounds, procs, mapping, max_dist=3000.0, dedupe_ms=60.0, hold_gap_s=0.3, dedupe="direction"):
        self.sounds, self.procs, self.map = sounds, procs, mapping
        self.dedupe = dedupe  # on | direction (default: only repeats from the same side) | off
        self.max_dist, self.dedupe_s, self.hold_gap_s = max_dist, dedupe_ms / 1000, hold_gap_s
        self.last_step = {}     # sound id -> last step seen (loop detection)
        self.holds = {}         # tag -> last seen (wall time)
        self.last_play = {}     # preset -> (wall time, pan)
        self.timers = []        # (due, tag): releases of one-shot plays
        self.link_group = None  # group of Link's current action (None until the first action event)
        self.env = {}           # hook K: {"rain": 0..1, "wind": 0..1, "wind_pan": -1..1 | None}

    def key(self, ev):
        k = ev["kind"]
        if k in SOUND_KINDS:
            c = self.sounds.get(ev["id"])
            if not c:
                return None, False
            surf = f"snd:{c[3]}@{ev['info']}" if ev.get("info") is not None else None
            if surf in self.map:  # one sound on one ground type (kind 7 info = mMapInfo), e.g. steps on sand
                return surf, c[2]
            key = f"snd:{c[3]}" if f"snd:{c[3]}" in self.map else f"snd:{c[0]}"  # one sound before its class
            return key, c[2]
        if k == 8:  # a hit: who hit whom (world event: direction + distance from the target)
            if ev.get("on_link"):
                key = "hit:on_link"
            elif ev.get("by_link"):
                key = "hit:link_kill" if ev.get("dead") else "hit:link"
            else:
                key = "hit:other"
            return (key if key in self.map else None), True
        if k == 30:
            name, group = self.procs.get(ev["proc"], (None, None))
            for key in (f"act:{name}", f"act:{group}"):
                if key in self.map:
                    return key, False
            return None, False
        return VIB_KEY.get(k), False

    def route(self, ev, now):
        out = []
        if ev["kind"] == 40:  # environment state (hook K): no play, live effects follow it
            rel = ev.get("rel")
            h = math.hypot(rel[0], rel[2]) if rel else 0.0
            self.env = {"rain": min(1.0, max(0.0, ev.get("rain", 0) / RAIN_MAX)),
                        "wind": min(1.0, max(0.0, float(ev.get("wind", 0.0)))),
                        "wind_pan": -rel[0] / h if h > 1.0 else None}  # rel = where it blows to: felt from the other side
            return [("env", dict(self.env))]
        if ev["kind"] == 13:  # StopQuake
            for tag in [t for t in self.holds if t.startswith("vib:")]:
                del self.holds[tag]
                out.append(("release", tag))
            return out
        if ev["kind"] == 30:  # a new Link action ends the held effect of the previous one
            self.link_group = self.procs.get(ev["proc"], (None, None))[1]
            for tag in [t for t in self.holds if t.startswith("act:")
                        or (t.startswith("onboard:") and ONBOARD[t[8:]] != self.link_group)]:
                del self.holds[tag]
                out.append(("release", tag))
        key, world = self.key(ev)
        row = self.map.get(key)
        if not row or row["preset"] == "-":  # "-" = explicitly no effect
            return out
        tag = key
        need = ONBOARD.get(row["preset"])
        if need and self.link_group != need:  # e.g. boat sounds while Link is not on his boat
            return out
        if ev["kind"] in SOUND_KINDS:
            tag = f"onboard:{row['preset']}" if need else f"{key}#{ev['id']:X}"
            prev, self.last_step[ev["id"]] = self.last_step.get(ev["id"]), ev["step"]
            if prev is not None and 0 <= ev["step"] - prev <= 2:  # loop re-send
                if tag in self.holds:
                    self.holds[tag] = now
                return out
        if row["mode"] == "hold" and tag in self.holds:
            self.holds[tag] = now
            return out
        pan, gain = None, 1.0  # body / no direction: the preset plays as designed (hit_left keeps its side)
        rel = ev.get("rel")
        if world and rel:
            x, y, z = rel
            d = math.sqrt(x * x + y * y + z * z)
            if d > self.max_dist:
                return out
            h = math.hypot(x, z)
            pan = x / h if h > 50 else 0.0  # at the camera (rain): centred
            # distance gain: SC session's curve (OpenAL "inverse distance clamped" idea, their numbers)
            gain = min(1.0, max(0.15, 500.0 / max(d, 500.0)))
        if ev["kind"] == 8:  # hit strength from the game's damage value [own scaling, tune]
            gain *= min(1.0, 0.6 + 0.2 * ev.get("damage", 0))
        p = row["preset"]
        t_last, pan_last = self.last_play.get(p, (-1e9, None))
        if self.dedupe != "off" and now - t_last < self.dedupe_s:
            same_side = (pan is None and pan_last is None) or (
                pan is not None and pan_last is not None and abs(pan - pan_last) < 0.5)
            if self.dedupe == "on" or same_side:
                return out
        self.last_play[p] = (now, pan)
        out.append(("play", tag, row, (pan, row["y"]), gain))
        if row["mode"] == "hold":
            self.holds[tag] = now
        else:
            self.timers.append((now + row["hold_s"], tag))
        return out

    def tick(self, now):
        out = [("release", t) for d, t in self.timers if d <= now]
        self.timers = [(d, t) for d, t in self.timers if d > now]
        for tag in [t for t, seen in self.holds.items()
                    if t.startswith(("snd:", "onboard:")) and now - seen > self.hold_gap_s]:
            del self.holds[tag]
            out.append(("release", tag))
        return out


def open_engine(dev=None, dry=False, pad_eq_cap=0.0):
    sys.path.insert(0, str(REPO))
    from workstation import sc2026 as sc
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine
    sink = sc.open_sink(dev, dry=dry)
    eng = HapticEngine(sink)
    if pad_eq_cap:  # opt-in: no pad EQ boost below this (VIBRATION_SOURCES.md §8, round 4)
        eng.s.eq_pad_low_cap_hz = pad_eq_cap
        eng.rebuild_eq()
    eng.start()
    return sink, eng, load_presets()


def env_follow(tag, e, env):
    """Rain / wind effects take drive (and wind its L/R) from the environment state (hook K)."""
    what = ENV_KEYS.get(tag.split("#")[0])
    if not what or what not in env:
        return
    e.drive = env[what]
    if what == "wind" and env.get("wind_pan") is not None and e.pos_override is None:
        e.pan = env["wind_pan"]


def apply(acts, eng, presets, live, verbose=False, pan_law="equal_power", env=None):
    """Router actions -> engine. live: tag -> playing EffectInst. Returns the number of plays."""
    n = 0
    for act in acts:
        if act[0] == "env":
            for tag, e in live.items():
                env_follow(tag, e, act[1])
            continue
        if act[0] == "play":
            _, tag, row, pos, gain = act
            if tag in live:
                live[tag].release()
            e = eng.play(presets[row["preset"]], gain=gain)
            e.mix = {c: row[c] for c in MIX_COLS if c in row} or None  # focus scheduler (engine Settings.mix)
            pan, y = pos
            if pan is None and y is not None:  # body event: pinned centre at the map height (old feel)
                e.pos_override = (0.0, y)
            else:  # directional source: balance over the preset's own positions, height kept
                e.pan = pan
            e.pan_law = pan_law
            env_follow(tag, e, env or {})
            live[tag] = e
            n += 1
            if verbose:
                print(f"play {tag:28} {row['preset']:16} pan/y {pos} gain {gain:.2f}")
        elif act[1] in live:
            live.pop(act[1]).release()
            if verbose:
                print(f"release {act[1]}")
    return n


def probe(name, dev=None, dry=False):
    """Play one preset on the controller (dry: log sink); ok = no write errors and status reports."""
    sink, eng, presets = open_engine(dev, dry)
    sink.status_counts.clear()
    sent, write = {}, sink.write

    def counting_write(rep):  # count what really goes to the controller, by report id
        sent[f"{rep[0]:#04x}"] = sent.get(f"{rep[0]:#04x}", 0) + 1
        write(rep)
    sink.write = counting_write
    e = eng.play(presets[name])
    time.sleep(0.3)
    e.release()
    time.sleep(0.4)
    eng.stop()
    counts, errors = dict(sink.status_counts), sink.errors
    sink.close()
    ok = errors == 0 and (dry or sum(counts.values()) > 0) and sum(sent.values()) > 0
    print(f"probe {name} on {getattr(sink, 'path', '?')}: reports sent {sent}, write errors {errors}, "
          f"controller status {counts} -> {'OK' if ok else 'FAIL'}")
    return ok


SETTINGS = Path.home() / ".config" / "wwhd-haptics.json"  # user settings that survive restarts (intensity)


def load_settings(path=SETTINGS):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def save_settings(d, path=SETTINGS):
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(d, indent=1) + "\n")
    except OSError as ex:
        print(f"bridge: settings not saved ({ex})")


def control(ev, eng, settings, path=SETTINGS):
    """Control message (VR menu / haptics_ctl.py) on the event port: {"cmd": "haptics", "intensity": 0..1} or
    {"cmd": "haptics", "step": +-0.1}; focus mixer: {"cmd": "haptics", "mix": true|false} / {"slots": 1..4}.
    Returns True if ev was a control message."""
    if ev.get("cmd") != "haptics":
        return False
    if "mix" in ev or "slots" in ev:
        if "mix" in ev:
            eng.s.mix = settings["mix"] = bool(ev["mix"])
        if "slots" in ev:
            eng.s.mix_slots = settings["mix_slots"] = min(4, max(1, int(ev["slots"])))
        save_settings(settings, path)
        print(f"bridge: focus mixer {'on' if eng.s.mix else 'off'}, {eng.s.mix_slots} slots")
        return True
    v = ev["intensity"] if "intensity" in ev else eng.s.intensity + float(ev.get("step", 0.0))
    eng.s.intensity = settings["intensity"] = round(min(1.0, max(0.0, float(v))), 3)
    save_settings(settings, path)
    print(f"bridge: haptics intensity {eng.s.intensity:.2f}")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47800)
    ap.add_argument("--dev")
    ap.add_argument("--dry", action="store_true", help="no controller, log only")
    ap.add_argument("--map", default=str(HERE / "bridge_map.tsv"))
    ap.add_argument("--max-dist", type=float, default=3000.0)
    ap.add_argument("--probe", nargs="?", const="parry_perfect")
    ap.add_argument("--pan-law", choices=("equal_power", "constant_sum"), default="equal_power",
                    help="direction balance: equal_power (+3 dB loud side) or constant_sum (no boost)")
    ap.add_argument("--dedupe", choices=("on", "direction", "off"), default="direction",
                    help="same preset within --dedupe-ms: on = play once, direction = once per side, off = every time")
    ap.add_argument("--dedupe-ms", type=float, default=60.0)
    ap.add_argument("--pad-eq-cap", type=float, nargs="?", const=140.0, default=0.0, metavar="HZ",
                    help="no pad EQ boost below HZ (default off; bare flag = 140 Hz): lower pad peaks, -1..-3 dB on pads")
    ap.add_argument("--intensity", type=float, help="haptics intensity 0..1 (saved; default: last value or 1)")
    ap.add_argument("--mix", choices=("on", "off"), help="focus mixer (saved; default: last value or off)")
    ap.add_argument("--slots", type=int, help="focus mixer: effects felt at once (saved; default: last value or 2)")
    ap.add_argument("-v", action="store_true", help="print every play/release")
    ap.add_argument("--log", help="append every received event (JSON lines, with the sound name) to this file")
    a = ap.parse_args(argv)
    if a.probe:
        return 0 if probe(a.probe, a.dev, a.dry) else 1
    sounds, procs = load_tables()
    mapping = load_map(a.map)
    sink, eng, presets = open_engine(a.dev, a.dry, a.pad_eq_cap)
    missing = {r["preset"] for r in mapping.values()} - presets.keys() - {"-"}
    if missing:
        sys.exit(f"bridge_map: unknown presets {sorted(missing)}")
    router = Router(sounds, procs, mapping, a.max_dist, a.dedupe_ms, dedupe=a.dedupe)
    settings = load_settings()
    if a.intensity is not None:
        settings["intensity"] = min(1.0, max(0.0, a.intensity))
        save_settings(settings)
    eng.s.intensity = settings.get("intensity", 1.0)
    if a.mix is not None or a.slots is not None:
        control({"cmd": "haptics", **({"mix": a.mix == "on"} if a.mix else {}),
                 **({"slots": a.slots} if a.slots else {})}, eng, settings)
    eng.s.mix = bool(settings.get("mix", False))
    eng.s.mix_slots = int(settings.get("mix_slots", 2))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", a.port))
    s.settimeout(0.02)
    live, n_ev, n_play = {}, 0, 0
    logf = open(a.log, "a") if a.log else None
    print(f"bridge: UDP {a.port} -> {getattr(sink, 'path', 'dry')}, {len(mapping)} mappings, pan {a.pan_law}, "
          f"dedupe {a.dedupe}, pad EQ cap {a.pad_eq_cap or 'off'}, intensity {eng.s.intensity:.2f}, "
          f"focus mixer {'on' if eng.s.mix else 'off'} ({eng.s.mix_slots} slots)")
    try:
        while True:
            now = time.perf_counter()
            acts = router.tick(now)
            try:
                ev = json.loads(s.recv(4096))
                if control(ev, eng, settings):
                    continue
                n_ev += 1
                if logf:
                    c = sounds.get(ev.get("id")) if ev.get("kind") in SOUND_KINDS else None
                    pr = procs.get(ev.get("proc")) if ev.get("kind") == 30 else None
                    logf.write(json.dumps(dict(ev, t=round(now, 3), name=(c or pr or [None])[-1 if c else 0])) + "\n")
                acts += router.route(ev, now)
            except socket.timeout:
                pass
            n_play += apply(acts, eng, presets, live, a.v, a.pan_law, router.env)
    except KeyboardInterrupt:
        pass
    finally:
        eng.stop()
        if logf:
            logf.close()
        print(f"bridge: {n_ev} events, {n_play} plays, write errors {sink.errors}")
        sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
