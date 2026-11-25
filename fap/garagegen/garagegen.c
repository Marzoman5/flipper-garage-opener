// garagegen: headless FAP. Generates two fresh unique Security+ 1.0 remotes with firmware-
// validated serials -> /ext/subghz/Rightfixed.sub and /ext/subghz/Leftfixed.sub. No transmission.
//
// A valid Security+ 1.0 "fixed" (high 32 bits of Key) must satisfy:
//   * fixed <= 0xCFD41B90          (3^20 - 1; enforced by the firmware encoder)
//   * (fixed / 9) % 3 != 0         (subghz_protocol_secplus_v1_check_fixed)
// To be certain, each candidate is also run through the real encoder (subghz_transmitter_
// deserialize) - the same path the Sub-GHz app uses when loading a file - and only kept if
// it returns Ok. Rolling counter starts at 0xE6000000.
//
// Run:  loader open /ext/apps/Sub-GHz/garagegen.fap
// Result -> /ext/apps_data/garagetx/last.txt  as "GEN R=<fixed> L=<fixed>" or "GEN ERR".

#include <furi.h>
#include <furi_hal.h>
#include <furi_hal_random.h>
#include <string.h>
#include <storage/storage.h>
#include <flipper_format/flipper_format.h>
#include <lib/subghz/transmitter.h>
#include <lib/subghz/environment.h>
#include <lib/subghz/subghz_protocol_registry.h>
#include <lib/subghz/protocols/public_api.h>

#define RESULT_FILE "/ext/apps_data/garagetx/last.txt"
#define SECPLUS_V1_FIXED_MAX 0xCFD41B90u // 3^20 - 1

static void key_from_fixed(uint32_t fixed, uint8_t key[8]) {
    uint64_t k = ((uint64_t)fixed << 32) | 0xE6000000ULL;
    for(int i = 0; i < 8; i++) key[i] = (uint8_t)((k >> (56 - 8 * i)) & 0xFF);
}

static void write_fields(FlipperFormat* ff, const uint8_t key[8]) {
    uint32_t freq = 315000000, bit = 42;
    flipper_format_write_header_cstr(ff, "Flipper SubGhz Key File", 1);
    flipper_format_write_uint32(ff, "Frequency", &freq, 1);
    flipper_format_write_string_cstr(ff, "Preset", "FuriHalSubGhzPresetOok650Async");
    flipper_format_write_string_cstr(ff, "Protocol", "Security+ 1.0");
    flipper_format_write_uint32(ff, "Bit", &bit, 1);
    flipper_format_write_hex(ff, "Key", key, 8);
}

// Run the candidate through the firmware encoder - the same validation the app does on load.
static bool encoder_accepts(SubGhzEnvironment* env, uint32_t fixed) {
    uint8_t key[8];
    key_from_fixed(fixed, key);
    FlipperFormat* mem = flipper_format_string_alloc();
    write_fields(mem, key);
    SubGhzTransmitter* tx = subghz_transmitter_alloc_init(env, "Security+ 1.0");
    bool ok = tx && (subghz_transmitter_deserialize(tx, mem) == SubGhzProtocolStatusOk);
    if(tx) subghz_transmitter_free(tx);
    flipper_format_free(mem);
    return ok;
}

static uint32_t gen_valid_fixed(SubGhzEnvironment* env) {
    for(uint32_t i = 0; i < 1000000; i++) {
        uint32_t fixed;
        furi_hal_random_fill_buf((uint8_t*)&fixed, sizeof(fixed));
        if(fixed > SECPLUS_V1_FIXED_MAX) continue;
        if(!subghz_protocol_secplus_v1_check_fixed(fixed)) continue;
        if(encoder_accepts(env, fixed)) return fixed;
    }
    return 0;
}

static bool write_remote(Storage* storage, const char* path, uint32_t fixed) {
    uint8_t key[8];
    key_from_fixed(fixed, key);
    FlipperFormat* out = flipper_format_file_alloc(storage);
    bool ok = false;
    if(flipper_format_file_open_always(out, path)) {
        write_fields(out, key);
        ok = true;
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
    SubGhzEnvironment* env = subghz_environment_alloc();
    subghz_environment_set_protocol_registry(env, (void*)&subghz_protocol_registry);

    uint32_t rfix = gen_valid_fixed(env);
    uint32_t lfix = gen_valid_fixed(env);
    bool ok = false;
    if(rfix && lfix && rfix != lfix) {
        ok = write_remote(storage, "/ext/subghz/Rightfixed.sub", rfix) &&
             write_remote(storage, "/ext/subghz/Leftfixed.sub", lfix);
    }

    char msg[64];
    if(ok) {
        snprintf(msg, sizeof(msg), "GEN R=%08lX L=%08lX", (unsigned long)rfix, (unsigned long)lfix);
    } else {
        snprintf(msg, sizeof(msg), "GEN ERR");
    }
    write_result(storage, msg);

    subghz_environment_free(env);
    furi_record_close(RECORD_STORAGE);
    return ok ? 0 : -1;
}
