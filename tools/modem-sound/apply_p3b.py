#!/usr/bin/env python3
"""Apply the Phase 3b handshake-fidelity changes to a pristine b0d8a70 modem_sound.c (path in argv[1])."""
import re, sys

p = sys.argv[1]
s = open(p).read()

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:60], s.count(old))
    s = s.replace(old, new)

rep("#define HS_MAX_SEGS 40", "#define HS_MAX_SEGS 72")
rep("enum { SEG_TONE, SEG_ANS, SEG_FSK, SEG_PSK, SEG_MULTI, SEG_NOISE };",
    "enum { SEG_TONE, SEG_ANS, SEG_FSK, SEG_PSK, SEG_MULTI, SEG_NOISE,\n"
    "       SEG_DPSK,   /* V.34 INFO: binary DPSK, f1 carrier, rate bit/s, f2 seed */\n"
    "       SEG_REV,    /* tone f1 with 180-degree reversals at f2 and rate ms into the segment (0 = none) */\n"
    "       SEG_PROBE,  /* V.34 L1/L2 line probing (Table 17/V.34) */\n"
    "       SEG_QAM,    /* RRC-shaped 2D symbols: f1 carrier, rate baud, points = pattern, f2 seed */\n"
    "       SEG_PCM };  /* V.90 digital modem PCM symbols at rate (8000) per s: points = pattern, f2 seed */\n"
    "enum { PAT_P1, PAT_P2, PAT_P4, PAT_P16, PAT_S, PAT_SBAR, PAT_PP, PAT_TRN4, PAT_TRN16,\n"
    "       PAT_SD, PAT_SDBAR, PAT_TRN1D, PAT_JD, PAT_DIL, PAT_PCMDATA };")
rep("    int bit;\n} hs_state_t;", "    int bit;\n    int dpsk_n;\n    int8_t dpsk[512]; /* SEG_DPSK: cumulative carrier sign per bit */\n} hs_state_t;")
rep("    double noise_filter;\n", "    double noise_filter;\n    double bq[3][7]; /* line band-pass biquads: b0 b1 b2 a1 a2 z1 z2 */\n    int bq_rate;\n")

