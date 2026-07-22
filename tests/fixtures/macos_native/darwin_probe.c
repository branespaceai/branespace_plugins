#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

static int write_all(int fd, const unsigned char *data, size_t length) {
    size_t offset = 0;
    while (offset < length) {
        ssize_t written = write(fd, data + offset, length - offset);
        if (written < 0 && errno == EINTR) {
            continue;
        }
        if (written <= 0) {
            return -1;
        }
        offset += (size_t)written;
    }
    return 0;
}

static int sleep_milliseconds(uint64_t milliseconds) {
    struct timespec remaining;
    remaining.tv_sec = (time_t)(milliseconds / UINT64_C(1000));
    remaining.tv_nsec = (long)((milliseconds % UINT64_C(1000)) * UINT64_C(1000000));
    while (nanosleep(&remaining, &remaining) < 0) {
        if (errno != EINTR) {
            return -1;
        }
    }
    return 0;
}

static int parse_u64(const char *text, uint64_t maximum, uint64_t *value_out) {
    char *end = NULL;
    unsigned long long parsed;

    if (text == NULL || text[0] == '\0' || text[0] == '-') {
        return -1;
    }
    errno = 0;
    parsed = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || parsed > maximum) {
        return -1;
    }
    *value_out = (uint64_t)parsed;
    return 0;
}

static int emit_hex(const char *name, const unsigned char *data, size_t length) {
    static const char digits[] = "0123456789abcdef";
    size_t index;

    if (printf("%s=", name) < 0) {
        return -1;
    }
    for (index = 0; index < length; ++index) {
        unsigned char value = data[index];
        if (putchar(digits[value >> 4]) == EOF || putchar(digits[value & 0x0f]) == EOF) {
            return -1;
        }
    }
    return putchar('\n') == EOF ? -1 : 0;
}

static int write_marker(const char *path, pid_t pid) {
    char payload[64];
    int length;
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR);
    if (fd < 0) {
        return -1;
    }
    length = snprintf(payload, sizeof(payload), "%ld\n", (long)pid);
    if (length <= 0 || (size_t)length >= sizeof(payload) ||
        write_all(fd, (const unsigned char *)payload, (size_t)length) < 0) {
        (void)close(fd);
        return -1;
    }
    return close(fd);
}

static int observe_mode(int argc, char **argv) {
    char cwd[4096];
    uint64_t sentinel_raw;
    int sentinel_fd;
    int stdin_state;
    int index;
    mode_t previous_umask;

    if (argc < 3 || parse_u64(argv[2], 1048576, &sentinel_raw) < 0) {
        return 64;
    }
    sentinel_fd = (int)sentinel_raw;
    if (getcwd(cwd, sizeof(cwd)) == NULL) {
        return 65;
    }

    printf("ARGC=%d\n", argc);
    for (index = 0; index < argc; ++index) {
        char name[32];
        int length = snprintf(name, sizeof(name), "ARGV_%d", index);
        if (length <= 0 || (size_t)length >= sizeof(name) ||
            emit_hex(name, (const unsigned char *)argv[index], strlen(argv[index])) < 0) {
            return 66;
        }
    }
    if (emit_hex("CWD", (const unsigned char *)cwd, strlen(cwd)) < 0) {
        return 67;
    }
    for (index = 0; environ[index] != NULL; ++index) {
        if (emit_hex(
                "ENV", (const unsigned char *)environ[index], strlen(environ[index])) < 0) {
            return 68;
        }
    }

    previous_umask = umask(S_IRWXG | S_IRWXO);
    (void)umask(previous_umask);
    errno = 0;
    stdin_state = (int)read(STDIN_FILENO, cwd, 1);
    printf("UID=%lu\n", (unsigned long)getuid());
    printf("EUID=%lu\n", (unsigned long)geteuid());
    printf("GID=%lu\n", (unsigned long)getgid());
    printf("EGID=%lu\n", (unsigned long)getegid());
    printf("UMASK=%03o\n", (unsigned int)previous_umask);
    printf("STDIN_READ=%d\n", stdin_state);
    printf("STDIN_TTY=%d\n", isatty(STDIN_FILENO) == 1 ? 1 : 0);
    printf("STDOUT_TTY=%d\n", isatty(STDOUT_FILENO) == 1 ? 1 : 0);
    printf("STDERR_TTY=%d\n", isatty(STDERR_FILENO) == 1 ? 1 : 0);
    errno = 0;
    printf(
        "SENTINEL_OPEN=%d\n",
        fcntl(sentinel_fd, F_GETFD) >= 0 || errno != EBADF ? 1 : 0);
    printf("PID=%ld\n", (long)getpid());
    printf("PGID=%ld\n", (long)getpgrp());
    printf("SID=%ld\n", (long)getsid(0));
    return fflush(stdout) == 0 ? 0 : 69;
}

static void fill_pattern(
    unsigned char *buffer, size_t length, uint64_t offset, unsigned int salt) {
    size_t index;
    for (index = 0; index < length; ++index) {
        uint64_t position = offset + (uint64_t)index;
        buffer[index] = (unsigned char)((position * UINT64_C(131) + salt) & UINT64_C(255));
    }
}

