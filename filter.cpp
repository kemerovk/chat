// filter.cpp
#ifdef _WIN32
    #define EXPORT extern "C" __declspec(dllexport)
#else
    #define EXPORT extern "C"
#endif

#include <cstring>

EXPORT int contains_banned_word(const char* message) {
    if (!message) return 0;

    const char* banned[] = {
        "дурак", "идиот", "глупый", "тупой", "редиска",
        "попа", "дура", "stupid", "idiot", "fool",
        nullptr
    };

    for (int i = 0; banned[i] != nullptr; ++i) {
        if (strstr(message, banned[i]) != nullptr) {
            return 1;
        }
    }
    return 0;
}