# ---- helpers inserted after hs_add() ----
helpers = r'''
/* ---- Phase 3b: spec-shaped signal helpers ---------------------------------------------- */

static uint32_t
hs_hash(uint32_t x)
{
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}

#define HS_RRC_SPAN 6   /* symbols each side */
#define HS_RRC_RES  64  /* table points per symbol */
static double hs_rrc_tab[2 * HS_RRC_SPAN * HS_RRC_RES + 2];

/* Root-raised-cosine pulse (roll-off 0.25), windowed, peak 1. Band-limits every symbol stream
   the way a real modem's transmit filter does, instead of the old 70 % sample-and-hold. */
static double
hs_rrc(double t)
{
    static int init;
    if (!init) {
        const double a = 0.25;
        for (int i = 0; i <= 2 * HS_RRC_SPAN * HS_RRC_RES + 1; i++) {
            const double x = (double) i / HS_RRC_RES - HS_RRC_SPAN;
            double h;
            if (fabs(x) < 1e-9)
                h = 1.0 - a + 4.0 * a / M_PI;
            else if (fabs(fabs(x) - 1.0 / (4.0 * a)) < 1e-9)
                h = a / sqrt(2.0) * ((1.0 + 2.0 / M_PI) * sin(M_PI / (4.0 * a)) + (1.0 - 2.0 / M_PI) * cos(M_PI / (4.0 * a)));
            else
                h = (sin(M_PI * x * (1.0 - a)) + 4.0 * a * x * cos(M_PI * x * (1.0 + a)))
                    / (M_PI * x * (1.0 - 16.0 * a * a * x * x));
            hs_rrc_tab[i] = h / (1.0 - a + 4.0 * a / M_PI) * (0.5 + 0.5 * cos(M_PI * x / HS_RRC_SPAN));
        }
        init = 1;
    }
    const double u = (t + HS_RRC_SPAN) * HS_RRC_RES;
    if (u < 0.0 || u >= 2 * HS_RRC_SPAN * HS_RRC_RES)
        return 0.0;
    const int i = (int) u;
    return hs_rrc_tab[i] + (hs_rrc_tab[i + 1] - hs_rrc_tab[i]) * (u - i);
}

/* Point k of a 2D symbol pattern (V.34 §10.1.3). Point 0 of the quarter-superconstellation is (1, 1). */
static void
hs_qam_point(int pat, uint32_t seed, long k, double *i, double *q)
{
    static const double r2 = 0.70710678;
    const uint32_t h = hs_hash(seed * 2654435761u + (uint32_t) k);
    double x = r2, y = r2;
    int rot = 0; /* clockwise quarter turns */
    switch (pat) {
        case PAT_P1: x = 1.0; y = 0.0; break;
        case PAT_P2: x = (k & 1) ? -1.0 : 1.0; y = 0.0; break;
        case PAT_S:    rot = (k & 1) ? 3 : 0; break; /* point 0, then point 0 rotated 90 degrees counterclockwise */
        case PAT_SBAR: rot = (k & 1) ? 1 : 2; break; /* the same pair rotated 180 degrees */
        case PAT_PP: {
            const long n = k % 288, kk = n / 4, ii = n % 4;
            const double ph = (kk % 3 == 1) ? M_PI * (kk * ii + 4) / 6.0 : M_PI * kk * ii / 6.0;
            *i = cos(ph);
            *q = sin(ph);
            return;
        }
        case PAT_P4:
        case PAT_TRN4: rot = (int) (h & 3); break;
        case PAT_P16:
        case PAT_TRN16: {
            static const double qx[4] = { 1, 3, 1, 3 }, qy[4] = { 1, 1, 3, 3 };
            x = qx[(h >> 2) & 3] / 3.1623;
            y = qy[(h >> 2) & 3] / 3.1623;
            rot = (int) (h & 3);
            break;
        }
        default: break;
    }
    for (; rot > 0; rot--) { /* clockwise 90 degrees */
        const double t = x;
        x = y;
        y = -t;
    }
    *i = x;
    *q = y;
}

/* V.90 digital modem symbol k (a PCM codeword's linear value, §8.4/8.6/V.90), full scale 1. */
static double
hs_pcm_symbol(int pat, uint32_t seed, long k)
{
    const uint32_t h = hs_hash(seed * 2246822519u + (uint32_t) k);
    const double sign = (h & 1) ? 1.0 : -1.0;
    switch (pat) {
        case PAT_SD:
        case PAT_SDBAR: { /* {+W, +0, +W, -W, -0, -W}: a buzzy 1333 Hz with harmonics */
            static const double sd[6] = { 0.9, 0.02, 0.9, -0.9, -0.02, -0.9 };
            return pat == PAT_SD ? sd[k % 6] : -sd[k % 6];
        }
        case PAT_TRN1D: return 0.7 * sign;               /* scrambled ones as codeword signs */
        case PAT_JD:    return 0.45 * sign;
        case PAT_DIL: { /* segments of training codewords and a reference, chord by chord */
            const long seg = k / 96, j = k % 96;
            const double amp = 0.12 + 0.11 * (double) (seg % 8);
            const int train = (0x2d >> (j % 6)) & 1;
            const int pos = (0xb5 >> (j % 8)) & 1;
            return (pos ? 1.0 : -1.0) * (train ? amp : 0.25);
        }
        case PAT_PCMDATA:
        default: {
            const double u = (double) ((h >> 8) & 0xffff) / 65535.0;
            return sign * (0.08 + 0.8 * u * u);
        }
    }
}

/* Band-limited baseband of a symbol stream at time tsym (in symbols since the segment start). */
static void
hs_shaped(const hs_seg_t *seg, const hs_state_t *st, uint32_t seed, double tsym, long nsym, double *bi, double *bq)
{
    const long k0 = (long) floor(tsym);
    *bi = *bq = 0.0;
    for (long k = k0 - HS_RRC_SPAN; k <= k0 + HS_RRC_SPAN; k++) {
        if (k < 0 || k >= nsym)
            continue;
        const double h = hs_rrc(tsym - (double) k);
        double i, q = 0.0;
        if (seg->kind == SEG_PCM)
            i = hs_pcm_symbol(seg->points, seed, k);
        else if (seg->kind == SEG_DPSK)
            i = k < st->dpsk_n ? st->dpsk[k] : 1.0;
        else
            hs_qam_point(seg->points, seed, k, &i, &q);
        *bi += h * i;
        *bq += h * q;
    }
}

/* V.34 INFO bit k: fill 1111, frame sync 01110010, then capability bits (here pseudo-random). */
static int
hs_info_bit(uint32_t seed, int k)
{
    static const char sync[] = "01110010";
    if (k < 4)
        return 1;
    if (k < 12)
        return sync[k - 4] == '1';
    return (int) (hs_hash(seed * 40503u + (uint32_t) k) & 1);
}

/* Line probing L1/L2: cosines every 150 Hz from 150 to 3750 Hz without 900, 1200, 1800 and
   2400 Hz, with the initial phases of Table 17/V.34. */
static double
hs_probe(double t)
{
    static const short f[21] = { 150, 300, 450, 600, 750, 1050, 1350, 1500, 1650, 1950, 2100,
                                 2250, 2550, 2700, 2850, 3000, 3150, 3300, 3450, 3600, 3750 };
    static const unsigned char rev[21] = { 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 1, 1, 1, 1, 0, 0 };
    double v = 0.0;
    for (int k = 0; k < 21; k++)
        v += (rev[k] ? -1.0 : 1.0) * cos(2.0 * M_PI * f[k] * t);
    return v / 7.0;
}

/* V.34 / V.90 start-up, Phases 2-4, after the V.8 exchange (V.34 §11.2-11.4, V.90 §9.2-9.4).
   What one listener hears: both ends mixed, the local modem louder than the far end. */
static void
hs_plan_v34_v90(hs_plan_t *p, int v90, int answerer)
{
    const double near = 1.0, far = 0.55;
    /* Phase 2 roles: "A" sends 2400 Hz (+ 1800 Hz guard tone), "B" sends 1200 Hz. In V.34 the
       answer modem is A; in V.90 the analogue (subscriber) modem is A and the digital ISP modem B. */
    const int local_a = v90 ? !answerer : answerer;
    const double la = local_a ? near : far, lb = local_a ? far : near;
    const uint32_t rtd = 24; /* synthetic round-trip delay, ms */
    const double baud = v90 ? 3200.0 : 3429.0, fc = v90 ? 1829.0 : 1959.0;
#define HS_T(n) ((uint32_t) ((n) * 1000.0 / baud + 0.5))
#define HS_TD(n) ((uint32_t) ((n) / 8.0 + 0.5)) /* V.90 digital symbols at 8000/s */
    const double lt = 0.36, ld = 0.40;          /* tone and data-signal levels at nominal power */

    hs_v8(p);
    /* Phase 2 after 75 ms of silence. INFO0a and INFO0c/INFO0d go out together. */
    const uint32_t t0 = 3675, i0 = t0 + 82;
    hs_add(p, SEG_DPSK, t0, i0, 2400, 1, 600, 0, lt * 0.89 * la);
    hs_add(p, SEG_TONE, t0, i0, 1800, 0, 0, 0, 2.0 * lt * 0.45 * la); /* guard 7 dB down */
    hs_add(p, SEG_DPSK, t0, i0, 1200, 2, 600, 0, lt * lb);
    /* Ranging: A reverses, B answers 40 ms after hearing it, A reverses again 40 ms later. */
    const uint32_t a1 = i0 + 70, b1 = a1 + rtd + 40, a2 = b1 + rtd + 40;
    hs_add(p, SEG_REV, i0, a2 + 10, 2400, a1 - i0, a2 - i0, 0, lt * 0.89 * la);
    hs_add(p, SEG_TONE, i0, a2 + 10, 1800, 0, 0, 0, 2.0 * lt * la);
    hs_add(p, SEG_REV, i0, b1 + 10, 1200, b1 - i0, 0, 0, lt * lb);
    /* A probes: L1 for 160 ms at +6 dB, then L2. */
    uint32_t t = a2 + 10;
    hs_add(p, SEG_PROBE, t, t + 160, 0, 0, 0, 0, 2.0 * lt * la);
    hs_add(p, SEG_PROBE, t + 160, t + 710, 0, 0, 0, 0, lt * la);
    const uint32_t bt = t + 660, al2 = t + 710;
    const uint32_t a3 = al2 + 50, b2 = a3 + rtd + 40;
    hs_add(p, SEG_REV, bt, b2 + 10, 1200, b2 - bt, 0, 0, lt * lb);
    hs_add(p, SEG_REV, al2, a3 + 10, 2400, 50, 0, 0, lt * 0.89 * la);
    hs_add(p, SEG_TONE, al2, a3 + 10, 1800, 0, 0, 0, 2.0 * lt * la);
    /* B probes, while A waits and then holds Tone A until INFO1c/INFO1d. */
    t = b2 + 10;
    hs_add(p, SEG_PROBE, t, t + 160, 0, 0, 0, 0, 2.0 * lt * lb);
    hs_add(p, SEG_PROBE, t + 160, t + 710, 0, 0, 0, 0, lt * lb);
    const uint32_t i1c = t + 730, i1c_end = i1c + 182, i1a = i1c_end + rtd, i1a_end = i1a + 117;
    hs_add(p, SEG_REV, t + 660, i1a, 2400, 0, 0, 0, lt * 0.89 * la);
    hs_add(p, SEG_TONE, t + 660, i1a, 1800, 0, 0, 0, 2.0 * lt * la);
    hs_add(p, SEG_DPSK, i1c, i1c_end, 1200, 3, 600, 0, lt * lb);
    hs_add(p, SEG_DPSK, i1a, i1a_end, 2400, 4, 600, 0, lt * 0.89 * la);
    hs_add(p, SEG_TONE, i1a, i1a_end, 1800, 0, 0, 0, 2.0 * lt * 0.45 * la);

    /* Phase 3, A trains first: 70 ms silence, S 128T, S-bar 16T, PP 288T, TRN, then J until the
       other end answers. This is the echo-canceller training heard as a hiss from each end in turn. */
    t = i1a_end + 70;
    hs_add(p, SEG_QAM, t, t + HS_T(128), fc, 11, baud, PAT_S, ld * la);
    t += HS_T(128);
    hs_add(p, SEG_QAM, t, t + HS_T(16), fc, 12, baud, PAT_SBAR, ld * la);
    t += HS_T(16);
    hs_add(p, SEG_QAM, t, t + HS_T(288), fc, 13, baud, PAT_PP, ld * la);
    t += HS_T(288);
    const uint32_t trn_a = v90 ? 1200 : 1850;
    hs_add(p, SEG_QAM, t, t + trn_a, fc, 14, baud, PAT_TRN4, ld * la);
    t += trn_a;
    const uint32_t j_a = t;
    if (!v90) {
        /* V.34: the call modem waits after J, then S, S-bar, PP, TRN and its own J. */
        const uint32_t sb = j_a + 160;
        hs_add(p, SEG_QAM, j_a, sb + rtd, fc, 15, baud, PAT_TRN4, ld * la); /* J (scrambled) */
        t = sb;
        hs_add(p, SEG_QAM, t, t + HS_T(128), fc, 21, baud, PAT_S, ld * lb);
        t += HS_T(128);
        hs_add(p, SEG_QAM, t, t + HS_T(16), fc, 22, baud, PAT_SBAR, ld * lb);
        t += HS_T(16);
        hs_add(p, SEG_QAM, t, t + HS_T(288), fc, 23, baud, PAT_PP, ld * lb);
        t += HS_T(288);
        hs_add(p, SEG_QAM, t, t + 1850, fc, 24, baud, PAT_TRN4, ld * lb);
        t += 1850;
        hs_add(p, SEG_QAM, t, t + 200, fc, 25, baud, PAT_TRN4, ld * lb);  /* J until S */
        t += 200;
        /* Phase 4, both ends: S, S-bar, TRN (16-point) / J', TRN; MP, MP', E; then B1. */
        hs_add(p, SEG_QAM, t, t + HS_T(128), fc, 31, baud, PAT_S, ld * la);
        hs_add(p, SEG_QAM, t + HS_T(128), t + HS_T(144), fc, 32, baud, PAT_SBAR, ld * la);
        hs_add(p, SEG_QAM, t + HS_T(144), t + 1500, fc, 33, baud, PAT_TRN16, ld * la);
        hs_add(p, SEG_QAM, t + HS_T(144) + rtd, t + 1500, fc, 34, baud, PAT_TRN16, ld * lb);
        t += 1500;
        hs_add(p, SEG_QAM, t, t + 700, fc, 35, baud, PAT_P4, ld * la);  /* MP, MP', E */
        hs_add(p, SEG_QAM, t, t + 700, fc, 36, baud, PAT_P4, ld * lb);
        t += 700;
        p->cd = t;
        hs_add(p, SEG_QAM, t, t + 2000, fc, 37, baud, PAT_P16, ld * la); /* B1, then data */
        hs_add(p, SEG_QAM, t, t + 2000, fc, 38, baud, PAT_P16, ld * lb);
        p->total = t + 2000;
    } else {
        /* V.90: the digital modem answers Ja with Sd 384T, Sd-bar 48T, TRN1d, Jd, Jd', then DIL
           while the analogue modem sends S, S-bar and SCR (§9.3). Digital signals are unshaped PCM. */
        const uint32_t sd = j_a + 160;
        hs_add(p, SEG_QAM, j_a, sd + rtd, fc, 15, baud, PAT_TRN4, ld * la);  /* Ja until Sd */
        t = sd;
        hs_add(p, SEG_PCM, t, t + HS_TD(384), 0, 41, 8000, PAT_SD, ld * lb);
        t += HS_TD(384);
        hs_add(p, SEG_PCM, t, t + HS_TD(48), 0, 42, 8000, PAT_SDBAR, ld * lb);
        t += HS_TD(48);
        hs_add(p, SEG_PCM, t, t + 1400, 0, 43, 8000, PAT_TRN1D, ld * lb);
        t += 1400;
        hs_add(p, SEG_PCM, t, t + 180, 0, 44, 8000, PAT_JD, ld * lb);       /* Jd until S, then Jd' */
        const uint32_t sa = t + 120;
        hs_add(p, SEG_QAM, sa, sa + HS_T(128), fc, 45, baud, PAT_S, ld * la);
        hs_add(p, SEG_QAM, sa + HS_T(128), sa + HS_T(144), fc, 46, baud, PAT_SBAR, ld * la);
        t += 180;
        hs_add(p, SEG_PCM, t, t + 2600, 0, 47, 8000, PAT_DIL, ld * lb);     /* digital impairment learning */
        hs_add(p, SEG_QAM, sa + HS_T(144), t + 2600, fc, 48, baud, PAT_TRN4, 0.7 * ld * la); /* SCR */
        t += 2600;
        hs_add(p, SEG_QAM, t, t + HS_T(128), fc, 49, baud, PAT_S, ld * la);
        hs_add(p, SEG_QAM, t + HS_T(128), t + HS_T(144), fc, 50, baud, PAT_SBAR, ld * la);
        t += HS_T(144) + rtd;
        /* Phase 4 (§9.4): analogue TRN and CP exchange, digital TRN2d and parameter exchange. */
        hs_add(p, SEG_QAM, t, t + 1500, fc, 51, baud, PAT_TRN16, ld * la);
        hs_add(p, SEG_PCM, t + rtd, t + 1500, 0, 52, 8000, PAT_PCMDATA, ld * lb);  /* TRN2d */
        t += 1500;
        hs_add(p, SEG_QAM, t, t + 600, fc, 53, baud, PAT_P4, ld * la);     /* CP, E */
        hs_add(p, SEG_PCM, t, t + 600, 0, 54, 8000, PAT_JD, ld * lb);      /* parameter exchange */
        t += 600;
        p->cd = t;
        hs_add(p, SEG_QAM, t, t + 1900, fc, 55, baud, PAT_P16, ld * la);   /* B1, then data: 33.6 up */
        hs_add(p, SEG_PCM, t, t + 1900, 0, 56, 8000, PAT_PCMDATA, ld * lb); /* PCM down */
        p->total = t + 1900;
    }
#undef HS_T
#undef HS_TD
}
'''
anchor = "static int\nhs_resolve_standard(int standard, uint32_t baud)"
rep(anchor, helpers.lstrip("\n") + "\n" + anchor)
# hs_v8 is defined after hs_resolve_standard: forward-declare it for the helper block
rep("/* ---- Phase 3b: spec-shaped signal helpers", "static uint32_t hs_v8(hs_plan_t *p);\n\n/* ---- Phase 3b: spec-shaped signal helpers")

