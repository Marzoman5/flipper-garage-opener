// garagetx: headless FAP. Reads a saved Sub-GHz Security+ remote file, transmits it once
// using the firmware's own encoder (which advances the rolling counter), then saves the
// updated file back so the next press is a fresh code. Target path comes from the launch
// argument, or from /ext/apps_data/garagetx/target.txt if no argument is passed.
//
// Trigger over USB CLI:  loader open garagetx <path>     (or write target.txt then loader open garagetx)
// Result is written to   /ext/apps_data/garagetx/last.txt  as "OK <newkey>" or "ERR <reason>".

#include <furi.h>
#include <furi_hal.h>
#include <furi_hal_power.h>
#include <lib/subghz/devices/devices.h>
#include <lib/subghz/devices/preset.h>
#include <lib/subghz/devices/cc1101_configs.h>
#include <string.h>
#include <storage/storage.h>
#include <flipper_format/flipper_format.h>
#include <lib/subghz/transmitter.h>
#include <lib/subghz/environment.h>
#include <lib/subghz/subghz_protocol_registry.h>

#define TAG "garagetx"
#define DATA_DIR "/ext/apps_data/garagetx"
#define TARGET_FILE DATA_DIR "/target.txt"
#define RESULT_FILE DATA_DIR "/last.txt"
#define SUBGHZ_FILETYPE "Flipper SubGhz Key File"
#define SUBGHZ_VERSION 1

// Return the CC1101 register table for the named preset (Custom-preset data).
static const uint8_t* preset_regs(const char* name) {
    if(strcmp(name, "FuriHalSubGhzPresetOok270Async") == 0)
        return subghz_device_cc1101_preset_ook_270khz_async_regs;
    return subghz_device_cc1101_preset_ook_650khz_async_regs; // AM650 (Security+ 1.0)
}

