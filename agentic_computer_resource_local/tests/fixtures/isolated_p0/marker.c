#include <errno.h>
#include <unistd.h>

#if defined(__linux__)

int main(void) {
    char marker = 'P';
    ssize_t written;
    do {
        written = write(3, &marker, 1);
    } while (written < 0 && errno == EINTR);
    return written == 1 ? 0 : 1;
}

#else

int main(void) {
    return 125;
}

#endif
