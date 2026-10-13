#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

static void write_all(int fd, const unsigned char *buffer, size_t count) {
    while (count > 0U) {
        ssize_t written = write(fd, buffer, count);
        if (written < 0) {
            if (errno == EINTR) {
                continue;
            }
            _exit(73);
        }
        buffer += (size_t)written;
        count -= (size_t)written;
    }
}

static void print_hex(const char *label, const unsigned char *value, size_t length) {
    static const char alphabet[] = "0123456789abcdef";
    size_t index;
    (void)printf("%s=", label);
    for (index = 0; index < length; index++) {
        (void)putchar(alphabet[value[index] >> 4]);
        (void)putchar(alphabet[value[index] & 0x0f]);
    }
    (void)putchar('\n');
}

static uint64_t parse_u64(const char *text) {
    char *end = NULL;
    unsigned long long value;
    errno = 0;
    value = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0') {
        _exit(64);
    }
    return (uint64_t)value;
}

static void sleep_milliseconds(uint64_t milliseconds) {
    struct timespec delay = {
        .tv_sec = (time_t)(milliseconds / 1000U),
        .tv_nsec = (long)((milliseconds % 1000U) * 1000000U),
    };
    while (nanosleep(&delay, &delay) < 0 && errno == EINTR) {
    }
}

static int observe(int argc, char **argv) {
    char cwd[4096];
    int env_count = 0;
    int open_count = 0;
    int index;
    unsigned char byte;
    ssize_t stdin_count;

    if (getcwd(cwd, sizeof(cwd)) == NULL) {
        return 71;
    }
    while (environ[env_count] != NULL) {
        env_count++;
    }
    (void)printf("argc=%d\n", argc);
    for (index = 0; index < argc; index++) {
        char label[32];
        (void)snprintf(label, sizeof(label), "arg%d_hex", index);
        print_hex(label, (const unsigned char *)argv[index], strlen(argv[index]));
    }
    (void)printf("env_count=%d\n", env_count);
    for (index = 0; index < env_count; index++) {
        char label[32];
        (void)snprintf(label, sizeof(label), "env%d_hex", index);
        print_hex(
            label,
            (const unsigned char *)environ[index],
            strlen(environ[index])
        );
    }
    print_hex("cwd_hex", (const unsigned char *)cwd, strlen(cwd));
    (void)printf("uid=%ju\n", (uintmax_t)getuid());
    (void)printf("gid=%ju\n", (uintmax_t)getgid());
    (void)printf(
        "tty=%d,%d,%d\n",
        isatty(STDIN_FILENO),
        isatty(STDOUT_FILENO),
        isatty(STDERR_FILENO)
    );
    for (index = 0; index < 1024; index++) {
        errno = 0;
        if (fcntl(index, F_GETFD) >= 0 || errno != EBADF) {
            (void)printf("fd=%d\n", index);
            open_count++;
        }
    }
    (void)printf("open_fd_count=%d\n", open_count);
    stdin_count = read(STDIN_FILENO, &byte, 1U);
    (void)printf("stdin_eof=%d\n", stdin_count == 0 ? 1 : 0);
    return 0;
}

int main(int argc, char **argv) {
    const char *mode;

    if (argc < 2) {
        return 64;
    }
    mode = argv[1];
    if (strcmp(mode, "observe") == 0) {
        return observe(argc, argv);
    }
    if (strcmp(mode, "flood") == 0 && argc == 4) {
        uint64_t stdout_count = parse_u64(argv[2]);
        uint64_t stderr_count = parse_u64(argv[3]);
        unsigned char block[4096];
        memset(block, 0xa5, sizeof(block));
        while (stdout_count > 0U || stderr_count > 0U) {
            size_t out_part = stdout_count > sizeof(block)
                                  ? sizeof(block)
                                  : (size_t)stdout_count;
            size_t err_part = stderr_count > sizeof(block)
                                  ? sizeof(block)
                                  : (size_t)stderr_count;
            if (out_part > 0U) {
                write_all(STDOUT_FILENO, block, out_part);
                stdout_count -= out_part;
            }
            if (err_part > 0U) {
                write_all(STDERR_FILENO, block, err_part);
                stderr_count -= err_part;
            }
        }
        return 0;
    }
    if (strcmp(mode, "sleep-ms") == 0 && argc == 3) {
        sleep_milliseconds(parse_u64(argv[2]));
        return 0;
    }
    if (strcmp(mode, "ignore-term") == 0 && argc == 3) {
        (void)signal(SIGTERM, SIG_IGN);
        sleep_milliseconds(parse_u64(argv[2]));
        return 0;
    }
    if (strcmp(mode, "close-output-then-sleep") == 0 && argc == 3) {
        close(STDOUT_FILENO);
        close(STDERR_FILENO);
        sleep_milliseconds(parse_u64(argv[2]));
        return 0;
    }
    if (strcmp(mode, "read-path") == 0 && argc == 3) {
        unsigned char buffer[128];
        int fd = open(argv[2], O_RDONLY | O_CLOEXEC);
        ssize_t count;
        if (fd < 0) {
            return 69;
        }
        count = read(fd, buffer, sizeof(buffer));
        close(fd);
        if (count < 0) {
            return 69;
        }
        write_all(STDOUT_FILENO, buffer, (size_t)count);
        return 0;
    }
    return 64;
}
