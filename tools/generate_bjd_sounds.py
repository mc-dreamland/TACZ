"""Synthesize every Bujidao gun sound and pin the result in assembly_sources.json.

The palette follows Borderlands' manufacturer archetypes; nothing is sampled. Everything is
built from noise and struck-steel resonances: pure tones and pitch sweeps read as toys, and
parts that ring instead of clacking read as chimes.
Handling sounds take their event times from the pack's animation keyframes, so rerun this
after retiming a draw, reload or bolt clip. Requires numpy and an ffmpeg with libvorbis.
"""
import functools
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import wave
import zlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACK = ROOT / "src/main/resources/assets/tacz/custom/tacz_bjd_gun"
AUDIO = PACK / "assets/bujidao/tacz_sounds"
COMMON = PACK / "assets/tacz/tacz_sounds"  # engine defaults every gun falls back to: tacz:dry_fire ...
SR = 48000

MAGAZINE_GUNS = ("ar_01", "ar_02", "hg_01", "sr_01", "sr_02", "sr_03", "sr_04")
GUNS = MAGAZINE_GUNS + ("hg_03", "sg_01", "sg_02")
# Pitch of the gun's own body when it is knocked: lower means heavier.
HEFT = {"ar_01": 620, "ar_02": 780, "hg_01": 1100, "hg_03": 1000, "sg_01": 520,
        "sg_02": 480, "sr_01": 700, "sr_02": 600, "sr_03": 560, "sr_04": 440}
# (impact weight, pitch of the metallic ring on a critical hit)
FEEL = {"ar_01": (.85, 2093), "ar_02": (.8, 2349), "hg_01": (1, 1976), "hg_03": (1.1, 1760), "sg_01": (.75, 1568),
        "sg_02": (.8, 1397), "sr_01": (.7, 2637), "sr_02": (.7, 1865), "sr_03": (1.3, 1661), "sr_04": (1.5, 1319)}
# reload_empty: when the hand pulls the charging part back and when it slams home.
# The packs animate no bolt bone, so these are read off the hand and root tracks.
CHARGE = {"ar_01": (2.25, 2.44), "ar_02": (2.50, 2.64), "hg_01": (2.34, 2.48), "sr_01": (2.21, 2.33),
          "sr_02": (2.21, 2.33), "sr_04": (None, 2.13)}
# crack=(gain, highpass, decay) body=(gain, low, high, decay) thump=(gain, low, high, decay)
# tail=(gain, reverb time, low, high, predelay) steel=(pitch, ring, gain) echo=((delay, gain), ...)
BLAST = {
    # Vladof-style AK: gritty mid bark, short enough to stay distinct at 600 RPM.
    "ar_01": dict(seconds=.55, crack=(1.2, 2500, .004), body=(1, 180, 5000, .04), thump=(2, 55, 160, .035),
                  tail=(.35, .45, 150, 4500, .02), grit=2.5, steel=(1500, .035, .24)),
    # Dahl-style carbine: tight and crisp.
    "ar_02": dict(seconds=.42, crack=(1.3, 3200, .003), body=(.9, 350, 7000, .026), thump=(1.5, 75, 200, .025),
                  tail=(.3, .32, 300, 6500, .015), grit=2, steel=(2100, .025, .2)),
    # Torgue-style magnum pistol: meaty thud.
    "hg_01": dict(seconds=.6, crack=(1.2, 2200, .004), body=(1, 220, 5500, .045), thump=(2.4, 60, 180, .045),
                  tail=(.35, .5, 200, 4800, .025), grit=2.5, steel=(1800, .03, .22)),
    # Jakobs revolver: boom, canyon slapback, ringing barrel.
    "hg_03": dict(seconds=1.3, crack=(1.2, 1800, .005), body=(1, 150, 4500, .06), thump=(2, 50, 160, .06),
                  tail=(.42, 1.1, 120, 3800, .03), grit=2.5, steel=(1200, .07, .22), echo=((.13, .12),)),
    # Bandit-style pump gun: wide, dirty boom.
    "sg_01": dict(seconds=1.3, crack=(1.1, 1500, .006), body=(1, 100, 3800, .075), thump=(2.2, 45, 140, .07),
                  tail=(.42, .9, 90, 3200, .03), grit=3, steel=(800, .05, .2)),
    # Jakobs double barrel: the biggest report in the pack.
    "sg_02": dict(seconds=1.7, crack=(1.1, 1300, .007), body=(1, 80, 3400, .09), thump=(2.4, 42, 130, .09),
                  tail=(.5, 1.4, 80, 2800, .035), grit=3, steel=(700, .09, .2), echo=((.16, .12),)),
    # Jakobs bolt-action: supersonic snap rolling off into the distance.
    "sr_03": dict(seconds=2.0, crack=(1.4, 2600, .004), body=(1, 200, 6000, .05), thump=(1.8, 50, 170, .06),
                  tail=(.5, 1.8, 150, 4200, .04), grit=2.5, steel=(1300, .08, .2), echo=((.19, .13), (.41, .07))),
    # Hyperion-style .50: sub-heavy slam with a long steel ring; the carrier is added in shoot().
    "sr_04": dict(seconds=2.0, crack=(1.5, 2000, .005), body=(1, 120, 4800, .07), thump=(2.8, 40, 150, .1),
                  tail=(.5, 1.6, 90, 3400, .04), grit=3, steel=(900, .07, .22)),
}


