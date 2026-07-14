#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#if defined(__linux__)

#include <linux/close_range.h>
#include <linux/sched.h>
#include <sys/syscall.h>

#ifndef AT_EMPTY_PATH
#define AT_EMPTY_PATH 0x1000
#endif

#define READY_MAGIC UINT64_C(0x4252414e45523031)
#define RELEASE_MAGIC UINT64_C(0x4252414e45524c31)
#define FIXED_NONCE UINT64_C(0xb8176a4cd3320ef1)

struct ready_message {
    uint64_t magic;
    uint64_t nonce;
    int64_t pid;
};

struct release_message {
    uint64_t magic;
    uint64_t nonce;
};

static int parse_fd(const char *text) {
    char *end = NULL;
    long value;
    errno = 0;
    value = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || value < 0 || value > INT32_MAX) {
        return -1;
    }
    return (int)value;
}

static int sibling_directory(void) {
    char path[4096];
    char *slash;
    ssize_t length = readlink("/proc/self/exe", path, sizeof(path) - 1U);
    if (length <= 0 || length >= (ssize_t)sizeof(path)) {
        return -1;
    }
    path[length] = '\0';
    slash = strrchr(path, '/');
    if (slash == NULL) {
        return -1;
    }
    *slash = '\0';
    return open(path, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
}

static bool leaf_members_are_exact(int leaf_fd, pid_t expected) {
    char buffer[256];
    char *cursor;
    int member_fd = openat(leaf_fd, "cgroup.procs", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    ssize_t count;
    long member;
    char *end = NULL;

    if (member_fd < 0) {
        return false;
    }
    count = read(member_fd, buffer, sizeof(buffer) - 1U);
    close(member_fd);
    if (count <= 0 || count >= (ssize_t)sizeof(buffer)) {
        return false;
    }
    buffer[count] = '\0';
    cursor = buffer;
    errno = 0;
    member = strtol(cursor, &end, 10);
    if (errno != 0 || end == cursor || member != (long)expected || *end != '\n') {
        return false;
    }
    return end[1] == '\0';
}

static bool leaf_is_empty(int leaf_fd) {
    char byte;
    int member_fd = openat(leaf_fd, "cgroup.procs", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    ssize_t count;

    if (member_fd < 0) {
        return false;
    }
    count = read(member_fd, &byte, 1);
    close(member_fd);
    return count == 0;
}

static bool control_equals(int leaf_fd, const char *name, const char *expected) {
    char buffer[128];
    int fd = openat(leaf_fd, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    ssize_t count;
    size_t expected_length = strlen(expected);

    if (fd < 0) {
        return false;
    }
    count = read(fd, buffer, sizeof(buffer));
    close(fd);
    return count == (ssize_t)expected_length &&
           memcmp(buffer, expected, expected_length) == 0;
}

static bool limits_are_exact(int leaf_fd) {
    return control_equals(leaf_fd, "memory.max", "268435456\n") &&
           control_equals(leaf_fd, "memory.swap.max", "0\n") &&
           control_equals(leaf_fd, "memory.oom.group", "1\n") &&
           control_equals(leaf_fd, "pids.max", "64\n") &&
           control_equals(leaf_fd, "cpu.max", "10000 100000\n");
}

static bool wait_child_exact(pid_t child, int *status) {
    pid_t waited;
    do {
        waited = waitpid(child, status, 0);
    } while (waited < 0 && errno == EINTR);
    return waited == child;
}

static bool pidfd_matches(int pidfd, pid_t expected) {
    char path[64];
    char buffer[512];
    int fd;
    ssize_t count;
    char *pid_line;
    long observed;

    (void)snprintf(path, sizeof(path), "/proc/self/fdinfo/%d", pidfd);
    fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) {
        return false;
    }
    count = read(fd, buffer, sizeof(buffer) - 1U);
    close(fd);
    if (count <= 0) {
        return false;
    }
    buffer[count] = '\0';
    pid_line = strstr(buffer, "Pid:\t");
    if (pid_line == NULL) {
        return false;
    }
    observed = strtol(pid_line + 5, NULL, 10);
    return observed == (long)expected;
}

static int receive_ready(int socket_fd, struct ready_message *ready, int *pidfd) {
    struct msghdr header;
    struct iovec vector;
    unsigned char control[CMSG_SPACE(sizeof(int))];
    struct cmsghdr *control_header;
    ssize_t count;

    memset(&header, 0, sizeof(header));
    memset(control, 0, sizeof(control));
    vector.iov_base = ready;
    vector.iov_len = sizeof(*ready);
    header.msg_iov = &vector;
    header.msg_iovlen = 1;
    header.msg_control = control;
    header.msg_controllen = sizeof(control);
    count = recvmsg(socket_fd, &header, 0);
    if (count != (ssize_t)sizeof(*ready) || header.msg_flags != 0) {
        return -1;
    }
    control_header = CMSG_FIRSTHDR(&header);
    if (control_header == NULL || control_header->cmsg_level != SOL_SOCKET ||
        control_header->cmsg_type != SCM_RIGHTS ||
        control_header->cmsg_len != CMSG_LEN(sizeof(int))) {
        return -1;
    }
    memcpy(pidfd, CMSG_DATA(control_header), sizeof(*pidfd));
    return 0;
}

static void child_stage(int barrier_fd, int trampoline_fd, int marker_fd, int marker_write) {
    char *trampoline_argv[] = {(char *)"p0-release-trampoline", NULL};
    char *trampoline_env[] = {NULL};
    int safe_barrier = fcntl(barrier_fd, F_DUPFD_CLOEXEC, 20);
    int safe_trampoline = fcntl(trampoline_fd, F_DUPFD_CLOEXEC, 20);
    int safe_marker = fcntl(marker_fd, F_DUPFD_CLOEXEC, 20);
    int safe_notify = fcntl(marker_write, F_DUPFD_CLOEXEC, 20);

    if (safe_barrier < 0 || safe_trampoline < 0 || safe_marker < 0 ||
        safe_notify < 0 || dup3(safe_barrier, 3, 0) < 0 ||
        dup3(safe_marker, 4, 0) < 0 || dup3(safe_notify, 5, 0) < 0 ||
        dup3(safe_trampoline, 6, O_CLOEXEC) < 0 ||
        syscall(SYS_close_range, 7U, ~0U, 0U) < 0) {
        _exit(80);
    }
    syscall(SYS_execveat, 6, "", trampoline_argv, trampoline_env, AT_EMPTY_PATH);
    _exit(81);
}

int main(int argc, char **argv) {
    int leaf_fd;
    const char *mode;
    int directory_fd;
    int trampoline_fd;
    int marker_fd;
    int barrier[2];
    int marker_pipe[2];
    int initial_pidfd = -1;
    struct clone_args args;
    pid_t child;
    struct pollfd marker_poll;
    struct pollfd barrier_poll;
    struct ready_message ready;
    int trampoline_pidfd = -1;
    struct release_message release = {
        .magic = RELEASE_MAGIC,
        .nonce = FIXED_NONCE,
    };
    char marker = '\0';
    int status;
    bool negative;
    bool marker_seen;
    bool injection_ok = true;

    if (argc != 3) {
        return 64;
    }
    leaf_fd = parse_fd(argv[1]);
    mode = argv[2];
    if (leaf_fd < 0 ||
        (strcmp(mode, "valid") != 0 && strcmp(mode, "bad-release") != 0 &&
         strcmp(mode, "eof") != 0)) {
        return 64;
    }
    negative = strcmp(mode, "valid") != 0;
    directory_fd = sibling_directory();
    trampoline_fd = openat(
        directory_fd,
        "p0_trampoline",
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW
    );
    marker_fd = openat(
        directory_fd,
        "p0_marker",
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW
    );
    if (directory_fd < 0 || trampoline_fd < 0 || marker_fd < 0 ||
        !leaf_is_empty(leaf_fd) ||
        socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, barrier) < 0 ||
        pipe2(marker_pipe, O_CLOEXEC | O_NONBLOCK) < 0) {
        (void)printf(
            "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
            "\"status\":\"FAIL\",\"reason\":\"setup_failed\"}\n",
            mode
        );
        return 1;
    }

    memset(&args, 0, sizeof(args));
    args.flags = CLONE_INTO_CGROUP | CLONE_PIDFD;
    args.pidfd = (uint64_t)(uintptr_t)&initial_pidfd;
    args.cgroup = (uint64_t)leaf_fd;
    args.exit_signal = SIGCHLD;
    child = (pid_t)syscall(SYS_clone3, &args, sizeof(args));
    if (child < 0) {
        (void)printf(
            "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
            "\"status\":\"UNAVAILABLE\",\"reason\":\"clone3_failed\"}\n",
            mode
        );
        return 125;
    }
    if (child == 0) {
        close(barrier[0]);
        close(marker_pipe[0]);
        child_stage(barrier[1], trampoline_fd, marker_fd, marker_pipe[1]);
    }

    close(barrier[1]);
    close(marker_pipe[1]);
    marker_poll.fd = marker_pipe[0];
    marker_poll.events = POLLIN;
    barrier_poll.fd = barrier[0];
    barrier_poll.events = POLLIN | POLLHUP;
    (void)usleep(200000U);
    if (poll(&marker_poll, 1, 0) != 0 || poll(&barrier_poll, 1, 1000) != 1 ||
        receive_ready(barrier[0], &ready, &trampoline_pidfd) < 0 ||
        ready.magic != READY_MAGIC || ready.nonce != FIXED_NONCE ||
        ready.pid != (int64_t)child || !pidfd_matches(initial_pidfd, child) ||
        !pidfd_matches(trampoline_pidfd, child) ||
        !leaf_members_are_exact(leaf_fd, child) ||
        !limits_are_exact(leaf_fd) || !leaf_members_are_exact(leaf_fd, child) ||
        !limits_are_exact(leaf_fd)) {
        (void)syscall(SYS_pidfd_send_signal, initial_pidfd, SIGKILL, NULL, 0U);
        (void)wait_child_exact(child, &status);
        (void)printf(
            "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
            "\"status\":\"FAIL\",\"reason\":\"pre_release_oracle_failed\"}\n",
            mode
        );
        return 1;
    }

    if (strcmp(mode, "bad-release") == 0) {
        release.nonce ^= UINT64_C(1);
        injection_ok = send(barrier[0], &release, sizeof(release), MSG_NOSIGNAL) ==
                       (ssize_t)sizeof(release);
    } else if (strcmp(mode, "valid") == 0) {
        injection_ok = send(barrier[0], &release, sizeof(release), MSG_NOSIGNAL) ==
                       (ssize_t)sizeof(release);
    }
    if (shutdown(barrier[0], SHUT_WR) < 0) {
        injection_ok = false;
    }
    close(barrier[0]);

    marker_poll.revents = 0;
    if (poll(&marker_poll, 1, 1500) > 0) {
        marker_seen = read(marker_pipe[0], &marker, 1) == 1 && marker == 'P';
    } else {
        marker_seen = false;
    }
    if (!marker_seen && !negative) {
        (void)syscall(SYS_pidfd_send_signal, initial_pidfd, SIGKILL, NULL, 0U);
    }
    if (!wait_child_exact(child, &status)) {
        (void)printf(
            "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
            "\"status\":\"FAIL\",\"reason\":\"child_wait_failed\"}\n",
            mode
        );
        return 1;
    }
    close(marker_pipe[0]);
    close(initial_pidfd);
    close(trampoline_pidfd);
    close(trampoline_fd);
    close(marker_fd);
    close(directory_fd);

    if (!injection_ok || !leaf_is_empty(leaf_fd) || marker_seen != !negative ||
        (!negative && (!WIFEXITED(status) || WEXITSTATUS(status) != 0)) ||
        (negative && (!WIFEXITED(status) || WEXITSTATUS(status) != 11))) {
        (void)printf(
            "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
            "\"status\":\"FAIL\",\"reason\":\"release_oracle_failed\"}\n",
            mode
        );
        return 1;
    }
    (void)printf(
        "{\"probe\":\"ISO-C01-B01\",\"mode\":\"%s\","
        "\"status\":\"PRIMITIVE_PASS\",\"payload_marker_seen\":%s}\n",
        mode,
        marker_seen ? "true" : "false"
    );
    return 0;
}

#else

int main(void) {
    (void)puts(
        "{\"probe\":\"ISO-C01-B01\",\"status\":\"UNAVAILABLE\","
        "\"reason\":\"unsupported_platform\"}"
    );
    return 125;
}

#endif