static bool read_text_file(Storage* storage, const char* path, FuriString* out) {
    File* f = storage_file_alloc(storage);
    bool ok = false;
    if(storage_file_open(f, path, FSAM_READ, FSOM_OPEN_EXISTING)) {
        char buf[160];
        uint16_t n = storage_file_read(f, buf, sizeof(buf) - 1);
        if(n > 0) {
            buf[n] = 0;
            furi_string_set(out, buf);
            furi_string_trim(out);
            ok = !furi_string_empty(out);
        }
    }
    storage_file_close(f);
    storage_file_free(f);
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

int32_t garagetx_app(char* p) {
    Storage* storage = furi_record_open(RECORD_STORAGE);
    storage_common_mkdir(storage, DATA_DIR);

    FuriString* path = furi_string_alloc();
    if(p && *p) {
        furi_string_set(path, p);
        furi_string_trim(path);
        while(furi_string_start_with_str(path, "\"")) furi_string_right(path, 1);
        while(furi_string_end_with_str(path, "\"")) furi_string_left(path, furi_string_size(path) - 1);
    }
    if(furi_string_empty(path)) {
        read_text_file(storage, TARGET_FILE, path);
    }

    FuriString* preset = furi_string_alloc();
    FuriString* protocol = furi_string_alloc();
    uint32_t frequency = 0, bit = 0;
    uint8_t key[8] = {0};
    bool read_ok = false;

    if(!furi_string_empty(path)) {
        FlipperFormat* ff = flipper_format_file_alloc(storage);
        if(flipper_format_file_open_existing(ff, furi_string_get_cstr(path))) {
            read_ok = flipper_format_read_uint32(ff, "Frequency", &frequency, 1) &&
                      flipper_format_read_string(ff, "Preset", preset) &&
                      flipper_format_read_string(ff, "Protocol", protocol) &&
                      flipper_format_read_uint32(ff, "Bit", &bit, 1) &&
                      flipper_format_read_hex(ff, "Key", key, sizeof(key));
        }
        flipper_format_free(ff);
    }

    bool sent = false;
    uint8_t new_key[8] = {0};

    if(read_ok) {
        FlipperFormat* mem = flipper_format_string_alloc();
        flipper_format_write_header_cstr(mem, SUBGHZ_FILETYPE, SUBGHZ_VERSION);
        flipper_format_write_uint32(mem, "Frequency", &frequency, 1);
        flipper_format_write_string_cstr(mem, "Preset", furi_string_get_cstr(preset));
        flipper_format_write_string_cstr(mem, "Protocol", furi_string_get_cstr(protocol));
        flipper_format_write_uint32(mem, "Bit", &bit, 1);
        flipper_format_write_hex(mem, "Key", key, sizeof(key));
        uint32_t repeat = 8; // resend the same code several times per press for reliable reception
        flipper_format_write_uint32(mem, "Repeat", &repeat, 1);

        SubGhzEnvironment* env = subghz_environment_alloc();
        subghz_environment_set_protocol_registry(env, (void*)&subghz_protocol_registry);
        SubGhzTransmitter* tx = subghz_transmitter_alloc_init(env, furi_string_get_cstr(protocol));

        if(tx && subghz_transmitter_deserialize(tx, mem) == SubGhzProtocolStatusOk) {
            // deserialize() advanced the rolling counter and updated "Key" inside mem
            flipper_format_rewind(mem);
            flipper_format_read_hex(mem, "Key", new_key, sizeof(new_key));

            subghz_devices_init();
            const SubGhzDevice* device = subghz_devices_get_by_name("cc1101_int");
            if(device) {
                furi_hal_power_suppress_charge_enter();
                subghz_devices_begin(device);
                subghz_devices_reset(device);
                subghz_devices_idle(device);
                subghz_devices_load_preset(
                    device,
                    FuriHalSubGhzPresetCustom,
                    (uint8_t*)preset_regs(furi_string_get_cstr(preset)));
                subghz_devices_set_frequency(device, frequency);
                subghz_devices_set_tx(device);
                if(subghz_devices_start_async_tx(device, (void*)subghz_transmitter_yield, tx)) {
                    uint32_t guard = 0;
                    while(!subghz_devices_is_async_complete_tx(device) && guard < 3000) {
                        furi_delay_ms(2);
                        guard++;
                    }
                    subghz_devices_stop_async_tx(device);
                    sent = true;
                }
                subghz_devices_sleep(device);
                subghz_devices_end(device);
                furi_hal_power_suppress_charge_exit();
            }
            subghz_devices_deinit();
        }
        if(tx) subghz_transmitter_free(tx);
        subghz_environment_free(env);
        flipper_format_free(mem);
    }

    if(sent) {
        FlipperFormat* out = flipper_format_file_alloc(storage);
        if(flipper_format_file_open_always(out, furi_string_get_cstr(path))) {
            flipper_format_write_header_cstr(out, SUBGHZ_FILETYPE, SUBGHZ_VERSION);
            flipper_format_write_uint32(out, "Frequency", &frequency, 1);
            flipper_format_write_string_cstr(out, "Preset", furi_string_get_cstr(preset));
            flipper_format_write_string_cstr(out, "Protocol", furi_string_get_cstr(protocol));
            flipper_format_write_uint32(out, "Bit", &bit, 1);
            flipper_format_write_hex(out, "Key", new_key, sizeof(new_key));
        }
        flipper_format_free(out);

        char msg[80];
        snprintf(
            msg, sizeof(msg), "OK %02X%02X%02X%02X%02X%02X%02X%02X",
            new_key[0], new_key[1], new_key[2], new_key[3],
            new_key[4], new_key[5], new_key[6], new_key[7]);
        write_result(storage, msg);
    } else {
        write_result(storage, read_ok ? "ERR tx" : "ERR read");
    }

    furi_string_free(preset);
    furi_string_free(protocol);
    furi_string_free(path);
    furi_record_close(RECORD_STORAGE);
    return sent ? 0 : -1;
}