# plan builder: answerer parameter, V.34/V.90 via the new timeline
rep("static void\nhs_plan_build(hs_plan_t *p, int std)\n", "static void\nhs_plan_build(hs_plan_t *p, int std, int answerer)\n")
rep("hs_plan_build(&plan, hs_resolve_standard(atomic_load(&sound->standard), baud));",
    "hs_plan_build(&plan, hs_resolve_standard(atomic_load(&sound->standard), baud), 0);")
rep("hs_plan_build(&sound->hs_plan, hs_resolve_standard(atomic_load(&sound->standard), baud));",
    "hs_plan_build(&sound->hs_plan, hs_resolve_standard(atomic_load(&sound->standard), baud), sound->hs_answerer);")
rep("        case MODEM_SOUND_STD_V34:\n        case MODEM_SOUND_STD_V90:\n        default: {\n            const int v90 = std == MODEM_SOUND_STD_V90;\n",
    "        case MODEM_SOUND_STD_V34:\n        case MODEM_SOUND_STD_V90:\n        default:\n            hs_plan_v34_v90(p, std == MODEM_SOUND_STD_V90, answerer);\n            break;\n        case -1: { /* previous V.34/V.90 imitation, kept for comparison */\n            const int v90 = 0;\n")

# rendering: RRC-shaped PSK, and the new segment kinds
old_psk_start = s.index("        case SEG_PSK: {")
old_psk_end = s.index("        case SEG_MULTI: {")
s = s[:old_psk_start] + r'''        case SEG_PSK:
        case SEG_QAM: {
            static const int map[17] = { [1] = PAT_P1, [2] = PAT_P2, [4] = PAT_P4, [16] = PAT_P16 };
            const int pat = seg->kind == SEG_PSK ? map[seg->points & 31 ? (seg->points > 16 ? 16 : seg->points) : 1] : seg->points;
            const hs_seg_t shaped = { .kind = SEG_QAM, .points = pat };
            const double nsym = (double) length / rate * seg->rate;
            double bi, bq;
            hs_shaped(&shaped, st, seg->kind == SEG_PSK ? (uint32_t) (seg - (const hs_seg_t *) 0) : (uint32_t) seg->f2,
                      t * seg->rate, (long) nsym, &bi, &bq);
            const double ph = 2.0 * M_PI * seg->f1 * t;
            v = bi * cos(ph) - bq * sin(ph);
            break;
        }
        case SEG_DPSK: {
            if (local == 0) {
                const int n = (int) ((double) length / rate * seg->rate) + 1;
                int8_t c = 1;
                st->dpsk_n = n > 512 ? 512 : n;
                for (int k = 0; k < st->dpsk_n; k++) {
                    if (k > 0 && hs_info_bit((uint32_t) seg->f2, k - 1))
                        c = (int8_t) -c;
                    st->dpsk[k] = c;
                }
            }
            double bi, bq;
            hs_shaped(seg, st, 0, t * seg->rate, st->dpsk_n, &bi, &bq);
            v = bi * cos(2.0 * M_PI * seg->f1 * t);
            break;
        }
        case SEG_PCM: {
            double bi, bq;
            hs_shaped(seg, st, (uint32_t) seg->f2, t * seg->rate, (long) ((double) length / rate * seg->rate), &bi, &bq);
            v = bi;
            break;
        }
        case SEG_REV: {
            const double ms = t * 1000.0;
            double sign = 1.0;
            if (seg->f2 > 0.0 && ms >= seg->f2)
                sign = -sign;
            if (seg->rate > 0.0 && ms >= seg->rate)
                sign = -sign;
            v = sign * cos(2.0 * M_PI * seg->f1 * t);
            break;
        }
        case SEG_PROBE:
            v = hs_probe(t);
            break;
''' + s[old_psk_end:]
# the seed for legacy SEG_PSK must not depend on a pointer: use its segment parameters instead
rep("seg->kind == SEG_PSK ? (uint32_t) (seg - (const hs_seg_t *) 0) : (uint32_t) seg->f2",
    "seg->kind == SEG_PSK ? (uint32_t) (seg->t0 * 31u + (uint32_t) seg->f1) : (uint32_t) seg->f2")