# --- signal primitives -------------------------------------------------------------

def n(seconds):
    return max(1, int(round(seconds * SR)))


def t(seconds):
    return np.arange(n(seconds)) / SR


def norm(x, peak=1.0):
    return x * (peak / max(float(np.abs(x).max()), 1e-9))


def band(x, low=0.0, high=0.0, order=2):
    """Zero-phase Butterworth-shaped filter; shape noise with it before applying an envelope."""
    frequency = np.fft.rfftfreq(len(x), 1 / SR)
    gain = np.ones_like(frequency)
    if low:
        gain /= np.sqrt(1 + (low / np.maximum(frequency, 1e-9)) ** (2 * order))
    if high:
        gain /= np.sqrt(1 + (frequency / high) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def hiss(rng, seconds, low, high=0.0, order=2):
    return norm(band(rng.standard_normal(n(seconds)), low, high, order))


def decay(seconds, tau, attack=.0005):
    x = t(seconds)
    return np.minimum(1, x / attack) * np.exp(-x / tau)


def bell(seconds, peak=.5, sharp=2.0):
    """Swell that tops out at the given fraction of its length."""
    x = np.linspace(0, 1, n(seconds))
    return np.sin(np.pi * x ** (np.log(.5) / np.log(peak))) ** sharp


def drive(x, amount):
    return np.tanh(norm(x) * amount) / np.tanh(amount)


def mix(seconds, layers):
    """Sum (start time, signal, gain) layers into a buffer of fixed length."""
    out = np.zeros(n(seconds))
    for at, signal, gain in layers:
        start = int(round(at * SR))
        piece = signal[:max(0, len(out) - start)]
        out[start:start + len(piece)] += piece * gain
    return out


def space(x, rng, reverb_time, low, high):
    """Wet-only room tail: convolution with a decaying noise impulse response."""
    length = n(reverb_time * 1.5)
    impulse = band(rng.standard_normal(length), low, high) * np.exp(-6.9 * np.arange(length) / SR / reverb_time)
    size = len(x) + length
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(impulse, size), size)
    return wet / np.sqrt((impulse ** 2).sum())


# --- sound-making parts ------------------------------------------------------------

def metal(rng, pitch, ring, count=14):
    """Struck steel: dense inharmonic partials in beating pairs, the upper ones ringing as long as the lowest."""
    x = t(ring * 6)
    out, frequency = np.zeros(len(x)), pitch * rng.uniform(.96, 1.04)
    for _ in range(count):
        if frequency > 12000:
            break
        # -2 dB per octave keeps heavy parts from sounding like a tin can.
        envelope = rng.uniform(.5, 1) * (pitch / frequency) ** .35 * np.exp(-x / (ring * rng.uniform(.5, 1.3)))
        for detune in (1, 1 + rng.uniform(.004, .012)):
            out += envelope * np.sin(2 * np.pi * frequency * detune * x + rng.uniform(0, 2 * np.pi))
        frequency *= rng.uniform(1.22, 1.55)
    return norm(out * np.minimum(1, x / .0002))


def strike(rng, pitch, ring, seconds):
    """One damped contact: noise shaped by the part's broad resonance, with only a trace of pitch."""
    x = t(seconds)
    burst = norm(band(rng.standard_normal(len(x)), pitch * .6, min(pitch * 2.2, 4200)) * decay(seconds, ring, .0003))
    clank = sum(gain * np.exp(-x / (ring * .8)) * np.sin(2 * np.pi * min(pitch * ratio, 4200) * x + rng.uniform(0, 2 * np.pi))
                for ratio, gain in ((1, 1), (rng.uniform(1.6, 2.3), .6), (rng.uniform(2.9, 3.8), .35)))
    return burst + .3 * norm(clank * np.minimum(1, x / .0003))


