// Demo only. TDBehavior prefixes the AES-128-CBC ciphertext with the key and IV
// XORed with the UTF-8 bytes of the partner used for collection.
const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
const sbox = new Uint8Array(256)
const inverseSbox = new Uint8Array(256)

function double(value) {
  return ((value << 1) ^ (value & 128 ? 0x11b : 0)) & 255
}

function multiply(left, right) {
  let result = 0
  while (right) {
    if (right & 1) result ^= left
    left = double(left)
    right >>>= 1
  }
  return result
}

// Build the AES substitution tables from the multiplicative inverses in GF(2^8).
function initializeTables() {
  let value = 1
  let inverse = 1
  sbox[0] = 0x63
  inverseSbox[0x63] = 0
  do {
    value = multiply(value, 3)
    inverse = multiply(inverse, 0xf6)
    let substituted = inverse ^ 0x63
    for (let shift = 1; shift < 5; shift += 1) {
      substituted ^= ((inverse << shift) | (inverse >>> (8 - shift))) & 255
    }
    sbox[value] = substituted
    inverseSbox[substituted] = value
  } while (value !== 1)
}
initializeTables()

function expandKey(key) {
  const keys = new Uint8Array(176)
  keys.set(key)
  let roundConstant = 1
  for (let offset = 16; offset < keys.length; offset += 4) {
    const word = keys.slice(offset - 4, offset)
    if (offset % 16 === 0) {
      const first = word[0]
      word[0] = sbox[word[1]] ^ roundConstant
      word[1] = sbox[word[2]]
      word[2] = sbox[word[3]]
      word[3] = sbox[first]
      roundConstant = double(roundConstant)
    }
    for (let i = 0; i < 4; i += 1) keys[offset + i] = keys[offset - 16 + i] ^ word[i]
  }
  return keys
}

const inverseMix = [14, 11, 13, 9]
function decryptBlock(block, keys) {
  const state = new Uint8Array(block)
  for (let i = 0; i < 16; i += 1) state[i] ^= keys[160 + i]
  for (let round = 9; round >= 0; round -= 1) {
    const previous = state.slice()
    for (let column = 0; column < 4; column += 1) {
      for (let row = 0; row < 4; row += 1) {
        const index = column * 4 + row
        state[index] = inverseSbox[previous[((column + 4 - row) % 4) * 4 + row]]
          ^ keys[round * 16 + index]
      }
    }
    if (round === 0) break
    previous.set(state)
    for (let offset = 0; offset < 16; offset += 4) {
      for (let row = 0; row < 4; row += 1) {
        let value = 0
        for (let i = 0; i < 4; i += 1) {
          value ^= multiply(previous[offset + (row + i) % 4], inverseMix[i])
        }
        state[offset + row] = value
      }
    }
  }
  return state
}

function decryptPayload(payload, partner) {
  if (typeof payload !== 'string' || !payload) throw new Error('请先 collect 获取 payload')
  if (typeof partner !== 'string' || !partner) throw new Error('缺少采集时的 partner')
  if (!/^[A-Za-z0-9_-]+$/.test(payload) || payload.length % 4 === 1) {
    throw new Error('payload 格式无效')
  }
  const bytes = new Uint8Array(Math.floor(payload.length * 6 / 8))
  if (bytes.length < 48 || bytes.length % 16 !== 0) throw new Error('payload 长度无效')
  let bits = 0
  let count = 0
  let index = 0
  for (let i = 0; i < payload.length; i += 1) {
    bits = (bits << 6) | alphabet.indexOf(payload[i])
    count += 6
    if (count >= 8) {
      count -= 8
      bytes[index++] = (bits >>> count) & 255
    }
  }
  const partnerBytes = encodeURIComponent(partner).match(/%[0-9A-F]{2}|./g)
    .map(part => part.length === 1 ? part.charCodeAt(0) : parseInt(part.slice(1), 16))
  for (let i = 0; i < 32; i += 1) bytes[i] ^= partnerBytes[i % partnerBytes.length]

  const keys = expandKey(bytes.subarray(0, 16))
  const plain = new Uint8Array(bytes.length - 32)
  let previous = bytes.subarray(16, 32)
  for (let offset = 32; offset < bytes.length; offset += 16) {
    const block = bytes.subarray(offset, offset + 16)
    const decrypted = decryptBlock(block, keys)
    for (let i = 0; i < 16; i += 1) plain[offset - 32 + i] = decrypted[i] ^ previous[i]
    previous = block
  }
  const padding = plain[plain.length - 1]
  if (padding < 1 || padding > 16 || !plain.subarray(-padding).every(byte => byte === padding)) {
    throw new Error('payload 解密失败，请确认采集时使用的 partner')
  }
  const encoded = Array.from(plain.subarray(0, plain.length - padding),
    byte => '%' + ('0' + byte.toString(16)).slice(-2)).join('')
  return JSON.parse(decodeURIComponent(encoded))
}

