#!/usr/bin/env python3
"""
Generates config/eyelash_corne.keymap.   Run:  python3 config/keymap.py
(`--check` exits non-zero instead of writing if the .keymap is out of date.)

The output is ordinary ZMK devicetree, laid out as

    // layer-index #defines   (L_DEFAULT, L_MIRROR_DEFAULT, ...)
    HEADER                    (pasted verbatim: includes, behaviors, ...)
    / { combos, conditional_layers, keymap }   <- generated from the grids
    FOOTER                    (pasted verbatim)

Everything inside a grid cell is pasted verbatim into the devicetree, so any
ZMK binding works (`&hms LALT A`, `&bt BT_SEL 0`, a macro #defined in HEADER).
The one convenience: a cell without an `&` in it becomes `&kp <cell>`.


THE GRID
--------
Each layer is given as two halves, right then left, each drawn as it looks
from above. A half is 5 rows of 9 `|`-separated cells, then a thumb row of 5:

    K  h  K  h  K  h  K  h  K       K = key
    v  s  v  s  v  s  v  s  v       h = chord of the keys left+right of it
    K  h  K  h  K  h  K  h  K       v = chord of the keys above+below it
    v  s  v  s  v  s  v  s  v       s = chord of the 4 keys kitty-corner to it
    K  h  K  h  K  h  K  h  K
    T  h  T  h  T                   T = thumb key, h = chord of adjacent thumbs

Empty key cell   -> the layer's `fill` (default &trans).
Empty chord cell -> no chord on this layer of its own; it inherits the chord
                    from the first layer (see "Chords" below).
Write `&none` in a chord cell to make a chord dead on one layer.
Lines that are blank or start with `//` are ignored.


HOW THE C SIDE WORKS (and so what this script emits)
----------------------------------------------------
Chords.  A ZMK combo is keyed on physical key positions, not on layers. Its
`layers = <...>` property limits it to firing when the *highest* active layer
is one of those listed. So a chord cell on layer X becomes a combo with
`layers = <X>`, which behaves like a key on layer X (one difference: combos
have no `&trans`; when the combo is not listed for the top layer, it simply
doesn't exist and the keys type normally). This script resolves inheritance
at generation time instead: every layer with inherit_chords=True gets the
first layer's chords wherever its own chord cell is blank. Layers that end up
with the same binding on the same chord are merged into one combo.

Mirroring.  For every Layer with mirror=True, a mirror_<name> layer is made
by swapping each key and chord with its left/right twin (the outer pinky
column swaps with the other outer pinky column, the outer thumb with the
other outer thumb, ...). Bindings are copied unchanged, so a home-row mod
moves with its letter; because the home-row mods are the same on both hands,
each finger keeps its mod.

Layer order.  ZMK layers are numbered by position in the keymap and a higher
number wins. This script orders them: mirrored layers as listed, then their
mirrors in the same order, then mirror=False layers. Refer to them in cells
with the generated macros, e.g. `&lt L_LOWER TAB`, `&mo L_MIRROR_DEFAULT`.

Getting into the mirror.  Hold space -> `&mo L_MIRROR_DEFAULT` (the mirror of
the first layer). To get "mirror of lower" without lower's keys knowing about
mirroring, the script emits a ZMK conditional layer for each other mirrored
layer X:

    if-layers = <L_MIRROR_DEFAULT L_X>;  then-layer = <L_MIRROR_X>;

i.e. "space-mirror is on AND X is on => also turn on mirror_X". Since
mirror_X is numbered above both, it wins. This works in either press order:
  - space then lower:  mirror_default is on; its thumbs are default's thumbs
                       mirrored, so a thumb's &lt L_LOWER turns lower on ->
                       the conditional turns mirror_lower on.
  - lower then space:  lower's space key is &spc L_MIRROR_DEFAULT -> same.
Releasing either key turns mirror_X off again. Inside a mirror layer the thumb
layer-taps still say L_LOWER/L_RAISE (they're copies); the conditional layers
are what translate them, so the grids never have to mention mirror layers
except on the space key.

Positions that are not physically on this board (the outer columns and the
centre cluster of the 48-position matrix) are always &none.
"""