def knock(rng, pitch, ring=.015, weight=0.0, air=.6):
    """Machined parts meeting: a dry clack that chatters once as the parts settle, plus an
    unpitched low thud for heavy parts. `ring` is the decay itself; keep it in milliseconds."""
    pitch = min(pitch, 3200) * rng.uniform(.94, 1.06)
    seconds = ring * 6 + .05
    layers = [(0, strike(rng, pitch, ring, seconds), 1),
              (rng.uniform(.007, .016), strike(rng, pitch * rng.uniform(.8, 1.25), ring * .7, seconds), rng.uniform(.25, .4)),
              (0, hiss(rng, .008, 1500, 5500) * decay(.008, .001, .0001), air * .7)]
    if weight:
        layers.append((0, hiss(rng, .15, pitch * .15, pitch * .7) * decay(.15, .035, .001), weight * 2))
    return mix(max(seconds, .15 if weight else 0), layers)


def scrape(rng, seconds, low, high, peak=.6):
    """Steel dragging over steel: band noise chopped into coarse stick-slip grains."""
    size = n(seconds)
    grain = np.abs(band(rng.standard_normal(size), 40, 320)) ** 1.5
    return norm(band(rng.standard_normal(size), low, min(high, 4200)) * bell(seconds, peak) * (.15 + grain / grain.max()))


def spring(rng, pitch, seconds=.14):
    """A spring shivering after its part lets go: fluttering mid-band noise."""
    x = t(seconds)
    flutter = .5 + .5 * np.sin(2 * np.pi * rng.uniform(70, 110) * x + rng.uniform(0, 6))
    return norm(band(rng.standard_normal(len(x)), pitch * .7, pitch * 1.5) * flutter * decay(seconds, seconds / 4, .002))


def swish(rng, seconds, low=250, high=2200, peak=.5):
    """Cloth and air as a hand or the whole gun moves."""
    return norm(band(rng.standard_normal(n(seconds)), low, high, 1) * bell(seconds, peak))


def pat(rng):
    """Palm closing on the gun."""
    return norm(band(rng.standard_normal(n(.08)), 140, 900) * decay(.08, .018, .002))


def hull(rng):
    """Shotgun shell seating: the brass head stopping against steel, the plastic body deadening it."""
    return knock(rng, 560, .012, .8, .35)


def zap(rng, seconds, buzz=120):
    """Electric arc: mains-rate gated hiss, sparse crackle and a rough buzz."""
    x = t(seconds)
    gate = 1 / (1 + np.exp(-9 * (np.sin(2 * np.pi * buzz * x + rng.uniform(0, 6)) - .15)))
    flicker = np.abs(band(rng.standard_normal(len(x)), 0, 45))
    arc = norm(band(rng.standard_normal(len(x)), 1800) * gate * (.3 + flicker / flicker.max()))
    sparks = norm(band((rng.random(len(x)) < 260 / SR) * rng.standard_normal(len(x)), 3000, 0, 1))
    hum = np.sin(2 * np.pi * buzz * 9 * x + 4 * np.sin(2 * np.pi * buzz * x))
    return norm(arc + sparks * .7 + hum * .15)


def flame(rng, seconds):
    """Burning gas: fluttering low roar under a thin hiss."""
    flutter = np.abs(band(rng.standard_normal(n(seconds)), 8, 30))
    roar = hiss(rng, seconds, 120, 1400, 1) * (.45 + flutter / flutter.max())
    return norm(roar + hiss(rng, seconds, 2800, 9000, 1) * .35)


def blast(rng, seconds, crack, body, thump, tail, grit, steel, echo=()):
    """Muzzle report: supersonic crack, saturated powder body, the gun's steel ringing,
    an unpitched pressure thump, then the space answering."""
    (crack_gain, crack_low, crack_tau), (body_gain, body_low, body_high, body_tau) = crack, body
    (thump_gain, thump_low, thump_high, thump_tau), (tail_gain, reverb_time, tail_low, tail_high, predelay) = thump, tail
    steel_pitch, steel_ring, steel_gain = steel
    # Only the airborne part excites the space; a reverberated thump turns the tail into rumble.
    air = mix(seconds, [
        (0, norm(band(rng.standard_normal(n(crack_tau * 8)), crack_low) * decay(crack_tau * 8, crack_tau, .0002)), crack_gain),
        (0, drive(band(rng.standard_normal(n(body_tau * 8)), body_low, body_high), grit) * decay(body_tau * 8, body_tau, .001), body_gain),
    ])
    layers = [(0, air, 1), (0, hiss(rng, thump_tau * 7, thump_low, thump_high) * decay(thump_tau * 7, thump_tau, .002), thump_gain),
              (0, metal(rng, steel_pitch, steel_ring), steel_gain),
              (predelay, space(air, rng, reverb_time, tail_low, tail_high), tail_gain)]
    layers += [(delay, band(air, 0, 1800, 1), gain) for delay, gain in echo]
    return mix(seconds, layers)