// Keep in sync with src/internal/utils/field_names.js for file:// demos.
const demoFieldNames = {
    i2: 'text_input_text_removed_all_count',
    t6: 'text_input_chars_except_num_and_letters_count',
    i4: 'application_navi_count',
    i6: 'client_activity_session_time_spent_total',
    i7: 'application_as_background_count',
    i8: 'application_as_foreground_count',
    f0: 'scroll_path_length',
    f23: 'scroll_curve_length',
    f2: 'scale_total_events_count',
    f25: 'touch_deep_list',
    f26: 'touch_deep_area_list',
    a1: 'text_input_rage_actions_count',
    a4: 'scale_rage_actions_count',
    s0: 'device_orientation_count',
    s1: 'device_orientation_rage_actions_count',
    s5: 'gyroscope_x_rage_actions_count',
    s6: 'gyroscope_y_rage_actions_count',
    s7: 'gyroscope_z_rage_actions_count',
    s8: 'accelerometer_g_rage_actions_count',
    s9: 'gyroscope_total_events_count',
    s10: 'accelerometer_total_events_count',
    s11: 'gyroscope_attitude',
    s12: 'accelerometer_attitude',
    o: 'observation',
    i0: 'input_delete_actions_count',
    i1: 'input_insert_actions_count',
    i3: 'client_interactions_time_spent_total',
    i5: 'client_interactions_tracked_events_count',
    i9: 'input_cut_actions_count',
    i10: 'input_copy_actions_count',
    i11: 'input_paste_actions_count',
    i12: 'application_navi_info',
    t0: 'text_input_speed',
    t3: 'input_start_with_lower_count',
    t4: 'input_start_with_upper_count',
    t5: 'input_start_with_number_count',
    t7: 'input_from_beginning_count',
    t8: 'input_from_inside_count',
    t9: 'input_from_end_count',
    t10: 'touch_prop_force_avg',
    t11: 'touch_prop_force_min',
    t12: 'touch_prop_force_max',
    t13: 'keyboard_total_keys_pressed_count',
    t14: 'keyboard_is_trusted_key_count',
    t17: 'keyboard_symbol_key_pressed_count',
    t21: 'keyboard_cut_keys_pressed_count',
    t22: 'keyboard_copy_keys_pressed_count',
    t23: 'keyboard_paste_keys_pressed_count',
    t26: 'keyboard_shift_key_pressed_count',
    t28: 'keyboard_delete_key_pressed_count',
    t29: 'keyboard_backspace_key_pressed_count',
    t30: 'keyboard_shift_delete_actions_count',
    t31: 'keyboard_ctrl_alt_delete_actions_count',
    t32: 'keyboard_typing_speed',
    t33: 'text_input_count',
    t34: 'text_input_source',
    t35: 'text_input_interval_cv_list',
    f4: 'text_input_total_events_count',
    f5: 'touch_total_events_count',
    f6: 'scroll_total_events_count',
    f7: 'mouse_moving_speed',
    f8: 'click_total_events_count',
    f9: 'mouse_moving_path_length',
    f10: 'touch_actions_speed',
    f11: 'mouse_hover_total_events_count',
    f12: 'mouse_hover_time_spent_total',
    f14: 'touch_in_main_area_ratio',
    f15: 'touch_main_area_center',
    f16: 'touch_repeat_seq_length',
    f17: 'touch_repeat_seq_count',
    f18: 'touch_repeat_seq_similar',
    f19: 'touch_same_point_count',
    f22: 'touch_center_offset_list',
    f24: 'mouse_moving_curve_length',
    f27: 'click_center_offset_list',
    a0: 'touch_rage_actions_count',
    a5: 'click_rage_actions_count',
    a6: 'mouse_rage_actions_count',
    a7: 'keyboard_rage_actions_count',
}

function mapObservationFields(observation) {
    const names = {
        1: 'touch_max_speed', 2: 'touch_interval_cv_list', 3: 'sport_extrema_list',
        4: 'click_max_speed', 5: 'click_interval_cv_list',
        6: 'click_deep_list', 7: 'click_deep_area_list'
    }
    return Object.fromEntries(Object.entries(observation).map(([key, value]) => [names[key] || key, value]))
}

function mapPayloadFields(decoded) {
    return Object.fromEntries(Object.entries(decoded).map(([key, value]) => [
        Object.prototype.hasOwnProperty.call(demoFieldNames, key) ? demoFieldNames[key] : key,
        (key === 'o' || key === 'observation') && value && typeof value === 'object'
            ? mapObservationFields(value) : value
    ]))
}