import sys
from pathlib import Path

OUT = Path(__file__).with_name("eyelash_corne.keymap")

# ---------------------------------------------------------------------------
# Verbatim devicetree
# ---------------------------------------------------------------------------

HEADER = r"""
#define ZMK_POINTING_DEFAULT_MOVE_VAL 1200  // 600
#define ZMK_POINTING_DEFAULT_SCRL_VAL 25   // 10

#include <input/processors.dtsi>
#include <zephyr/dt-bindings/input/input-event-codes.h>
#include <behaviors.dtsi>
#include <behaviors/runtime-sensor-rotate.dtsi>
#include <dt-bindings/zmk/bt.h>
#include <dt-bindings/zmk/keys.h>
#include <dt-bindings/zmk/outputs.h>
#include <dt-bindings/zmk/pointing.h>
#include <dt-bindings/zmk/rgb.h>

&mmv_input_listener { input-processors = <&zip_xy_scaler 2 1>; };

&msc_input_listener { input-processors = <&zip_scroll_scaler 2 1>; };

&msc {
    acceleration-exponent = <1>;      // 0
    time-to-max-speed-ms = <100>;     // 300
    delay-ms = <0>;                   // 0
};

&mmv {
    time-to-max-speed-ms = <500>;
    acceleration-exponent = <1>;
    trigger-period-ms = <16>;
};

&soft_off { hold-time-ms = <2000>; };

/ {
    behaviors {
        hmf: home_row_mod_fast {
            compatible = "zmk,behavior-hold-tap";
            #binding-cells = <2>;
            flavor = "balanced";
            require-prior-idle-ms = <125>;
            tapping-term-ms = <280>;
            quick-tap-ms = <175>;
            bindings = <&kp>, <&kp>;
        };
        hms: home_row_mod_slow {
            compatible = "zmk,behavior-hold-tap";
            #binding-cells = <2>;
            flavor = "balanced";
            require-prior-idle-ms = <125>;
            tapping-term-ms = <280>;
            quick-tap-ms = <175>;
            bindings = <&kp>, <&kp>;
        };
        td0: td0 {
            compatible = "zmk,behavior-tap-dance";
            display-name = "Shift/Caps Lock Tap Dance";
            #binding-cells = <0>;
            bindings = <&kp LEFT_SHIFT>, <&kp CAPS>;
        };
        unlock_combo: behavior_unlock_combo {
            compatible = "zmk,behavior-hold-tap";
            display-name = "Unlock Combo";
            #binding-cells = <2>;
            flavor = "hold-preferred";
            tapping-term-ms = <5000>; // 5-second hold
            bindings = <&to>, <&kp>;
        };
        // hold: &mo <param1>, tap: space (underscore when shifted). param2 is ignored.
        spc: spc {
            compatible = "zmk,behavior-hold-tap";
            label = "SPACE_HOLD_TAP";
            #binding-cells = <2>;
            tapping-term-ms = <200>;
            quick-tap-ms = <0>;
            flavor = "hold-preferred";
            bindings = <&mo>, <&us>;
        };
        us: underscore_behavior {
            compatible = "zmk,behavior-mod-morph";
            label = "UNDERSCORE";
            #binding-cells = <0>;
            bindings = <&kp SPACE>, <&kp UNDERSCORE>;
            mods = <(MOD_LSFT|MOD_RSFT)>;
        };
        rsr_vol: rsr_vol {
            compatible = "zmk,behavior-runtime-sensor-rotate";
            #sensor-binding-cells = <0>;
            tap-ms = <5>;
            cw-binding = <&kp C_VOL_UP>;
            ccw-binding = <&kp C_VOL_DN>;
        };
        rsr_trans: rsr_trans {
            compatible = "zmk,behavior-runtime-sensor-rotate";
            #sensor-binding-cells = <0>;
            tap-ms = <0>;
        };
    };
};
"""