# --- animation timing --------------------------------------------------------------

def load(path):
    raw = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/',
                 lambda match: match[0] if match[0].startswith('"') else "", path.read_text("utf-8-sig"))
    return json.loads(raw)


@functools.cache
def clips(gun):
    return load(PACK / f"assets/bujidao/animations/{gun}.animation.json")["animations"]


def travel(gun, clip, bone, channel="position"):
    """(time, distance from the first keyframe) of one animated bone channel."""
    points = sorted((float(time), np.array(value["post"] if isinstance(value, dict) else value, float))
                    for time, value in clips(gun)[clip]["bones"][bone][channel].items())
    return [(time, float(np.linalg.norm(value - points[0][1]))) for time, value in points]


def magazine_cycle(gun, clip):
    """When the magazine unlatches, starts back from the pouch, meets the well and seats."""
    bone = next(name for name in clips(gun)[clip]["bones"] if re.fullmatch(r"motion_mag_mag\d*", name))
    track = travel(gun, clip, bone)
    far = max(distance for _, distance in track)
    moving = [index for index, (_, distance) in enumerate(track) if distance > .02 * far]
    back = max(time for time, distance in track if distance >= .9 * far)
    enter = min(time for time, distance in track if time > back and distance <= .3 * far)
    return track[moving[0] - 1][0], back, enter, track[moving[-1] + 1][0]


def swing_peak(gun):
    """When the drawn gun overshoots and stops in the hands."""
    for bone in ("root", "righthand"):  # AR-01 swings the hands and leaves root still
        track = travel(gun, "draw", bone, "rotation")
        if max(distance for _, distance in track) > 1:
            return max(track, key=lambda point: point[1])[0]


# --- sounds ------------------------------------------------------------------------

def shoot(rng, gun):
    if gun == "sr_01":  # Maliwan shock: an arc snapping to its target; overlaps into a crackle at 600 RPM.
        dry = mix(.34, [
            (0, hiss(rng, .03, 3000) * decay(.03, .003, .0002), .8),  # the arc striking
            (0, zap(rng, .2, 140) * decay(.2, .05, .002), 1),
            (0, hiss(rng, .2, 50, 160) * decay(.2, .04, .002), .5),  # air snapping shut behind it
            (0, metal(rng, 2400, .03), .18),  # emitter prongs
        ])
        return mix(.34, [(0, dry, 1), (.01, space(dry, rng, .25, 700, 7000), .35)])
    if gun == "sr_02":  # Maliwan incendiary: soft-edged gouts that overlap into a continuous roar.
        dry = mix(.65, [
            (0, flame(rng, .6) * decay(.6, .15, .035), 1),
            (0, hiss(rng, .3, 45, 130) * decay(.3, .08, .01), .8),
            (0, hiss(rng, .25, 3500, 0, 1) * decay(.25, .05, .02), .2),
        ])
        return mix(.65, [(0, dry, 1), (.02, space(dry, rng, .4, 100, 1500), .35)])
    spec = BLAST[gun]
    layers = [(0, blast(rng, **spec), 1)]
    if gun == "ar_01":  # carrier slamming, loose furniture rattling
        layers += [(.045, knock(rng, 1400, .014), .34), (.085, knock(rng, 950, .02, .5), .3), (.12, knock(rng, 2600, .008), .12)]
    elif gun == "ar_02":
        layers += [(.038, knock(rng, 2100, .01), .3), (.07, knock(rng, 1600, .012), .2)]
    elif gun == "hg_01":  # slide back and home
        layers += [(.055, knock(rng, 1500, .016, .4), .36), (.11, knock(rng, 1900, .012), .28)]
    elif gun == "hg_03":  # the hammer and cylinder as the muzzle comes down (shoot clip 0.22-0.31)
        layers += [(.21, knock(rng, 2600, .01), .2), (.26, knock(rng, 1700, .012), .16)]
    elif gun == "sg_01":  # shoot clip: fore-end back 0.14-0.28 while the hull flips out, home 0.28-0.46
        layers += [(.15, scrape(rng, .12, 500, 3500, .8), .32), (.27, knock(rng, 520, .03, .8), .55),
                   (.3, knock(rng, 1700, .008), .14),
                   (.34, scrape(rng, .11, 600, 4000, .8), .32), (.45, knock(rng, 640, .03, 1), .6)]
    elif gun == "sr_04":  # heavy carrier driven back and slamming home (shoot clip 0.10-0.30)
        layers += [(.09, knock(rng, 800, .025, .6), .34), (.11, scrape(rng, .09, 900, 6000, .5), .14),
                   (.21, knock(rng, 1000, .025, .8), .38)]
    return drive(mix(spec["seconds"], layers), 1.0)


