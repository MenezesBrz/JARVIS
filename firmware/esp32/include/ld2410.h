// Leitor dos quadros de dados do HLK-LD2410C (modo básico e de engenharia).
// Quadro: F4 F3 F2 F1 | tamanho (2, LE) | dados | F8 F7 F6 F5
#pragma once
#include <stdint.h>
#include <string.h>

struct Ld2410Report {
  uint8_t state;  // 0 nada, 1 movimento, 2 parado, 3 ambos
  uint16_t movingCm, stationaryCm, detectionCm;
};

class Ld2410Parser {
 public:
  bool feed(uint8_t byte, Ld2410Report &out) {
    static const uint8_t HEAD[4] = {0xF4, 0xF3, 0xF2, 0xF1};
    static const uint8_t TAIL[4] = {0xF8, 0xF7, 0xF6, 0xF5};
    if (size_ < 4) {
      if (byte == HEAD[size_]) buffer_[size_++] = byte;
      else size_ = (byte == HEAD[0]) ? (buffer_[0] = byte, 1) : 0;
      return false;
    }
    buffer_[size_++] = byte;
    if (size_ < 6) return false;
    size_t length = buffer_[4] | (buffer_[5] << 8);
    if (length < 11 || length + 10 > sizeof(buffer_)) {
      size_ = 0;
      return false;
    }
    if (size_ < length + 10) return false;
    size_ = 0;
    const uint8_t *d = buffer_ + 6;
    if (memcmp(d + length, TAIL, 4) != 0 || d[1] != 0xAA || d[2] > 3) return false;
    out.state = d[2];
    out.movingCm = d[3] | (d[4] << 8);
    out.stationaryCm = d[6] | (d[7] << 8);
    out.detectionCm = d[9] | (d[10] << 8);
    return true;
  }

 private:
  uint8_t buffer_[64];
  size_t size_ = 0;
};