FOOTER = r"""
/ {
    combos {
        compatible = "zmk,combos";
        // 3-key chords are outside the grid; written by hand. Not layer-restricted.
        softoff { bindings = <&soft_off>; key-positions = <1 15 29>; };
        softoff_mirror { bindings = <&soft_off>; key-positions = <11 25 40>; };
    };
};
"""

# Pasted into every generated combo node.
CHORD_PROPS = "timeout-ms = <100>;"

# Pasted into every layer node (after `bindings`).
SENSORS = "sensor-bindings = <&rsr_vol &rsr_trans>;"

# ---------------------------------------------------------------------------
# Layers
# ---------------------------------------------------------------------------

THUMBS_R = "&spc L_MIRROR_DEFAULT 0 |  | &lt L_RAISE ESC |  | &lt L_LOWER TAB"
THUMBS_L = "&lt L_RAISE ESC |  | &lt L_LOWER TAB |  | &spc L_MIRROR_DEFAULT 0"


def layers():
    default = Layer("default", "QWERTY",
        right=f"""
        J           | BSPC      | L             | RET   | U             | SQT | Y              |  | SEMI
        N6          |           | N7            |       | N8            |     | N9             |  | N0
        M           | &sk LSHFT | &hmf LSFT N   |       | &hms LGUI E   |     | &hms LCTRL I   |  | &hms LALT O
        LEFT        |           | DOWN          |       | UP            |     | RIGHT          |  | HOME
        K           | RET       | H             | HOME  | COMMA         | END | DOT            |  | FSLH
        {THUMBS_R}
        """,
        left=f"""
        Q           | GRAVE | W             | DEL | F             | BSPC | P             | BSPC      | B
        N1          |       | N2            |     | N3            |      | N4            |           | N5
        &hms LALT A |       | &hms LCTRL R  |     | &hms LGUI S   |      | &hmf LSFT T   | &sk LSHFT | G
        BSLH        |       | MINUS         |     | EQUAL         |      | LBKT          |           | RBKT
        Z           |       | X             |     | C             |      | D             | RET       | V
        {THUMBS_L}
        """)

    lower = Layer("lower", "NUMBER",
        right=f"""
        N6          |  | N7             |  | N8            |  | N9              |     | N0
                    |  |                |  |               |  |                 |     |
        LEFT        |  | &hmf RSFT DOWN |  | &hms LGUI UP  |  | &hms LCTRL RIGHT|     | &hms RALT HOME
                    |  |                |  |               |  |                 |     |
        F7          |  | F8             |  | F9            |  | F10             | F12 | F11
        {THUMBS_R}
        """,
        left=f"""
        N1             |    | N2               |  | N3              |  | N4             |  | N5
                       |    |                  |  |                 |  |                |  |
        &hms LALT BSLH |    | &hms LCTRL MINUS |  | &hms LGUI EQUAL |  | &hmf LSFT LBKT |  | RBKT
                       |    |                  |  |                 |  |                |  |
        F2             | F1 | F3               |  | F4              |  | F5             |  | F6
        {THUMBS_L}
        """)

    raise_ = Layer("raise", "SYMBOL",
        right=f"""
        N6          |  | N7    |  | N8    |  | N9            |               | N0
                    |  |       |  |       |  |               | &bt BT_CLR    |
        LEFT        |  | DOWN  |  | UP    |  | RIGHT         |               | HOME
                    |  |       |  |       |  |               | &bt BT_SEL 2  |
        &to L_SLEEP |  | PG_DN |  | PG_UP |  | &bt BT_SEL 0  |               | &bt BT_SEL 1
        {THUMBS_R}
        """,
        left=f"""
        N1             |                 | N2               |  | N3              |  | N4             |  | N5
                       | &rgb_ug RGB_ON  |                  |  |                 |  |                |  |
        &hms LALT BSLH |                 | &hms LCTRL MINUS |  | &hms LGUI EQUAL |  | &hmf LSFT LBKT |  | RBKT
                       | &rgb_ug RGB_OFF |                  |  |                 |  |                |  |
        GRAVE          |                 | C_VOL_DN         |  | C_VOL_UP        |  | C_BRI_DN       |  | C_BRI_UP
        {THUMBS_L}
        """)

    sleep = Layer("sleep", "PAUSE_FOR_TRAVEL", mirror=False, fill="&none",
                  inherit_chords=False,
        right="""
        | | | | | | | |
        | | | | | | | |
        | | | | | | | |
        | | | | | | | |
        &unlock_combo L_DEFAULT 0 | | | | | | | |
        | | | |
        """,
        # unlock sits on the mirror twin of the right-hand key so that
        # &to L_SLEEP from either SYMBOL or SYMBOL_MIRROR is undone the same way
        left="""
        | | | | | | | |
        | | | | | | | |
        | | | | | | | |
        | | | | | | | |
        | | | | | | | | &unlock_combo L_DEFAULT 0
        | | | |
        """)

    return [default, lower, raise_, sleep]