def flesh(rng, gun):
    weight = FEEL[gun][0]
    flutter = .5 + .5 * np.abs(np.sin(2 * np.pi * 38 * t(.16)))
    layers = [
        (0, drive(band(rng.standard_normal(n(.2)), 250, 2200) * decay(.2, .022), 3), 1),
        (0, hiss(rng, .2, 60 / weight, 220 / weight) * decay(.2, .035 * weight, .001), 2.5),
        (.012, hiss(rng, .16, 1200, 5200, 1) * decay(.16, .04, .004) * flutter, .35),  # wet splat
        (0, hiss(rng, .01, 3000, 12000, 1) * decay(.01, .0015, .0001), .3),  # tick that reads through gunfire
    ]
    if gun == "sr_01":
        layers += [(.01, zap(rng, .14, 150) * decay(.14, .045, .002), .55)]
    elif gun == "sr_02":
        layers += [(.01, hiss(rng, .22, 3000, 11000, 1) * decay(.22, .07, .01), .5)]
    return mix(.26, layers)


def critical(rng, gun):
    """Critical hit: a crack, bone giving way and the round ringing off something hard."""
    weight, pitch = FEEL[gun]
    layers = [
        (0, hiss(rng, .08, 1800, 9000) * decay(.08, .007, .0002), .9),
        (0, hiss(rng, .15, 180 / weight, 700 / weight) * decay(.15, .025), 1.2),
        (.003, metal(rng, pitch, .09, 10), .45),
    ]
    if gun == "sr_01":
        layers += [(.01, zap(rng, .2, 150) * decay(.2, .06, .002), .5)]
    elif gun == "sr_02":
        layers += [(.01, flame(rng, .3) * decay(.3, .08, .01), .5)]
    dry = mix(.52, layers)
    return mix(.52, [(0, dry, 1), (.01, space(dry, rng, .35, 1500, 9000), .3)])


def draw(rng, gun):
    peak, heft = swing_peak(gun), HEFT[gun]
    layers = [
        (.03, swish(rng, peak + .04, 220, 2600, .65), .45),
        (peak * .45, knock(rng, heft * 2.4, .006), .1), (peak * .75, knock(rng, heft * 3.1, .005), .08),  # sling, loose parts
        (peak, knock(rng, heft, .025, .7), .8),  # the gun stops in the hands
        (peak + .11, pat(rng), .4),
    ]
    if gun == "ar_01":
        layers += [(peak + .17, knock(rng, 1700, .012), .25), (peak + .2, knock(rng, 1200, .015), .15)]
    elif gun in ("ar_02", "hg_01"):  # selector / safety
        layers += [(peak + .16, knock(rng, 3200 if gun == "ar_02" else 2400, .007), .3)]
    elif gun in ("hg_03", "sg_02", "sr_03"):  # Jakobs hammer coming back
        layers += [(peak + .14, knock(rng, 2500, .008), .3), (peak + .2, knock(rng, 1900, .012), .35)]
    elif gun == "sg_01":
        layers += [(peak + .15, knock(rng, 700, .02, .4), .25)]
    elif gun == "sr_01":  # coils waking up, a stray arc
        layers += [(.1, zap(rng, peak + .15, 100) * bell(peak + .15, .85), .14),
                   (peak + .12, zap(rng, .1, 150) * decay(.1, .035, .002), .3)]
    elif gun == "sr_02":  # igniter tick, pilot flame catching
        layers += [(peak + .08, knock(rng, 3400, .005), .25), (peak + .1, flame(rng, .25) * decay(.25, .06, .02), .4)]
    elif gun == "sr_04":  # the heavy bolt eased home
        layers += [(peak + .15, scrape(rng, .07, 900, 6000, .7), .2), (peak + .22, knock(rng, 900, .02, .5), .35)]
    return mix(clips(gun)["draw"]["animation_length"] + .12, layers)


def bolt_action(rng, lift, back, forward, lock):
    return [(lift, knock(rng, 2300, .008), .45), (lift + .02, scrape(rng, max(.04, back - lift - .03), 800, 4500, .8), .35),
            (back, knock(rng, 900, .02, .5), .8),
            (forward - .08, scrape(rng, .08, 900, 5000, .8), .35), (forward, knock(rng, 1000, .02, .7), .9),
            (lock, knock(rng, 1800, .012, .3), .6)]


