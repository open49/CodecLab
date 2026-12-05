/* Decoder trace adapter for the libaom v3.13.1 inspection build. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#include "aom/aom_decoder.h"
#include "aom/aomdx.h"
#include "av1/common/quant_common.h"
#include "av1/decoder/decoder.h"
#include "common/video_reader.h"

typedef struct {
  int ordinal;
  int callback_seen;
} Trace;

static void inspect(void *decoder, void *opaque) {
  const AV1Decoder *pbi = decoder;
  const AV1_COMMON *cm = &pbi->common;
  const CommonModeInfoParams *mi = &cm->mi_params;
  Trace *trace = opaque;
  trace->callback_seen = 1;
  if (cm->show_existing_frame) return;
  uint64_t usage = 0;
  for (int i = 0; i < pbi->accounting.syms.num_syms; ++i)
    usage += pbi->accounting.syms.syms[i].bits;

  printf("FRAME,%d,%d,%d,%d,%d,%d,%d,%d,%d,%" PRIu64 "\n",
         trace->ordinal, cm->show_frame, cm->current_frame.frame_type,
         cm->width, cm->height, cm->superres_upscaled_width,
         cm->quant_params.base_qindex, pbi->accounting.syms.num_binary_syms,
         pbi->accounting.syms.num_multi_syms, usage);
  for (int ctx = 0; ctx < SKIP_CONTEXTS; ++ctx) {
    const aom_cdf_prob *cdf = cm->fc->skip_txfm_cdfs[ctx];
    printf("CDF,%d,%d,%d,%d\n", ctx, cdf[0], cdf[1], cdf[2]);
  }
  for (int row = 0; row < mi->mi_rows && row * 4 < cm->height; ++row) {
    for (int col = 0; col < mi->mi_cols && col * 4 < cm->width; ++col) {
      MB_MODE_INFO *const *cell = &mi->mi_grid_base[row * mi->mi_stride + col];
      const MB_MODE_INFO *mb = *cell;
      if (!mb || (col && cell[-1] == mb) ||
          (row && cell[-mi->mi_stride] == mb))
        continue;
      const int base = cm->delta_q_info.delta_q_present_flag
                           ? mb->current_qindex
                           : cm->quant_params.base_qindex;
      const int q = av1_get_qindex(&cm->seg, mb->segment_id, base);
      const int cdef = mb->cdef_strength;
      const int cdef_value = cdef >= 0 && cdef < (1 << cm->cdef_info.cdef_bits)
                                 ? cm->cdef_info.cdef_strengths[cdef]
                                 : -1;
      printf("BLOCK,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
             col * 4, row * 4, block_size_wide[mb->bsize],
             block_size_high[mb->bsize], mb->mode, mb->skip_txfm,
             mb->segment_id, q, mb->ref_frame[0], mb->ref_frame[1],
             mb->mv[0].as_mv.col, mb->mv[0].as_mv.row,
             mb->mv[1].as_mv.col, mb->mv[1].as_mv.row, cdef_value,
             mb->tx_size);
    }
  }
}

void usage_exit(void) {
  fprintf(stderr, "Usage: CodecLabAv1 input.ivf\n");
  exit(EXIT_FAILURE);
}

int main(int argc, char **argv) {
  if (argc != 2) usage_exit();
  AvxVideoReader *reader = aom_video_reader_open(argv[1]);
  if (!reader) return EXIT_FAILURE;
  aom_codec_ctx_t codec;
  aom_codec_dec_cfg_t config = { 1, 0, 0, 1 };
  if (aom_codec_dec_init(&codec, aom_codec_av1_dx(), &config, 0)) {
    aom_video_reader_close(reader);
    return EXIT_FAILURE;
  }
  Trace trace = { 0, 0 };
  aom_inspect_init callback = { inspect, &trace };
  int status = EXIT_FAILURE;
  if (aom_codec_control(&codec, AV1_SET_INSPECTION_CALLBACK, &callback))
    goto done;
  puts("CODECLAB_AV1,2");
  while (aom_video_reader_read_frame(reader)) {
    size_t size;
    const unsigned char *pos = aom_video_reader_get_frame(reader, &size);
    const unsigned char *end = pos + size;
    while (pos < end) {
      Av1DecodeReturn decoded = { 0 };
      trace.callback_seen = 0;
      if (aom_codec_decode(&codec, pos, (size_t)(end - pos), &decoded) ||
          !decoded.buf || decoded.buf <= pos || decoded.buf > end) {
        fprintf(stderr, "AV1 decode failure at unit %d: %s\n",
                trace.ordinal, aom_codec_error(&codec));
        goto done;
      }
      if (decoded.show_existing)
        printf("EXISTING,%d\n", trace.ordinal);
      else if (!trace.callback_seen) {
        fprintf(stderr, "Missing inspection record at unit %d\n", trace.ordinal);
        goto done;
      }
      ++trace.ordinal;
      pos = decoded.buf;
    }
  }
  printf("END,%d\n", trace.ordinal);
  status = ferror(stdout) ? EXIT_FAILURE : EXIT_SUCCESS;
done:
  aom_codec_destroy(&codec);
  aom_video_reader_close(reader);
  return status;
}
