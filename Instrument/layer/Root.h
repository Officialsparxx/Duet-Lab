#pragma once
#include "bank/Bank.h"
namespace carbon {
inline int rootAtC(int index, int mode) {
    const int recorded = bank[index].root;
    return mode == 0 ? recorded : mode == 1 ? 12*((recorded+6)/12) : 24;
}
} // namespace carbon