def magazine_reload(rng, gun, clip):
    release, back, enter, seat = magazine_cycle(gun, clip)
    length, heft = clips(gun)[clip]["animation_length"], HEFT[gun]
    layers = [
        (.08, swish(rng, max(.15, release - .1)), .25),  # hand travels to the magazine
        (release, knock(rng, heft * 3, .008), .6),  # catch
        (release + .02, scrape(rng, .2, 900, 5200, .35), .4),  # magazine drags out of the well
        (release + .21, knock(rng, heft * 1.9, .012), .25),
        ((release + back) / 2 + .1, swish(rng, .3, 300, 2600), .22),  # swap at the pouch
        (enter - .02, knock(rng, heft * 1.6, .015, .3), .45),  # feed lips find the well
        (enter, scrape(rng, max(.06, seat - enter), 800, 4600, .8), .4),
        (seat, knock(rng, heft, .03, .9), 1),  # seated
        (seat + .01, spring(rng, heft * 1.6), .15),  # magazine spring taking up
        (seat + .035, knock(rng, heft * 2.6, .008), .5),  # catch re-engages
    ]
    home = None
    if clip == "reload_tactical":
        layers += [(seat + .11, pat(rng), .35), (length - .5, swish(rng, .3, 250, 2000), .2)]
    elif gun == "sr_03":  # the hand works the bolt: reload_empty right hand 2.02-2.43
        home = 2.39
        layers += bolt_action(rng, 2.02, 2.14, 2.28, home)
    else:
        pull, home = CHARGE[gun]
        if pull:
            layers += [(pull - .09, scrape(rng, .09, 700, 4000, .85), .3), (pull, knock(rng, heft * 1.5, .02, .5), .7)]
        layers += [(home - .03, scrape(rng, .03, 900, 5000, .5), .25), (home, knock(rng, heft * 1.25, .03, 1), .95),
                   (home + .01, spring(rng, heft * 1.8), .2)]  # return spring
    if home:
        layers += [(home + .1, swish(rng, .3, 250, 2000), .2)]
    if gun == "ar_01":  # AK rock-in: front lug first, then the lock
        layers += [(seat - .07, knock(rng, 900, .015, .4), .5)]
    elif gun == "sr_01":  # the spent cell's arc dies, the fresh one catches and arcs
        layers += [(release + .02, zap(rng, .25, 90) * decay(.25, .08, .002), .25),
                   (seat + .04, zap(rng, .3, 110) * bell(.3, .8), .22),
                   (seat + .05, zap(rng, .12, 150) * decay(.12, .04, .002), .35)]
        if home:
            layers += [(home, zap(rng, .18, 140) * decay(.18, .06, .002), .45)]
    elif gun == "sr_02":  # fuel canister venting; the pilot relights after an empty reload
        layers += [(release, hiss(rng, .12, 4000, 0, 1) * decay(.12, .04, .003), .4),
                   (seat + .02, hiss(rng, .18, 4000, 0, 1) * decay(.18, .06, .003), .35)]
        if home:
            layers += [(CHARGE[gun][0], knock(rng, 3400, .005), .3), (home, flame(rng, .35) * decay(.35, .09, .02), .5)]
    return mix(length, layers)


def revolver_reload(rng):
    """HG-03 reload clip (tactical and empty share one timeline): cylinder out 0.48-0.72, casings
    leave 0.79-1.34, speedloader seats 1.64-1.90, cylinder shut 2.22-2.42, hand home by 2.94."""
    return mix(3.2, [
        (.1, swish(rng, .36), .25),
        (.47, knock(rng, 3000, .007), .5),  # cylinder latch
        (.5, scrape(rng, .2, 700, 3800, .7), .25), (.71, knock(rng, 1300, .02, .5), .7),  # crane swings out and stops
        (.8, scrape(rng, .1, 1500, 6000, .7), .3), (.9, knock(rng, 2000, .01), .45),  # ejector rod
        *[(1.22 + .1 * index + rng.uniform(0, .05), knock(rng, rng.uniform(2200, 3000), .006), rng.uniform(.1, .22))
          for index in range(5)],  # casings reach the ground
        (1.4, swish(rng, .25, 300, 2600), .18),
        (1.64, scrape(rng, .18, 1200, 5000, .85), .25),
        *[(1.84 + .022 * index, knock(rng, 2300 + 150 * index, .007), .5) for index in range(3)],  # rounds drop home
        (2.05, knock(rng, 3100, .006), .25),  # loader let go
        (2.24, scrape(rng, .16, 700, 3800, .8), .25),
        (2.41, knock(rng, 1100, .025, .8), 1), (2.445, knock(rng, 2800, .008), .45),  # cylinder shut, latch
        (2.62, swish(rng, .3, 250, 2000), .2), (2.9, pat(rng), .3),
    ])


