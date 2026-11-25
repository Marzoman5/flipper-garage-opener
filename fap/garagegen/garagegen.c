// garagegen: headless FAP. Generates two fresh Security+ 1.0 remote files with random,
// firmware-validated serials -> /ext/subghz/Rightfixed.sub and /ext/subghz/Leftfixed.sub.
// This is the same thing "Add Manually -> Security+ 1.0" does (random fixed that passes
// the firmware's check_fixed, rolling counter starting at 0xE6000000). No transmission.
//
// Run:  loader open /ext/apps/Sub-GHz/garagegen.fap
// Result written to /ext/apps_data/garagetx/last.txt as "GEN R=<fixed> L=<fixed>".

#include <furi.h>
#include <furi_hal.h>
#include <furi_hal_random.h>
#include <string.h>
#include <storage/storage.h>
#include <flipper_format/flipper_format.h>
#include <lib/subghz/protocols/public_api.h>

#define RESULT_FILE "/ext/apps_data/garagetx/last.txt"

static uint32_t gen_valid_fixed(void) {
    uint32_t fixed = 0;
    for(uint32_t i = 0; i < 200000; i++) {
        furi_hal_random_fill_buf((uint8_t*)&fixed, sizeof(fixed));
        if(subghz_protocol_secplus_v1_check_fixed(fixed)) return fixed;
    }
    return 0;
}

static bool write_remote(Storage* storage, const char* path, uint32_t fixed) {
    uint64_t k = ((uint64_t)fixed << 32) | 0xE6000000ULL;
    uint8_t key[8];
    for(int i = 0; i < 8; i++) key[i] = (uint8_t)((k >> (56 - 8 * i)) & 0xFF);
    uint32_t freq = 315000000, bit = 42;

    FlipperFormat* out = flipper_format_file_alloc(storage);
    bool ok = false;
    if(flipper_format_file_open_always(out, path)) {
        ok = flipper_format_write_header_cstr(out, "Flipper SubGhz Key File", 1) &&
             flipper_format_write_uint32(out, "Frequency", &freq, 1) &&
             flipper_format_write_string_cstr(out, "Preset", "FuriHalSubGhzPresetOok650Async") &&
             flipper_format_write_string_cstr(out, "Protocol", "Security+ 1.0") &&
             flipper_format_write_uint32(out, "Bit", &bit, 1) &&
             flipper_format_write_hex(out, "Key", key, sizeof(key));
    }
    flipper_format_free(out);
    return ok;
}

static void write_result(Storage* storage, const char* text) {
    File* f = storage_file_alloc(storage);
    if(storage_file_open(f, RESULT_FILE, FSAM_WRITE, FSOM_CREATE_ALWAYS)) {
        storage_file_write(f, text, strlen(text));
    }
    storage_file_close(f);
    storage_file_free(f);
}

int32_t garagegen_app(char* p) {
    UNUSED(p);
    Storage* storage = furi_record_open(RECORD_STORAGE);

    uint32_t rfix = gen_valid_fixed();
    uint32_t lfix = gen_valid_fixed();
    bool ok = false;
    if(rfix && lfix && rfix != lfix) {
        bool r = write_remote(storage, "/ext/subghz/Rightfixed.sub", rfix);
        bool l = write_remote(storage, "/ext/subghz/Leftfixed.sub", lfix);
        ok = r && l;
    }

    char msg[64];
    if(ok) {
        snprintf(msg, sizeof(msg), "GEN R=%08lX L=%08lX", (unsigned long)rfix, (unsigned long)lfix);
    } else {
        snprintf(msg, sizeof(msg), "GEN ERR");
    }
    write_result(storage, msg);

    furi_record_close(RECORD_STORAGE);
    return ok ? 0 : -1;
}
