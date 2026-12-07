/* Minimal stand-in for 86Box's sound API, enough for modem_sound.c (harness only). */
#include <stdint.h>
#define I_NORMAL 0
extern int sound_sample_rate;
void *sound_source_add_stream(int kind, void (*get_buffer)(int32_t *, uint16_t, void *), void *priv);
void  sound_source_remove(void *source);