def pump(rng, back, home):
    """Fore-end racked back, then driven home."""
    return [(back - .17, scrape(rng, .17, 500, 3500, .85), .4), (back, knock(rng, 520, .03, .8), .85),
            (home - .14, scrape(rng, .14, 600, 4000, .85), .4), (home, knock(rng, 640, .03, 1), 1)]


def break_open(rng, shells):
    """SG-02 reload start, identical in both clips up to 1.48: barrels drop 0.11-0.40,
    ejectors throw the hulls 0.42-0.9, the first fresh shell travels 0.95-1.48."""
    layers = [
        (.02, swish(rng, .1), .2), (.1, knock(rng, 2600, .008), .5),  # top lever
        (.12, scrape(rng, .26, 300, 2400, .8), .35), (.39, knock(rng, 430, .03, 1), .9),  # hinge, barrels stop
        (.43, knock(rng, 900, .02, .5), .55),  # ejectors snap
        (1.0, swish(rng, .4, 250, 2400), .2),
    ]
    for shell in range(shells):  # hulls landing and skittering
        layers += [(.98 + .07 * shell + gap, knock(rng, 1700, .012, .3, .3), gain) for gap, gain in ((0, .28), (.13, .15), (.21, .08))]
    return mix(1.5, layers)


def room(build):
    """Handling sounds get a trace of close reflections; bone-dry clicks sound like a toy."""
    def built(rng):
        x = build(rng)
        return x + .12 * space(x, rng, .16, 300, 3500)[:len(x)]
    return built


def catalogue():
    """Sound name -> (builder, peak level). Offsets inside keyframe-triggered sounds are documented here."""
    sounds = {}
    for gun in GUNS:
        loudness = {"sr_01": .75, "sr_02": .7}.get(gun, .93)
        sounds[f"{gun}/shoot"] = (functools.partial(shoot, gun=gun), loudness)
        sounds[f"{gun}/hit"] = (functools.partial(flesh, gun=gun), .55)
        sounds[f"{gun}/headshot"] = (functools.partial(critical, gun=gun), .7)
        sounds[f"{gun}/equip"] = (room(functools.partial(draw, gun=gun)), .5)
    for gun in MAGAZINE_GUNS:
        for clip in ("reload_tactical", "reload_empty"):
            sounds[f"{gun}/{clip}"] = (room(functools.partial(magazine_reload, gun=gun, clip=clip)), .6)
    # bolt clip: hand reaches the handle 0.10, bolt back 0.27-0.35, forward by 0.53, handle down 0.67.
    sounds["sr_03/bolt"] = (room(lambda rng: mix(.95, bolt_action(rng, .12, .3, .52, .64) + [
        (.34, knock(rng, 2800, .006), .12), (.75, knock(rng, 3000, .005), .08)])), .6)  # case out, case on the ground
    sounds["hg_03/reload"] = (room(revolver_reload), .6)
    # reload_intro: the gun rolls over and the hand reaches the first shell (0.14-0.60).
    sounds["sg_01/reload_intro"] = (room(lambda rng: mix(.74, [
        (.05, swish(rng, .42), .35), (.3, knock(rng, 1250, .008), .12), (.56, knock(rng, 1500, .01, .2), .25)])), .45)
    # reload_intro_empty: fore-end back 0.20-0.40, shell into the port 0.83-1.07, fore-end home 1.46-1.62.
    sounds["sg_01/reload_intro_empty"] = (room(lambda rng: mix(2.0, pump(rng, .39, 1.61) + [
        (.05, swish(rng, .15), .2), (.5, swish(rng, .3), .2), (.86, scrape(rng, .18, 900, 4000, .8), .2),
        (1.06, hull(rng), .7), (1.7, swish(rng, .25), .2)])), .6)
    # Fired at 0.47 of reload_loop; the shell is fully in the tube 0.12 s later (clip 0.59).
    sounds["sg_01/reload_shell"] = (room(lambda rng: mix(.34, [
        (0, scrape(rng, .11, 900, 4200, .85), .35), (.115, hull(rng), 1),
        (.12, spring(rng, 900), .15), (.135, knock(rng, 2600, .007), .35)])), .6)  # magazine spring, shell stop
    # Fired at 0.06 of reload_end; the hand is back on the fore-end 0.36 s later (clip 0.43).
    sounds["sg_01/reload_end"] = (room(lambda rng: mix(.6, [
        (0, swish(rng, .34), .35), (.36, pat(rng), .6), (.38, knock(rng, 700, .02, .3), .2)])), .45)
    # Fired at 0.2 of the bolt clip; fore-end back at clip 0.43, home at 0.72.
    sounds["sg_01/pump"] = (room(lambda rng: mix(.8, pump(rng, .225, .515))), .6)
    sounds["sg_02/reload_tactical"] = (room(functools.partial(break_open, shells=1)), .6)
    sounds["sg_02/reload_empty"] = (room(functools.partial(break_open, shells=2)), .6)
    # Fired the instant a shell seats (reload clips 1.48 and 2.25).
    sounds["sg_02/reload_shell"] = (room(lambda rng: mix(.25, [(0, hull(rng), 1), (.03, knock(rng, 2200, .006), .2)])), .6)
    # Fired as the barrels start up (reload_tactical 1.70, reload_empty 2.47); they lock 0.18 s later.
    sounds["sg_02/reload_close"] = (room(lambda rng: mix(.5, [
        (0, scrape(rng, .17, 300, 2400, .85), .3), (.18, knock(rng, 480, .035, 1), 1),
        (.2, knock(rng, 1900, .01), .45)])), .6)  # lever snaps over
    return sounds