static int duplex_mode(int argc, char **argv) {
    unsigned char stdout_buffer[4096];
    unsigned char stderr_buffer[4096];
    uint64_t stdout_count;
    uint64_t stderr_count;
    uint64_t sleep_ms;
    uint64_t exit_code;
    uint64_t stdout_offset = 0;
    uint64_t stderr_offset = 0;

    if (argc != 6 || parse_u64(argv[2], UINT64_C(16777216), &stdout_count) < 0 ||
        parse_u64(argv[3], UINT64_C(16777216), &stderr_count) < 0 ||
        parse_u64(argv[4], UINT64_C(60000), &sleep_ms) < 0 ||
        parse_u64(argv[5], UINT64_C(255), &exit_code) < 0) {
        return 64;
    }
    while (stdout_offset < stdout_count || stderr_offset < stderr_count) {
        if (stdout_offset < stdout_count) {
            size_t length = (size_t)(stdout_count - stdout_offset);
            if (length > sizeof(stdout_buffer)) {
                length = sizeof(stdout_buffer);
            }
            fill_pattern(stdout_buffer, length, stdout_offset, 17U);
            if (write_all(STDOUT_FILENO, stdout_buffer, length) < 0) {
                return 70;
            }
            stdout_offset += (uint64_t)length;
        }
        if (stderr_offset < stderr_count) {
            size_t length = (size_t)(stderr_count - stderr_offset);
            if (length > sizeof(stderr_buffer)) {
                length = sizeof(stderr_buffer);
            }
            fill_pattern(stderr_buffer, length, stderr_offset, 83U);
            if (write_all(STDERR_FILENO, stderr_buffer, length) < 0) {
                return 71;
            }
            stderr_offset += (uint64_t)length;
        }
    }
    if (sleep_milliseconds(sleep_ms) < 0) {
        return 72;
    }
    return (int)exit_code;
}

static int signal_mode(int argc, char **argv) {
    uint64_t signal_number;
    if (argc != 3 || parse_u64(argv[2], UINT64_C(127), &signal_number) < 0 ||
        signal_number == 0) {
        return 64;
    }
    if (raise((int)signal_number) != 0) {
        return 73;
    }
    return 74;
}

static int ready_sleep_mode(int argc, char **argv) {
    uint64_t sleep_ms;
    uint64_t ignore_term;
    uint64_t close_stdio;
    if (argc != 6 || parse_u64(argv[3], UINT64_C(60000), &sleep_ms) < 0 ||
        parse_u64(argv[4], UINT64_C(1), &ignore_term) < 0 ||
        parse_u64(argv[5], UINT64_C(1), &close_stdio) < 0) {
        return 64;
    }
    if (ignore_term != 0 && signal(SIGTERM, SIG_IGN) == SIG_ERR) {
        return 75;
    }
    if (write_marker(argv[2], getpid()) < 0) {
        return 76;
    }
    if (close_stdio != 0) {
        (void)close(STDOUT_FILENO);
        (void)close(STDERR_FILENO);
    }
    return sleep_milliseconds(sleep_ms) == 0 ? 0 : 77;
}

static int touch_mode(int argc, char **argv) {
    static const unsigned char payload[] = "touched\n";
    int fd;
    if (argc != 3) {
        return 64;
    }
    fd = open(argv[2], O_WRONLY | O_CREAT | O_TRUNC, S_IRUSR | S_IWUSR);
    if (fd < 0) {
        return 78;
    }
    if (write_all(fd, payload, sizeof(payload) - 1U) < 0 || close(fd) < 0) {
        return 79;
    }
    return 0;
}

static int tree_mode(int argc, char **argv) {
    static const unsigned char ready_byte[] = {0x72};
    uint64_t delay_ms;
    int detached;
    int ready_pipe[2];
    pid_t child;
    unsigned char observed_ready;
    ssize_t ready_count;

    if (argc != 6 || parse_u64(argv[5], UINT64_C(60000), &delay_ms) < 0) {
        return 64;
    }
    if (strcmp(argv[2], "same-group") == 0) {
        detached = 0;
    } else if (strcmp(argv[2], "detached") == 0) {
        detached = 1;
    } else {
        return 64;
    }
    if (pipe(ready_pipe) < 0) {
        return 80;
    }
    child = fork();
    if (child < 0) {
        (void)close(ready_pipe[0]);
        (void)close(ready_pipe[1]);
        return 81;
    }
    if (child == 0) {
        (void)close(ready_pipe[0]);
        if (detached != 0 && setsid() < 0) {
            _exit(82);
        }
        if (signal(SIGTERM, SIG_IGN) == SIG_ERR) {
            _exit(83);
        }
        if (write_all(ready_pipe[1], ready_byte, sizeof(ready_byte)) < 0 ||
            close(ready_pipe[1]) < 0) {
            _exit(84);
        }
        if (sleep_milliseconds(delay_ms) < 0 || write_marker(argv[4], getpid()) < 0) {
            _exit(85);
        }
        _exit(0);
    }
    (void)close(ready_pipe[1]);
    do {
        ready_count = read(ready_pipe[0], &observed_ready, sizeof(observed_ready));
    } while (ready_count < 0 && errno == EINTR);
    if (close(ready_pipe[0]) < 0 || ready_count != 1 ||
        observed_ready != ready_byte[0]) {
        (void)kill(child, SIGKILL);
        while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {
        }
        return 86;
    }
    if (write_marker(argv[3], child) < 0) {
        (void)kill(child, SIGKILL);
        while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {
        }
        return 87;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        return 64;
    }
    if (strcmp(argv[1], "observe") == 0) {
        return observe_mode(argc, argv);
    }
    if (strcmp(argv[1], "duplex") == 0) {
        return duplex_mode(argc, argv);
    }
    if (strcmp(argv[1], "signal") == 0) {
        return signal_mode(argc, argv);
    }
    if (strcmp(argv[1], "ready-sleep") == 0) {
        return ready_sleep_mode(argc, argv);
    }
    if (strcmp(argv[1], "touch") == 0) {
        return touch_mode(argc, argv);
    }
    if (strcmp(argv[1], "tree") == 0) {
        return tree_mode(argc, argv);
    }
    return 64;
}