# line band-pass (300-3400 Hz) on the mixed handshake
helper_bp = r'''
/* A modem speaker plays the telephone line: band-pass the handshake (with its line noise) to 300-3400 Hz. */
static double
hs_line_bp(modem_sound_t *sound, double sum)
{
    /* A modem speaker plays the telephone line: band-pass it to 300-3400 Hz. */
    if (sound->bq_rate != sound->rate) {
        static const double fc[3] = { 300.0, 3400.0, 3400.0 }, qs[3] = { 0.7071, 0.5412, 1.3066 };
        for (int b = 0; b < 3; b++) {
            const double w = 2.0 * M_PI * fc[b] / sound->rate, al = sin(w) / (2.0 * qs[b]), cw = cos(w);
            const double a0 = 1.0 + al;
            double *c = sound->bq[b];
            if (b == 0) {
                c[0] = (1.0 + cw) / 2.0 / a0; c[1] = -(1.0 + cw) / a0; c[2] = c[0];
            } else {
                c[0] = (1.0 - cw) / 2.0 / a0; c[1] = (1.0 - cw) / a0; c[2] = c[0];
            }
            c[3] = -2.0 * cw / a0;
            c[4] = (1.0 - al) / a0;
            c[5] = c[6] = 0.0;
        }
        sound->bq_rate = sound->rate;
    }
    for (int b = 0; b < 3; b++) {
        double *c = sound->bq[b];
        const double y = c[0] * sum + c[5];
        c[5] = c[1] * sum - c[3] * y + c[6];
        c[6] = c[2] * sum - c[4] * y;
        sum = y;
    }
    return sum;
}
'''
rep("/* ATM: 0 off, 1 on until carrier is detected", helper_bp.lstrip("\n") + "\n/* ATM: 0 off, 1 on until carrier is detected")
rep("                value = modem_line_fizz(sound, hs_sample(sound, ms), 0.04);",
    "                value = hs_line_bp(sound, modem_line_fizz(sound, hs_sample(sound, ms), 0.04));")
rep("    sound->hs_answerer = !!(arg & MODEM_SOUND_ANSWER_ANSWERER);\n",
    "    sound->hs_answerer = !!(arg & MODEM_SOUND_ANSWER_ANSWERER);\n    sound->bq_rate = 0; /* recompute and clear the line filter */\n")
i = s.index("        case -1: {")
s = s[:i] + s[s.index("    }\n}\n\nuint32_t\nmodem_sound_ring_ms", i):]
open(p, "w").write(s)
print("ok")
