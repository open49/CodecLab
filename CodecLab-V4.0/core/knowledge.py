"""Offline syntax notes. Indexed fields share the definition of their base name."""
import re

NOTES = {
    'nal_unit_type': ('Identifies the NAL unit payload. Type numbers are codec-specific.',
                      'Xác định payload của NAL unit. Mã loại phụ thuộc codec.'),
    'obu_type': ('Identifies an AV1 Open Bitstream Unit, such as a sequence header or frame.',
                 'Xác định loại OBU của AV1, ví dụ sequence header hoặc frame.'),
    'frame_type': ('Coded frame category. Interpret the numeric value in the selected codec.',
                   'Loại frame được mã hóa. Diễn giải giá trị theo codec đang chọn.'),
    'slice_type': ('Selects the slice prediction category. AVC and HEVC use different numeric mappings.',
                   'Chọn nhóm dự đoán của slice. AVC và HEVC dùng bảng mã khác nhau.'),
    'entropy_coding_mode_flag': ('AVC PPS flag: 1 selects CABAC; 0 selects CAVLC for applicable slice syntax.',
                                 'Cờ trong PPS của AVC: 1 chọn CABAC; 0 chọn CAVLC cho syntax slice tương ứng.'),
    'cabac_init_flag': ('HEVC slice flag that selects the alternate CABAC initialization for eligible inter slices.',
                        'Cờ slice HEVC chọn bảng khởi tạo CABAC thay thế với inter slice hợp lệ.'),
    'cabac_init_idc': ('AVC CABAC context initialization selector for applicable slice types.',
                       'Chỉ số chọn bảng khởi tạo context CABAC của AVC cho các loại slice tương ứng.'),
    'disable_cdf_update': ('AV1 frame flag controlling adaptation of symbol CDFs during tile decoding.',
                           'Cờ AV1 điều khiển cập nhật CDF của ký hiệu trong quá trình giải mã tile.'),
    'disable_frame_end_update_cdf': ('AV1 flag controlling whether the selected tile context is saved at frame end.',
                                    'Cờ AV1 điều khiển lưu context từ tile được chọn vào cuối frame.'),
    'base_q_idx': ('Frame base quantizer index; per-segment and block adjustments may change the effective value.',
                   'Chỉ số lượng tử cơ sở của frame. Điều chỉnh theo segment và block có thể đổi giá trị hiệu dụng.'),
    'slice_qp_delta': ('Slice-level adjustment to the initial luma QP from the active PPS.',
                       'Điều chỉnh QP luma cấp slice dựa trên QP khởi tạo của PPS đang hiệu lực.'),
    'chroma_format_idc': ('Chroma sampling identifier: 0 monochrome, 1 4:2:0, 2 4:2:2, 3 4:4:4.',
                          'Mã lấy mẫu chroma: 0 đơn sắc, 1 4:2:0, 2 4:2:2, 3 4:4:4.'),
    'bit_depth_luma_minus8': ('Add 8 to get luma bit depth.', 'Cộng 8 để có bit depth của luma.'),
    'bit_depth_chroma_minus8': ('Add 8 to get chroma bit depth.', 'Cộng 8 để có bit depth của chroma.'),
    'slice_pic_order_cnt_lsb': ('Low bits of HEVC picture order count. Full POC requires decoder state.',
                                'Các bit thấp của POC HEVC. POC đầy đủ cần trạng thái decoder.'),
    'tiles_enabled_flag': ('HEVC PPS flag indicating whether the picture may use the signaled tile grid.',
                          'Cờ PPS HEVC cho biết ảnh có sử dụng lưới tile được báo hiệu hay không.'),
    'entropy_coding_sync_enabled_flag': ('HEVC PPS flag enabling CABAC synchronization across CTU rows (WPP).',
                                        'Cờ PPS HEVC bật đồng bộ CABAC qua các hàng CTU (WPP).'),
    'sample_adaptive_offset_enabled_flag': ('HEVC SPS master enable for SAO.',
                                            'Cờ bật SAO cấp SPS của HEVC.'),
    'slice_sao_luma_flag': ('Enables luma SAO for the HEVC slice.', 'Bật SAO luma cho slice HEVC.'),
    'slice_sao_chroma_flag': ('Enables chroma SAO for the HEVC slice.', 'Bật SAO chroma cho slice HEVC.'),
    'disable_deblocking_filter_idc': ('AVC slice control: 0 on, 1 off, 2 on except across slice boundaries.',
                                      'Điều khiển deblock trong slice AVC: 0 bật, 1 tắt, 2 bật trừ biên slice.'),
    'loop_filter_level': ('Base loop-filter strength; per-component and block adjustments can apply.',
                          'Mức lọc vòng cơ sở. Có thể được điều chỉnh theo thành phần và block.'),
    'filter_level': ('VP9 base deblocking loop-filter level.', 'Mức cơ sở của bộ lọc deblock VP9.'),
    'cdef_bits': ('AV1: log2 of the number of CDEF strength presets signaled for a frame.',
                  'AV1: log2 của số bộ tham số cường độ CDEF được báo hiệu cho frame.'),
    'show_existing_frame': ('Displays a previously decoded reference without decoding new blocks for this event.',
                            'Hiển thị lại frame tham chiếu đã giải mã. Sự kiện này không giải mã block mới.'),
}


def explain(name):
    base = re.sub(r'\[\d+\]', '', name.rsplit(' / ', 1)[-1])
    return NOTES.get(base, (
        'No specific offline definition. Use the section and codec specification to interpret the traced bits.',
        'Chưa có định nghĩa riêng trong bộ tra cứu offline. Dùng tên phần và đặc tả codec để đọc các bit.'))
