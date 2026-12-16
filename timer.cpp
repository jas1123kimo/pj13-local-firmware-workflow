#include <cstdint>
#include <iostream>
#include "candidate.h"

// Independent acceptance values reviewed against SIM-B R2, in microseconds.
bool check(const char* name, std::uint16_t ticks, unsigned target) {
    const unsigned actual = ticks * 20u;
    const bool ok = actual >= target && actual < target + 20u;
    std::cout << name << " target_us=" << target << " actual_us=" << actual
              << (ok ? " PASS" : " FAIL") << '\n';
    return ok;
}
int main() {
    bool page = check("program", PROGRAM, 1250);
    bool block = check("erase", ERASE, 4010);
    return page && block ? 0 : 1;
}