# ---------------------------------------------------------------------------
# Board geometry: matrix positions (eyelash_corne-layouts.dtsi), drawn as seen
# from above. Anything not listed here is not a physical key and gets &none.
# ---------------------------------------------------------------------------

NPOS = 48
ROWS = [(0, 13), (13, 28), (28, 42), (42, 48)]   # bindings row slices

LEFT_KEYS = [[1, 2, 3, 4, 5], [14, 15, 16, 17, 18], [29, 30, 31, 32, 33]]
LEFT_THUMBS = [42, 43, 44]
RIGHT_KEYS = [[7, 8, 9, 10, 11], [22, 23, 24, 25, 26], [36, 37, 38, 39, 40]]
RIGHT_THUMBS = [45, 46, 47]

MIRROR = {}
for _l, _r in zip(LEFT_KEYS, RIGHT_KEYS):
    for _a, _b in zip(_l, reversed(_r)):
        MIRROR[_a], MIRROR[_b] = _b, _a
for _a, _b in zip(LEFT_THUMBS, reversed(RIGHT_THUMBS)):
    MIRROR[_a], MIRROR[_b] = _b, _a


# ---------------------------------------------------------------------------
# Implementation
# ---------------------------------------------------------------------------

def _binding(cell):
    cell = " ".join(cell.split())
    if not cell:
        return None
    return cell if "&" in cell else f"&kp {cell}"


