"""Draw APL operators from the same frames, tacks and interior marks."""

from scripts.math_font.letters import read_path


def apl_drawings():
    quad = "M9 67 H51 V-1 H9 Z "
    circle = "M51 33 A21 21 0 1 1 9 33 A21 21 0 1 1 51 33 Z "
    jot = "M39 33 A9 9 0 1 1 21 33 A9 9 0 1 1 39 33 Z "
    bar = "M8 33 H52 "
    stile = "M30 0 V66 "
    underbar = "M9 -9 H51 "
    overbar = "M9 74 H51 "
    slash = "M15 1 L45 65 "
    backslash = "M15 65 L45 1 "
    delta = "M11 9 L30 58 L49 9 Z "
    del_ = "M11 57 H49 L30 8 Z "
    up_tack = "M10 12 H50 M30 12 V62 "
    down_tack = "M10 54 H50 M30 54 V4 "
    diaeresis = "M20 74 M40 74 "
    vee = "M11 50 L30 17 L49 50 "
    wedge = "M11 16 L30 49 L49 16 "
    tilde = "M8 32 C22 53 38 13 52 34 "
    star = "M30 49 V33 L15 39 M30 33 L20 19 M30 33 L40 19 M30 33 L45 39 "
    # The jambs and their enclosures all use one pen. Leave clearance for
    # the inner symbol at the heavy master, including dots above the divide.
    paths = {
        0x2336: "M10 60 H50 M30 60 V6 M10 6 H50",
        0x2337: "M18 67 H42 V-1 H18 Z",
        0x2338: quad + "M19 43 H41 M19 23 H41",
        0x2339: quad + "M18 33 H42 M30 49 M30 17",
        0x233A: quad + "M30 47 L42 33 L30 19 L18 33 Z",
        0x233B: quad + jot,
        0x233C: quad + "M44 33 A14 14 0 1 1 16 33 A14 14 0 1 1 44 33 Z",
        0x233D: circle + stile,
        0x233E: circle + jot,
        0x233F: slash + bar,
        0x2340: backslash + bar,
        0x2341: quad + "M9 -1 L51 67",
        0x2342: quad + "M9 67 L51 -1",
        0x2343: quad + "M49 47 L11 33 L49 19",
        0x2344: quad + "M11 47 L49 33 L11 19",
        0x2345: bar + "M30 1 V65 M19 44 L8 33 L19 22",
        0x2346: bar + "M30 1 V65 M41 44 L52 33 L41 22",
        0x2349: circle + backslash,
        0x234A: up_tack + underbar,
        0x234B: delta + stile,
        0x234C: quad + vee,
        0x234D: quad + delta,
        0x234E: "M10 4 H50 M30 4 V24 M40 34 A10 10 0 1 1 20 34 A10 10 0 1 1 40 34 Z",
        0x234F: stile + bar + "M20 55 L30 66 L40 55",
        0x2351: down_tack + overbar,
        0x2352: del_ + stile,
        0x2353: quad + wedge,
        0x2354: quad + del_,
        0x2355: "M10 62 H50 M30 62 V42 M40 32 A10 10 0 1 1 20 32 A10 10 0 1 1 40 32 Z",
        0x2356: stile + bar + "M20 11 L30 0 L40 11",
        0x2358: "M30 58 V44 " + underbar,
        0x2359: delta + underbar,
        0x235A: "M30 58 L50 33 L30 8 L10 33 Z " + underbar,
        0x235B: jot + underbar,
        0x235C: circle + underbar,
        0x235D: "M9 3 V37 A21 21 0 0 0 51 37 V3 " + jot,
        0x235E: quad + "M30 56 V41",
        0x235F: circle + "M30 45 V33 L19 37 M30 33 L23 23 M30 33 L37 23 M30 33 L41 37",
        0x2360: quad + "M30 44 M30 22",
        0x2361: down_tack + diaeresis,
        0x2362: del_ + diaeresis,
        0x2363: star + diaeresis,
        0x2364: jot + diaeresis,
        0x2365: circle + diaeresis,
        0x2366: "M9 56 V32 A21 21 0 0 1 51 32 V56 " + stile,
        0x2367: "M49 54 H29 A21 21 0 0 1 29 12 H49 " + stile,
        0x2368: tilde + diaeresis,
        0x2369: "M10 49 L50 33 L10 17 " + diaeresis,
        0x236A: "M12 44 H48 M33 28 Q35 17 26 8",
        0x236B: del_ + tilde,
        0x236C: "M47 33 C47 73 13 73 13 33 S47 -7 47 33 Z " + tilde,
        0x236D: stile + tilde,
        0x236E: "M30 49 M32 31 Q34 19 24 11 " + underbar,
        0x236F: quad + "M17 40 H43 M17 26 H43 M21 12 L39 54",
        0x2370: quad + "M20 44 C21 61 48 57 39 42 Q37 38 31 34 Q28 31 28 25 M28 12",
        0x2371: vee + tilde,
        0x2372: wedge + tilde,
        0x2395: quad,
    }
    return {f"{code:04X}": (read_path(path), 50) for code, path in paths.items()}
