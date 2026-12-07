/* Render one 86Box modem handshake to a mono 16-bit WAV, using modem_sound.c unchanged.
   Usage: render <standard 0-10 (MODEM_SOUND_STD_*)> <out.wav> [dte baud, default 115200] [answerer 0/1]
   ATM2 (speaker always on), so the whole handshake is heard. */
#include "modem_sound.c"

int sound_sample_rate = 48000;
static void (*cb)(int32_t *, uint16_t, void *);
static void *cb_priv;
void *sound_source_add_stream(int kind, void (*g)(int32_t *, uint16_t, void *), void *priv) { (void) kind; cb = g; cb_priv = priv; return (void *) 1; }
void sound_source_remove(void *source) { (void) source; }

static void put32(FILE *f, uint32_t v) { fwrite(&v, 4, 1, f); }
static void put16(FILE *f, uint16_t v) { fwrite(&v, 2, 1, f); }

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "usage: %s std out.wav [baud] [answerer]\n", argv[0]); return 2; }
    const int std = atoi(argv[1]);
    const uint32_t baud = argc > 3 ? (uint32_t) atoi(argv[3]) : 115200u;
    const int answerer = argc > 4 ? atoi(argv[4]) : 0;
    modem_sound_t *s = modem_sound_init();
    modem_sound_speaker(s, 2, 2);
    modem_sound_set_handshake(s, MODEM_SOUND_HANDSHAKE_FULL, std);
    const uint32_t ms = modem_sound_handshake_for(s, baud) + 300;
    modem_sound_event(s, MODEM_SOUND_ANSWER, NULL, MODEM_SOUND_ANSWER_ARG(answerer, baud));
    const uint32_t n = (uint32_t) ((uint64_t) ms * sound_sample_rate / 1000u);
    FILE *f = fopen(argv[2], "wb");
    if (!f) { perror(argv[2]); return 1; }
    fwrite("RIFF", 1, 4, f); put32(f, 36 + n * 2); fwrite("WAVEfmt ", 1, 8, f);
    put32(f, 16); put16(f, 1); put16(f, 1); put32(f, sound_sample_rate); put32(f, sound_sample_rate * 2); put16(f, 2); put16(f, 16);
    fwrite("data", 1, 4, f); put32(f, n * 2);
    int32_t buf[2 * 480];
    for (uint32_t done = 0; done < n; done += 480) {
        memset(buf, 0, sizeof(buf));
        cb(buf, 480, cb_priv);
        for (int i = 0; i < 480 && done + i < n; i++) {
            int32_t v = buf[2 * i];
            put16(f, (uint16_t) (int16_t) (v > 32767 ? 32767 : v < -32768 ? -32768 : v));
        }
    }
    fclose(f);
    printf("%s: std %d, %u ms, cd at %u ms\n", argv[2], std, ms, s->hs_plan.cd);
    return 0;
}