def kill_confirm(rng):
    """Played over the last hit: a deep, final punch with the room tail an ordinary hit lacks, then one
    lock clack. It starts 30 ms in so the hit's own transient lands first."""
    dry = mix(.4, [
        (.03, hiss(rng, .3, 45, 160) * decay(.3, .07, .003), 1.6),
        (.03, drive(band(rng.standard_normal(n(.1)), 250, 1600) * decay(.1, .015), 3), .55),
        (.15, knock(rng, 1500, .012, .4), .9),
    ])
    return mix(.75, [(0, dry, 1), (.015, space(dry, rng, .5, 150, 2500), .35)])


def common():
    """Sound name -> (builder, peak level) for the sounds all guns share."""
    return {
        # The trigger breaks and the striker lands on an empty chamber.
        "dry_fire": (room(lambda rng: mix(.2, [
            (0, knock(rng, 2600, .005), .35), (.018, knock(rng, 1700, .009, .25), 1), (.03, spring(rng, 1500, .08), .15)])), .5),
        # The selector lifts out of one detent, turns and drops into the next.
        "fire_select": (room(lambda rng: mix(.26, [
            (0, knock(rng, 2800, .005), .5), (.01, scrape(rng, .07, 1200, 4000, .5), .22),
            (.085, knock(rng, 1500, .011, .3), 1), (.1, spring(rng, 2000, .06), .1)])), .5),
        "kill": (kill_confirm, .65),
    }


# --- output ------------------------------------------------------------------------

def finish(x, peak):
    x[:24] *= np.linspace(0, 1, 24)
    x[-n(.02):] *= np.linspace(1, 0, n(.02))
    return norm(x, peak)


def encode(samples, target, folder):
    source = pathlib.Path(folder) / "sound.wav"
    with wave.open(str(source), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SR)
        out.writeframes((samples * 32767).astype("<i2").tobytes())
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-map_metadata", "-1", "-fflags", "+bitexact",
                    "-flags:a", "+bitexact", "-c:a", "libvorbis", "-q:a", "6", str(target)], check=True)


def main():
    path = PACK / "assembly_sources.json"
    manifest = json.loads(path.read_text("utf-8"))
    manifest["input_sha256"] = {name: digest for name, digest in manifest["input_sha256"].items() if not name.startswith("weapons/")}
    manifest.pop("temporary_audio_aliases", None)
    with tempfile.TemporaryDirectory() as folder:
        for root, sounds, pinned in ((AUDIO, catalogue(), "generated_audio_sha256"),
                                     (COMMON, common(), "generated_common_audio_sha256")):
            for stale in set(root.rglob("*.ogg")) - {root / (name + ".ogg") for name in sounds}:
                stale.unlink()
            for name, (build, peak) in sounds.items():
                encode(finish(build(np.random.default_rng(zlib.crc32(name.encode()))), peak), root / (name + ".ogg"), folder)
            manifest[pinned] = {name + ".ogg": hashlib.sha256((root / (name + ".ogg")).read_bytes()).hexdigest()
                                for name in sorted(sounds)}
            print(f"{len(sounds)} sounds written to {root.relative_to(ROOT).as_posix()}")
    # Minecraft's placeholder event for gun sounds must stay a real clip.
    shutil.copyfile(AUDIO / "ar_01/shoot.ogg", PACK / "assets/bujidao/sounds/gun_template.ogg")
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\r\n")


if __name__ == "__main__":
    main()