def _parse_half(text, keys, thumbs, where):
    """-> ({pos: binding}, {(pos, ...): binding}); blank cells are omitted."""
    lines = [ln for ln in text.splitlines()
             if ln.strip() and not ln.strip().startswith("//")]
    if len(lines) != 6:
        raise SystemExit(f"{where}: expected 6 grid lines (5 + thumbs), got {len(lines)}")
    km, cm = {}, {}
    for gr, line in enumerate(lines[:5]):
        cells = line.split("|")
        if len(cells) != 9:
            raise SystemExit(f"{where}, line {gr + 1}: expected 9 cells, got {len(cells)}:\n  {line.strip()}")
        for gc, cell in enumerate(cells):
            b = _binding(cell)
            if b is None:
                continue
            r, c = gr // 2, gc // 2
            if gr % 2 == 0 and gc % 2 == 0:
                km[keys[r][c]] = b
                continue
            if gr % 2 == 0:
                ch = (keys[r][c], keys[r][c + 1])
            elif gc % 2 == 0:
                ch = (keys[r][c], keys[r + 1][c])
            else:
                ch = (keys[r][c], keys[r][c + 1], keys[r + 1][c], keys[r + 1][c + 1])
            cm[tuple(sorted(ch))] = b
    cells = lines[5].split("|")
    if len(cells) != 5:
        raise SystemExit(f"{where}, thumb line: expected 5 cells, got {len(cells)}:\n  {lines[5].strip()}")
    for i, cell in enumerate(cells):
        b = _binding(cell)
        if b is None:
            continue
        if i % 2 == 0:
            km[thumbs[i // 2]] = b
        else:
            cm[tuple(sorted((thumbs[i // 2], thumbs[i // 2 + 1])))] = b
    return km, cm


class Layer:
    def __init__(self, name, display, right, left, mirror=True, fill="&trans",
                 inherit_chords=True, extra=SENSORS):
        self.name, self.display, self.mirror, self.fill = name, display, mirror, fill
        self.inherit_chords, self.extra = inherit_chords, extra
        rk, rc = _parse_half(right, RIGHT_KEYS, RIGHT_THUMBS, f"layer {name}, right")
        lk, lc = _parse_half(left, LEFT_KEYS, LEFT_THUMBS, f"layer {name}, left")
        self.keys = {**rk, **lk}
        self.chords = {**rc, **lc}

    @property
    def macro(self):
        return "L_" + self.name.upper()

    def mirrored(self):
        m = object.__new__(Layer)
        m.name, m.display = f"mirror_{self.name}", f"{self.display}_MIRROR"
        m.mirror, m.fill, m.inherit_chords, m.extra = False, self.fill, False, self.extra
        m.keys = {MIRROR[p]: b for p, b in self.keys.items()}
        m.chords = {tuple(sorted(MIRROR[p] for p in ch)): b for ch, b in self.chords.items()}
        return m

    def bindings(self):
        b = ["&none"] * NPOS
        for p in MIRROR:
            b[p] = self.keys.get(p, self.fill)
        return b


def build(src):
    base = src[0]
    for l in src[1:]:
        if l.inherit_chords:
            l.chords = {**base.chords, **l.chords}
    mirrored = [l for l in src if l.mirror]
    ordered = mirrored + [l.mirrored() for l in mirrored] + [l for l in src if not l.mirror]
    idx = {l.name: i for i, l in enumerate(ordered)}

    out = ["// Generated by config/keymap.py -- edit that file, not this one.", ""]
    out += [f"#define {l.macro} {i}" for i, l in enumerate(ordered)]
    out += ["", HEADER.strip("\n"), "", "/ {", "    combos {", '        compatible = "zmk,combos";']

    for ch in sorted({ch for l in ordered for ch in l.chords}):
        groups = {}
        for l in ordered:
            if ch in l.chords:
                groups.setdefault(l.chords[ch], []).append(l)
        for b, ls in groups.items():
            name = "c_" + "_".join(map(str, ch)) + "_" + ls[0].name
            out.append(f"        {name} {{ {CHORD_PROPS} key-positions = <{' '.join(map(str, ch))}>; "
                       f"layers = <{' '.join(l.macro for l in ls)}>; bindings = <{b}>; }};")
    out += ["    };", ""]

    if mirrored and mirrored[0] is base:
        mb = "L_MIRROR_" + base.name.upper()
        out += ["    conditional_layers {", '        compatible = "zmk,conditional-layers";']
        for l in mirrored[1:]:
            out.append(f"        cond_mirror_{l.name} {{ if-layers = <{mb} {l.macro}>; "
                       f"then-layer = <L_MIRROR_{l.name.upper()}>; }};")
        out += ["    };", ""]

    out += ["    keymap {", '        compatible = "zmk,keymap";']
    for l in ordered:
        b = l.bindings()
        out += ["", f"        {l.name}_layer {{", f'            display-name = "{l.display}";',
                "            bindings = <"]
        out += ["  ".join(b[s:e]) for s, e in ROWS]
        out += ["            >;"]
        if l.extra:
            out.append(f"            {l.extra}")
        out.append("        };")
    out += ["    };", "};", "", FOOTER.strip("\n"), ""]
    return "\n".join(out)


if __name__ == "__main__":
    text = build(layers())
    if "--check" in sys.argv[1:]:
        if OUT.read_text() != text:
            sys.exit(f"{OUT.name} is out of date; run python3 {Path(__file__).name}")
    else:
        OUT.write_text(text)
